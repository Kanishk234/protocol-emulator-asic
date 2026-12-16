"""Opt-in host-service regression: real UART/SPI pads and the stock Host SDK."""
from dataclasses import dataclass
import hashlib
import json

import cocotb
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles, RisingEdge, with_timeout
from cocotb.utils import get_sim_time

from chiplib import HM, ROOT, Wire, load_sequence, start, tripc
from host import Host
from host.rolling_core import StreamFault, open_uart_ring
from protomodels import uart


UART_PERIOD, FRAME = 24, 240
ARM_ID, RING_WORDS, PRELOAD = 771, 128, 64
SPI_FIRST, SPI_HALF, SPI_GROUP = 7200, 6, 8
SPI_BYTES = bytes((i * 97 + 0x39) & 255 for i in range(64))


def cycle():
    return int(get_sim_time(unit="ns")) // 20


def mixed_image():
    # Keep the published UART ring and host layout. Use the other lane and unit
    # for a test-only passive SPI receiver at a separate 64-word SRAM region.
    source = (ROOT / "programs/uart_rolling_capture.trw").read_text()
    source = source.replace("program uart_rolling_capture", "program p1_mixed_capture")
    source = source.replace("connect L0.I0", """pin U1: pin_a=ui1 pin_b=ui2 pin_c=ui7 c_active=0 order=msb rxmode=linked_rx rx_edge=rise rx_nbits=8
connect L1.I0 <- U1.rx accept=DATA
connect L0.I0""")
    source = source.replace("lane L0:", "table SPI_CAPTURE:\n    " + ", ".join(["0xFFFF"] * 64) + "\n\nlane L0:")
    source += """
lane L1:
    r0 = 0
    K0 = 0xFFC0
    K1 = 0
    states CHECK TAKE STORE
    slot: when CHECK, rb == 0 do CMPM none <- r0, mask K0 val K1 -> f0 then TAKE
    slot: when TAKE, f0 == 1, I0 is DATA do MOV r3 <- I0, deq then STORE
    slot: when STORE do CALL save_spi then CHECK

routine save_spi:
    st r3, r0, SPI_CAPTURE
    add r0, r0, 1
    ret
"""
    return tripc.compile_text(source, {"PERIOD": UART_PERIOD, "ARM_ID": ARM_ID})[0]


