"""Phase 2 factorial ledger, preserving the Phase 1 workload pins and endpoints."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles, RisingEdge, with_timeout

from test_uart_ring_service import (
    ARM_ID, HM, Host, SPI_BYTES, StreamFault, Wire, cycle, decode_spi,
    load_sequence, mixed_image, open_uart_ring, spi_pads, start, uart,
)


@cocotb.test()
async def latency(dut):
    name = os.environ["LATENCY2"]
    workload, policy = name.split("-")
    inject_lost = policy.startswith("lost")
    if inject_lost:
        policy = policy[4:] or "000"
    detail = True
    factorial = len(policy) == 3 and set(policy) <= {"0", "1"}
    use_age = factorial and policy[0] == "1"
    use_compound = factorial and policy[1] == "1"
    use_cadence = factorial and policy[2] == "1"
    fixed_gap = int(policy[1:]) if policy.startswith("f") else None
    assert factorial or fixed_gap in (120, 480, 960) or policy == "stock"
    mixed = workload.startswith(("active", "passive", "uart"))
    phase = int(workload[-1]) if mixed else 0
    stress = workload.startswith("stress")
    sparse = workload in ("short", "sparse", "trickle")
    repeat = workload in ("early", "late")
    n = 48 if sparse else 208 if stress or mixed else 2048 if workload == "long" else 1024
    interval = 4800 if n == 208 else 19000
    pause = int(workload[6:]) if stress else 14
    service = 0 if sparse or repeat else 15520 + pause * 240
    width, offset = (480, 24000) if workload == "early" else (1440, 31000)
    windows = [(t, t + width) for t in range(offset, n * 240, 57600)] if repeat else []
    burst = 48
    share = policy != "stock"
    irq = share
    payload = bytes((i * 37 ^ 0x53 ^ (i >> 8) * 31) & 255 for i in range(n))
    starts = [97 + i * (2400 if workload == "sparse" else 1600 if workload == "trickle" else 240)
              + (4800 * (i // 12) if workload == "short" else 0) for i in range(n)]
    waveform = [1] * (starts[-1] + 335)
    for t, b in zip(starts, payload):
        waveform[t-1:t+239] = uart.encode([b], 24, idle_bits=0)
    levels = iter(waveform)
    image = mixed_image()
    pads = lambda c: spi_pads(c, interval)
    if workload.startswith("uart") or sparse:
        pads = lambda c: (0, 0, 1)
    if workload.startswith("active"):
        from latency_active import active_image, active_pads, check_active
        image, pads = active_image(), active_pads
    p = await start(dut, ui=129)
    for addr, words in load_sequence(image):
        await p.write(addr, words)
    origin = cycle()
    tx, dropped = [], []
    def now():
        return cycle() - origin

    @resume
    async def exchange(frame):
        for a, b in windows:
            if a <= now() < b:
                await ClockCycles(dut.clk, b - now())
        begin = now()
        result = await p.xfer(frame)
        addr = int.from_bytes(frame[1:3], "big")
        tx.append([begin, now(), addr, frame.hex(), result.hex()])
        if inject_lost and frame[0] and not dropped:
            dropped.append(now())
            raise TimeoutError("injected lost ACK reply")
        return result

    options = {"irq_release": True} if irq else {}
    if use_age:
        from host.age_policy import AgePolicy
        options["age_policy"] = AgePolicy(48, 48000, clock=lambda: cycle()*20)
    if use_compound:
        options["compound_status"] = True
    r = await bridge(lambda: open_uart_ring(Host(exchange), arm_id=ARM_ID, burst=burst, **options))()
    open_ticks = now()
    # Opening occurs before modeled offered work. Neutralize the saved
    # framing time here so all factorial arms start from the same rotation
    # phase; service transactions retain their measured timing.
    startup_alignment = 273 if use_compound else 0
    if startup_alignment:
        await ClockCycles(dut.clk, startup_alignment, rising=False)
    tx.clear()
    def drive(*_):
        mosi, sck, cs = pads(wire.clocks - phase)
        return {0: next(levels, 1), 1: mosi, 2: sck, 7: cs}, None

    def pad(bit):
        return lambda *_: int(dut.ui_in.value) >> bit & 1
    probes = {key: pad(bit) for key, bit in zip(("uart", "mosi", "sck", "cs"), (0, 1, 2, 7))}
    if workload.startswith("active"):
        probes.update(miso=lambda uo, bus: bus & 1, oe=lambda *_: int(dut.uio_oe.value) & 1)
    wire = Wire(p, drive, probes)
    origin = cycle()
    events, writes, memory, batches, polls, attempts = [], [], [], [], [], []
    cadence = None
    if use_cadence or fixed_gap:
        from host.polling import PollCadence
        cadence = PollCadence(clock=now, active_gap=fixed_gap or 120,
                              idle_gap=fixed_gap or 480, idle_after=2)
    chip = dut.u_chip
    unit = getattr(chip, "g_unit[0]").u_unit
    lanes = [getattr(chip, f"g_lane[{i}]").u_lane for i in range(2)]
    mem = chip.u_sram

    async def monitor():
        demand = {}
        expected = None
        while True:
            await RisingEdge(dut.clk)
            t = now()
            if int(unit.load_h.value):
                events.append([t, int(unit.data_h.value)])
            if int(unit.ovr_h.value):
                events.append([t, None])
            if detail:
                for i, lane in enumerate(lanes):
                    if int(lane.acc_v.value) or (int(lane.rb.value) and
                            not int(lane.st_v.value) and not int(lane.ex_rt.value)):
                        demand.setdefault(i, t)
                    returning = int(lane.ret.value) != 0
                    assert returning == (expected == i), (i, t, expected)
                if int(chip.u_host.hp_v.value):
                    demand.setdefault(3, t)
                assert int(chip.u_host.h_await.value) == (expected == 3)
                expected = None
            if int(mem.en.value):
                addr = int(mem.addr.value)
                wr = int(mem.we.value)
                if wr:
                    writes.append([t, addr, int(mem.wdata.value)])
                if detail:
                    slot = int(chip.slot.value)
                    memory.append([slot, demand.pop(slot), t, addr, wr, None if wr else t + 1])
                    if not wr:
                        expected = slot
            assert all(t - req < 3 for req in demand.values()), (t, demand)

    watch = cocotb.start_soon(monitor())
    fault = None
    async def serve():
        nonlocal fault
        pending = None
        count = 0
        while count < n or pending is not None:
            minimum = min(burst, n - count)
            first = len(tx)
            begin = now()
            action = "read" if pending is None else "fused" if share and minimum else "release"
            try:
                if pending is None:
                    batch = await bridge(r.read)(min_words=minimum)
                else:
                    if share and minimum:
                        confirmed, batch = await bridge(r.release_accepted_and_read)(
                            pending, min_words=minimum)
                    else:
                        confirmed = await bridge(r.release_accepted)(pending)
                        batch = None
                    if not confirmed:
                        attempts.append([begin, now(), action, count, first, len(tx), None, "pending", 0])
                        continue
                    # The confirmed cursor probe is the first snapshot of this call.
                    batches[-1]["confirmed"] = tx[first if use_compound else first+1][1]
                    pending = None
                    if not share or not minimum:
                        attempts.append([begin, now(), action, count, first, len(tx), None, "confirmed", 0])
                        if cadence:
                            cadence.after_progress()
                        continue
            except TimeoutError:
                assert inject_lost and pending is r.pending and dropped == [now()]
                attempts.append([begin, now(), action, count, first, len(tx), None, "lost", 0])
                continue
            except StreamFault as exc:
                fault = str(exc)
                attempts.append([begin, now(), action, count, first, len(tx), None, "fault", 0])
                return
            if use_age:
                minimum = r.last_min_words
            polls.append([begin, minimum, count, now(), r.last_commit])
            if batch is None:
                delay = 0
                if cadence:
                    cadence.after_empty(has_pending=bool((r.last_commit-r.cursor) & 0xffff))
                    delay = cadence.delay()
                attempts.append([begin, now(), action, count, first, len(tx), minimum, "empty", delay])
                if delay:
                    await ClockCycles(dut.clk, delay)
                continue
            assert batch.start == count and batch.epoch == ARM_ID
            assert minimum <= len(batch.words) <= burst
            batches.append(dict(start=count, words=batch.words, delivered=now(),
                                accepted=now(), poll=begin, minimum=minimum))
            attempts.append([begin, now(), action, count, first, len(tx), minimum, "batch", 0])
            if cadence:
                cadence.after_progress()
            pending = batch
            count += len(batch.words)

    try:
        if service:
            await ClockCycles(dut.clk, 15520)
            assert sum(addr == 160 for _, addr, _ in writes) == 64 and len(events) == 64
            await ClockCycles(dut.clk, pause * 240)
        assert now() == service
        await with_timeout(serve(), 20000, "us")
        tail = len(waveform) + 120 - wire.clocks
        if tail > 0:
            await ClockCycles(dut.clk, tail)
        cursors = await p.read(0x80a0, 3)
        flags = await p.read(HM["unit_flags"], 3)
        watch.cancel()
        wire.stop()
        rec = wire.rec
        assert uart.decode(rec["uart"], 24) == [(b, True) for b in payload]
        digest = hashlib.sha256(bytes(a | b << 1 | c << 2 | d << 3
            for a,b,c,d in zip(*(rec[key][:len(waveform)] for key in ("uart","mosi","sck","cs"))))).hexdigest()
        spi = {}
        if workload.startswith("active"):
            spi = check_active(rec)
        elif not workload.startswith("uart") and not sparse:
            assert decode_spi(rec)[0] == SPI_BYTES
            assert await p.read(0x80a3, 64) == list(SPI_BYTES)
            spi = {"passive": 64}
        row = dict(name=name, epoch=ARM_ID, starts=starts, events=events, writes=writes,
                   memory=memory, batches=batches, polls=polls, service=service, windows=windows,
                   tx=tx, cursors=cursors, flags=flags, fault=fault, dropped=dropped, pads=digest, spi=spi,
                   attempts=attempts, open_ticks=open_ticks,
                   startup_alignment=startup_alignment, options=dict(age=use_age, compound=use_compound,
                       cadence=use_cadence, fixed_gap=fixed_gap, share=share, irq=irq))
        Path("ledger.json").write_text(json.dumps(row))
        from latency_phase2_score import measure
        measure(row)
    finally:
        watch.cancel()
        wire.stop()