def spi_pads(clock, interval):
    if clock < SPI_FIRST:
        return 0, 0, 1
    burst, rel = divmod(clock - SPI_FIRST, interval)
    active = 8 * SPI_GROUP * SPI_HALF * 2
    if burst >= len(SPI_BYTES) // SPI_GROUP or rel >= 24 + active:
        return 0, 0, 1
    if rel < 12 or rel >= 12 + active:
        return 0, 0, 0
    bit, phase = divmod(rel - 12, SPI_HALF * 2)
    payload = SPI_BYTES[burst * SPI_GROUP + bit // 8]
    return (payload >> (7 - bit % 8)) & 1, int(phase >= SPI_HALF), 0


def decode_spi(record):
    decoded, bits, rises = [], [], []
    previous_sck = 0
    for clock, (mosi, sck, cs) in enumerate(zip(record["mosi"], record["sck"], record["cs"])):
        if not cs and sck and not previous_sck:
            bits.append(mosi)
            rises.append(clock)
        if cs and bits:
            assert len(bits) == SPI_GROUP * 8
            for first in range(0, len(bits), 8):
                decoded.append(sum(bit << (7 - i) for i, bit in enumerate(bits[first:first + 8])))
            bits.clear()
        previous_sck = sck
    assert not bits
    return bytes(decoded), rises


@dataclass(frozen=True)
class Case:
    burst: int
    pause: int
    rejects: int
    first_reject: int | None = None


async def replay(dut, case, source, payload, interval, first):
    p = await start(dut, ui=129, clock=first)
    for addr, words in load_sequence(source):
        await p.write(addr, words)

    exchanges = []
    @resume
    async def exchange(frame):
        begin = cycle()
        response = await p.xfer(frame)
        exchanges.append((begin, cycle(), len(frame)))
        return response

    reader = await bridge(lambda: open_uart_ring(Host(exchange), arm_id=ARM_ID, burst=case.burst))()
    read = bridge(reader.read)
    release = bridge(reader.release_accepted)
    exchanges.clear()
    mem = dut.u_chip.u_sram
    unit = getattr(dut.u_chip, "g_unit[0]").u_unit
    accepted, rejected, stored, commits, releases, returned = [], [], [], [], [], []
    sizes, confirmations = [], []
    waveform = uart.encode(payload, UART_PERIOD)
    levels = iter(waveform)

    def drive(*_):
        mosi, sck, cs = spi_pads(wire.clocks, interval)
        return {0: next(levels, 1), 1: mosi, 2: sck, 7: cs}, None

    def pad(bit):
        return lambda *_: (int(p.d.ui_in.value) >> bit) & 1

    wire = Wire(p, drive, {label: pad(bit) for label, bit in (
        ("uart", 0), ("mosi", 1), ("sck", 2), ("cs", 7), ("host_csn", 4),
    )})
    origin = cycle()

    async def monitor():
        while True:
            await RisingEdge(dut.clk)
            clock = cycle() - origin
            if int(unit.load_h.value):
                accepted.append((clock, int(unit.data_h.value)))
            if int(unit.ovr_h.value):
                rejected.append(clock)
            if int(mem.en.value) and int(mem.we.value):
                address, value = int(mem.addr.value), int(mem.wdata.value)
                if 32 <= address < 160:
                    stored.append((clock, address, value))
                elif address == 160:
                    commits.append((clock, value))
                elif address == 161:
                    releases.append((clock, value))

    watch = cocotb.start_soon(monitor())
    fault = None
    try:
        await ClockCycles(dut.clk, PRELOAD * FRAME + 160)
        assert len(commits) == len(accepted) == PRELOAD and not rejected and not releases
        precondition = cycle() - origin, tuple(accepted)
        if case.pause:
            await ClockCycles(dut.clk, case.pause * FRAME)
        service = cycle() - origin

        async def consumer():
            nonlocal fault
            try:
                while len(returned) < len(payload):
                    batch = await read(min_words=min(case.burst, len(payload) - len(returned)))
                    if batch is None:
                        continue
                    assert batch.start == len(returned)
                    assert 0 < len(batch.words) <= case.burst
                    sizes.append(len(batch.words))
                    returned.extend(batch.words)
                    for _ in range(8):
                        if await release(batch):
                            confirmations.append(cycle() - origin)
                            break
                    else:
                        raise AssertionError("host release not confirmed")
            except StreamFault as exc:
                fault = str(exc)

        await with_timeout(consumer(), len(payload) * 7 + 4000, "us")
        tail = len(waveform) - wire.clocks + 120
        if tail > 0:
            await ClockCycles(dut.clk, tail)
        cursors = await p.read(0x80A0, 3)
        flags = await p.read(HM["unit_flags"], 2)
        captured, spi_edges = decode_spi(wire.rec)
        assert captured == SPI_BYTES
        assert await p.read(0x80A3, len(SPI_BYTES)) == list(SPI_BYTES)
        assert uart.decode(wire.rec["uart"], UART_PERIOD) == [(value, True) for value in payload]
        assert flags == [int(bool(rejected)), 0]
        assert cursors == [len(commits), releases[-1][1] if releases else 0, ARM_ID]
        assert len(stored) == len(commits) <= len(accepted)
        for index, (clock, address, word) in enumerate(stored):
            assert address == 32 + (index % RING_WORDS) and word == accepted[index][1]
            assert commits[index][1] == index + 1 and clock <= commits[index][0]
        assert exchanges and exchanges[0][0] - origin == service

        expected = [0x200 | byte << 1 for byte in payload]
        observations = sorted(accepted + [(clock, None) for clock in rejected])
        assert len(observations) == len(expected) and len({clock for clock, _ in observations}) == len(expected)
        assert all(word is None or word == want for (_, word), want in zip(observations, expected))
        assert returned == expected[:len(returned)]
        assert len(rejected) == case.rejects
        if rejected:
            assert next(i for i, (_, word) in enumerate(observations) if word is None) == case.first_reject
            assert fault == "reported capture loss"
            if case.pause == 70:
                assert rejected[0] < service and not sizes and not releases
        else:
            assert fault is None and returned == expected and cursors[:2] == [len(payload)] * 2

        occupancy = high = committed = released = 0
        for _, step, value in sorted([(c, 0, n) for c, n in commits] + [(c, 1, n) for c, n in releases]):
            if step:
                released = value
            else:
                committed = value
            occupancy = committed - released
            assert 0 <= occupancy <= RING_WORDS
            high = max(high, occupancy)
        pads = hashlib.sha256(bytes(
            a | b << 1 | c << 2 | d << 3 for a, b, c, d in zip(*(
                wire.rec[label][:len(waveform)] for label in ("uart", "mosi", "sck", "cs")
            ))
        )).hexdigest()
        dut._log.info("P1_SERVICE %s", json.dumps(dict(
            burst=case.burst, gap_frames=case.pause, offered=len(payload), rejected=len(rejected),
            returned=len(returned), released=cursors[1], peak=high, service=service,
            first_release_delay=releases[0][0]-service if releases else None,
            first_reject_clock=rejected[0] if rejected else None, sizes=sizes,
            confirmed_release_cycles=confirmations, release_writes=releases,
            spi_captured=len(captured), spi_edges_during_host=sum(
                edge < len(waveform) and not wire.rec["host_csn"][edge] for edge in spi_edges
            ), pad_sha256=pads,
        )))
        return precondition, pads
    finally:
        watch.cancel()
        wire.stop()


async def compare(dut, cases, payload_len, interval):
    source = mixed_image()
    payload = bytes((i * 37 ^ 0x53 ^ (i >> 8) * 31) & 255 for i in range(payload_len))
    reference = None
    for i, case in enumerate(cases):
        result = await replay(dut, case, source, payload, interval, i == 0)
        if reference is None:
            reference = result
        else:
            assert result == reference, "changed pre-service state or external traffic"


@cocotb.test()
async def test_matched_bounded_host_pause(dut):
    await compare(dut, (
        Case(64, 13, 0), Case(64, 14, 15, 129),
        Case(48, 14, 0), Case(48, 70, 79, 129),
    ), 208, 4800)


@cocotb.test()
async def test_repeated_ring_wrap_under_fixed_48_service(dut):
    await compare(dut, (Case(64, 13, 0), Case(48, 14, 0)), 1024, 19000)
