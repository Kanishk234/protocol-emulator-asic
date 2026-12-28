"""Independent cross-feature RTL qualification suite for Issue #14.

Tests isolated stock/single-feature controls AND the justified combined candidate
(`S7_C4wc`: Issue #11 `S7_toggle` + Issue #10 `C4_wc`) on real `trw_chip` RTL
with zero `force` statements on both Icarus and Verilator 5.049:

  1. test_catchall_negative_control        : S2_neg drops 8/16 CTRL; all others preserve 16/0.
  2. test_uart_rolling_capture_8mbaud      : Real 8 Mbaud UART + independent sigrok-cli decode!
  3. test_i2c_eeprom_guard_urgent_chain    : Real i2c_target_eeprom_guard.trw (max_urgent_chain=6 > K=4!)
                                             + independent sigrok-cli I2C decode!
  4. test_f10b_triple_flood                : P=1 urgent + active routine + I0 + I1 contention.
  5. test_d200_single_urgent_latency       : Exact 0-clk eval wait vs S0_C0.
  6. test_f7_sram_contention_and_activity  : Exact 400-clk dual-lane SRAM + host reads + SRAM
                                             enable/read/write activity accounting!
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly

from chiplib import HM, S, Wire, hex_bytes, load, start, tripc, write_vcd
from host import load_sequence, port_word, slot_words
from protomodels.i2c_memory import MemoryController
from sigrok_support import decode as sigrok_decode
from tripsim import isa
from tripsim.asm import Routine, link_routines, reflex

VARIANT = os.environ.get("Q14_VARIANT", "S0_C0")
SIM = os.environ.get("Q14_SIM", "icarus")
OUT_DIR = Path(__file__).resolve().parent / "results"
ROOT = Path(__file__).resolve().parents[2]
PROGRAMS = ROOT / "programs"


def _record(name: str, data: dict) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{SIM}_{VARIANT}.json"
    cur = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"variant": VARIANT, "sim": SIM, "tests": {}}
    cur["tests"][name] = data
    path.write_text(json.dumps(cur, indent=2) + "\n", encoding="utf-8")


async def _write_slots(p, lane: int, slot_list: list[int], k_vals=(0, 0, 0, 0)) -> None:
    for s in range(12):
        w = slot_list[s] if s < len(slot_list) else 0
        await p.write(HM["slots"] | (lane << 8) | (s << 4), slot_words(w))
    await p.write(HM["slots"] | (lane << 8) | (12 << 4), list(k_vals))


async def _connect(p, consumer: str, producer: str, accept: int = 0xF) -> None:
    c_idx = S.FABRIC_CONSUMERS.index(consumer)
    await p.write(HM["ports"] + c_idx, [port_word(consumer, producer, accept=accept)])


def _make_loop(iters: int = 300) -> Routine:
    return Routine().ldi("r0", iters).label("lp").alu("ADD", "r1", "r1", 1).djnz("r0", "lp").ret()


async def _run_monitored(dut, p, run_mask: int, clocks: int, active_slots=(), host_reads: bool = False):
    slot_grants = {s: 0 for s in active_slots}
    slot_elig_since = {s: None for s in active_slots}
    slot_max_wait = {s: 0 for s in active_slots}
    slot_open_wait = {s: 0 for s in active_slots}
    rt_grants = 0
    rt_elig_since = None
    rt_max_wait = 0
    rt_open_wait = 0
    sram_grants = [0, 0]
    sram_reads = 0
    sram_writes = 0
    sram_idle = 0
    sram_last = [None, None]
    sram_max_gap = [0, 0]
    host_grants = 0
    t = 0
    done = False

    async def watch():
        nonlocal t, rt_grants, rt_elig_since, rt_max_wait, rt_open_wait, host_grants
        nonlocal sram_reads, sram_writes, sram_idle
        while not done:
            await FallingEdge(dut.clk)
            await ReadOnly()
            l0 = int(dut.wb_l_en.value) & 1
            l1 = (int(dut.wb_l_en.value) >> 1) & 1
            he = int(dut.wb_h_en.value) & 1
            se = int(dut.wb_s_en.value) & 1
            swe = int(dut.wb_s_we.value) & 1
            assert l0 + l1 + he <= 1, f"{VARIANT}: SRAM multi-owner at t={t}"
            assert se == (l0 | l1 | he), f"{VARIANT}: s_en mismatch at t={t}"
            l0_fire = int(dut.wb_l0_fire.value) & 1
            l0_rt = int(dut.wb_l0_rt.value) & 1
            l0_oh = int(dut.wb_l0_onehot.value) & 0xFFF
            assert not (l0_fire and l0_rt), f"{VARIANT}: L0 fire && rt_take at t={t}"
            assert l0_oh.bit_count() <= 1, f"{VARIANT}: L0 onehot not one-hot {bin(l0_oh)} at t={t}"
            l1_fire = int(dut.wb_l1_fire.value) & 1
            l1_rt = int(dut.wb_l1_rt.value) & 1
            l1_oh = int(dut.wb_l1_onehot.value) & 0xFFF
            assert not (l1_fire and l1_rt), f"{VARIANT}: L1 fire && rt_take at t={t}"
            assert l1_oh.bit_count() <= 1, f"{VARIANT}: L1 onehot not one-hot {bin(l1_oh)} at t={t}"

            if (int(dut.wb_run.value) & run_mask) == 0 or t >= clocks:
                continue
            rdy = int(dut.wb_l0_ready.value) & 0xFFF
            rt_ok = int(dut.wb_l0_rt_ok.value) & 1
            for s in active_slots:
                elig = bool((rdy >> s) & 1)
                won = bool(l0_fire and ((l0_oh >> s) & 1))
                if elig and slot_elig_since[s] is None:
                    slot_elig_since[s] = t
                if won:
                    slot_grants[s] += 1
                    if slot_elig_since[s] is not None:
                        slot_max_wait[s] = max(slot_max_wait[s], t - slot_elig_since[s])
                    slot_elig_since[s] = None
                elif elig and slot_elig_since[s] is not None:
                    slot_open_wait[s] = max(slot_open_wait[s], t - slot_elig_since[s] + 1)
                elif not elig:
                    slot_elig_since[s] = None
            if rt_ok and rt_elig_since is None:
                rt_elig_since = t
            if l0_rt:
                rt_grants += 1
                if rt_elig_since is not None:
                    rt_max_wait = max(rt_max_wait, t - rt_elig_since)
                rt_elig_since = None
            elif rt_ok and rt_elig_since is not None:
                rt_open_wait = max(rt_open_wait, t - rt_elig_since + 1)
            elif not rt_ok:
                rt_elig_since = None

            if se:
                if swe:
                    sram_writes += 1
                else:
                    sram_reads += 1
            else:
                sram_idle += 1
            if l0:
                sram_grants[0] += 1
                if sram_last[0] is not None:
                    sram_max_gap[0] = max(sram_max_gap[0], t - sram_last[0])
                sram_last[0] = t
            if l1:
                sram_grants[1] += 1
                if sram_last[1] is not None:
                    sram_max_gap[1] = max(sram_max_gap[1], t - sram_last[1])
                sram_last[1] = t
            if he:
                host_grants += 1
            t += 1

    mon = cocotb.start_soon(watch())
    await p.write(HM["run"], [run_mask])
    if host_reads:
        while t < clocks:
            await p.read(HM["sram"], 2)
    else:
        await ClockCycles(dut.clk, clocks)
    while t < clocks:
        await ClockCycles(dut.clk, 1)
    await p.write(HM["run"], [0])
    done = True
    await mon
    return {
        "cycles": t,
        "slot_grants": {str(s): v for s, v in slot_grants.items()},
        "slot_max_wait": {str(s): max(slot_max_wait[s], slot_open_wait[s]) for s in active_slots},
        "rt_grants": rt_grants,
        "rt_max_wait": max(rt_max_wait, rt_open_wait),
        "sram_grants": sram_grants,
        "sram_reads": sram_reads,
        "sram_writes": sram_writes,
        "sram_idle": sram_idle,
        "sram_max_gap": sram_max_gap,
        "host_grants": host_grants,
    }


@cocotb.test()
async def test_catchall_negative_control(dut):
    """S2_neg drops 8/16 CTRL on same-state catch-all; S0_C0/S0_C4wc/S7_C0/S7_C4wc drop 0."""
    p = await start(dut)
    await _connect(p, "L0.I1", "HOST_IN", 0xF)
    await _write_slots(p, 0, [
        reflex(op="MOV", dst="r0", a="I1", tag="CTRL", deq=True),
        reflex(op="MOV", dst="none", a="I1", deq=True),
    ])
    slot0 = 0
    slot1 = 0
    done = False

    async def watch():
        nonlocal slot0, slot1
        while not done:
            await FallingEdge(dut.clk)
            await ReadOnly()
            if (int(dut.wb_run.value) & 1) and (int(dut.wb_l0_fire.value) & 1):
                oh = int(dut.wb_l0_onehot.value) & 0xFFF
                if oh & 1:
                    slot0 += 1
                if oh & 2:
                    slot1 += 1

    mon = cocotb.start_soon(watch())
    await p.write(HM["run"], [1])
    for i in range(16):
        await p.push(i + 1, tag=isa.TAG_CTRL)
    await ClockCycles(dut.clk, 20)
    await p.write(HM["run"], [0])
    done = True
    await mon
    res = {"s0": slot0, "s1_drop": slot1}
    _record("catchall", res)
    if VARIANT == "S2_neg":
        assert slot0 == 8 and slot1 == 8, f"S2_neg must drop 8/16: {res}"
    else:
        assert slot0 == 16 and slot1 == 0, f"{VARIANT} corrupted catch-all: {res}"


@cocotb.test()
async def test_uart_rolling_capture_8mbaud(dut):
    """Real 8 Mbaud UART + independent sigrok-cli decode of ui0:
    S0_C0 / S7_C0 (mod-4) overrun; S0_C4wc / S7_C4wc publish 32/32 exact frames with OVERRUN==0!
    """
    p = await start(dut)
    src = (PROGRAMS / "uart_rolling_capture.trw").read_text(encoding="utf-8")
    img, _ = tripc.compile_text(src.replace("param BAUD = 115200", "param BAUD = 8000000"))
    for addr, words in load_sequence(img, run=False):
        await p.write(addr, words)
    p.set_ui(0, 1)
    await p.write(HM["run"], [1])
    await ClockCycles(dut.clk, 20)

    bclk = 50_000_000 / 8_000_000  # 6.25 clk/bit
    nbytes = 32
    bits = []
    for b in range(nbytes):
        bits.append(0)
        for i in range(8):
            bits.append((b >> i) & 1)
        bits.append(1)

    # Include the 20-clock leading idle-high line so sigrok sees byte 0's falling start edge!
    rx_samples = [1] * 20
    t0 = 0
    for idx, bit in enumerate(bits):
        target = int(round((idx + 1) * bclk))
        dur = max(1, target - t0)
        p.set_ui(0, bit)
        rx_samples.extend([bit] * dur)
        await ClockCycles(dut.clk, dur)
        t0 = target
    p.set_ui(0, 1)
    rx_samples.extend([1] * 20)
    await ClockCycles(dut.clk, 400)
    await p.write(HM["run"], [0])

    # Independent sigrok-cli UART decode (required=True so missing decoder never silently passes!)
    vcd_path = OUT_DIR / f"uart8m_{SIM}_{VARIANT}.vcd"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_vcd(vcd_path, {"rx": rx_samples})
    decoded_raw = sigrok_decode(vcd_path, "uart:rx=rx:baudrate=8000000:format=hex", "uart=rx-data", required=True)
    decoded_bytes = hex_bytes(decoded_raw.upper(), r"UART-\d+: ")
    assert decoded_bytes == list(range(nbytes)), (VARIANT, decoded_bytes[:8], decoded_raw[:200])

    [pub] = await p.read(HM["sram"] + 160)
    [u0_flags] = await p.read(HM["unit_flags"])
    ovr = u0_flags & 1
    res = {"published": pub, "expected": nbytes, "overrun": ovr, "sigrok_bytes": len(decoded_bytes)}
    _record("uart_8mbaud", res)
    if VARIANT in ("S0_C4wc", "S7_C4wc"):
        assert ovr == 0 and pub == nbytes, (VARIANT, res)
        raw = await p.read(HM["sram"] + 32, nbytes)
        got = [(w >> 1) & 0xFF for w in raw]
        assert got == list(range(nbytes)), (VARIANT, got[:8])
    else:
        assert ovr == 1 or pub < nbytes, (VARIANT, res)


@cocotb.test()
async def test_i2c_eeprom_guard_urgent_chain(dut):
    """Real i2c_target_eeprom_guard.trw (one of 5 shipped max_urgent_chain=6 > K=4 programs!)
    + independent sigrok-cli I2C decode! Proves S7_toggle K=4 yield causes zero I2C regression.
    """
    p = await start(dut, uio=0xFF)
    await load(p, "i2c_target_eeprom_guard", **{"ADDR": 0x52})
    ctrl = MemoryController(125, 60)
    ctrl.write(0x50, [0x20])
    ctrl.write(0x52, [0x20, 0xA6, 0x5B])
    ctrl.random_read(0x52, 0x20, 2)

    def pads(uo, outputs, enables, bus):
        assert not (enables & 2) and not (enables & outputs & 1)
        scl, sda = ctrl.step((bus >> 1) & 1, bus & 1)
        return {}, {0: sda, 1: scl}

    wire = Wire(p, pads, {"sda": lambda uo, bus: bus & 1, "scl": lambda uo, bus: (bus >> 1) & 1})
    try:
        for _ in range(300):
            if ctrl.done():
                break
            await ClockCycles(dut.clk, 100)
        assert ctrl.done(), f"{VARIANT}: I2C EEPROM sequence timed out"
    finally:
        wire.stop()

    assert [r["byte"] for r in ctrl.ack_records] == [0xA0, 0xA4, 0x20, 0xA6, 0x5B, 0xA4, 0x20, 0xA5], ctrl.ack_records
    assert [r["acked"] for r in ctrl.ack_records] == [False] + [True] * 7, ctrl.ack_records
    for rec in ctrl.ack_records:
        assert rec["controller_released_on_rise"] and not rec.get("changed_while_high"), rec
        assert rec["sda_on_rise"] == int(not rec["acked"]), rec
    reads = [record[1:] for record in ctrl.log if record[0] == "R"]
    assert reads == [(0xA6, True), (0x5B, False)], reads

    # Independent sigrok-cli I2C decode over recorded pad waveform
    vcd_path = OUT_DIR / f"i2c_guard_{SIM}_{VARIANT}.vcd"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_vcd(vcd_path, wire.rec)
    dec = sigrok_decode(vcd_path, "i2c:scl=scl:sda=sda", "i2c", required=True)
    sigrok_reads = hex_bytes(dec, "Data read: ")
    assert sigrok_reads == [0xA6, 0x5B], (VARIANT, sigrok_reads, dec[:400])
    _record("i2c_eeprom_guard_urgent_chain", {
        "acks": len(ctrl.ack_records),
        "wrong_addr_nacked": not ctrl.ack_records[0]["acked"],
        "reads_hex": [f"0x{b:02X}" for b, _ in reads],
        "sigrok_read_lines": len(sigrok_reads),
    })


@cocotb.test()
async def test_f10b_triple_flood(dut):
    """P=1 urgent + active SRAM routine + continuous I0 + I1."""
    p = await start(dut)
    await p.write(HM["sram"], link_routines([_make_loop(300)]))
    await _connect(p, "L0.I0", "HOST_IN", 0xF)
    await _connect(p, "L0.I1", "HOST_IN", 0xF)
    await _write_slots(p, 0, [
        reflex(op="CALL", f=0, state=0, ns=1),
        reflex(op="ADD", dst="r2", a="r2", b=1, state=1, urgent=True),
        reflex(op="MOV", dst="r3", a="I0", state=1, urgent=False, deq=False),
        reflex(op="MOV", dst="r3", a="I1", state=1, urgent=False, deq=False),
    ])
    await p.push(0x55AA, tag=isa.TAG_DATA)
    await ClockCycles(dut.clk, 4)
    r = await _run_monitored(dut, p, 1, 300, active_slots=(1, 2, 3))
    _record("f10b_triple_flood", r)
    g2, g3 = r["slot_grants"]["2"], r["slot_grants"]["3"]
    if VARIANT in ("S0_C0", "S0_C4wc", "S2_neg"):
        assert r["rt_grants"] == 0 and g2 == 0 and g3 == 0, r
    else:  # S7_C0, S7_C4wc
        assert r["rt_grants"] > 10 and r["rt_max_wait"] <= 7, r
        assert g2 > 0 and g3 > 0, r
        assert r["slot_max_wait"]["2"] <= 24 and r["slot_max_wait"]["3"] <= 24, r


@cocotb.test()
async def test_d200_single_urgent_latency(dut):
    """Single isolated urgent event preserves 0-clk eval wait across all variants."""
    p = await start(dut)
    await p.write(HM["sram"], link_routines([_make_loop(300)]))
    await _connect(p, "L0.I0", "HOST_IN", 0xF)
    await _write_slots(p, 0, [
        reflex(op="CALL", f=0, state=0, ns=1),
        reflex(op="MOV", dst="r2", a="I0", state=1, urgent=True, deq=True),
    ])
    await p.write(HM["run"], [1])
    await ClockCycles(dut.clk, 20)
    avail_t = None
    hit_delay = None
    t = 0
    done = False

    async def watch():
        nonlocal avail_t, hit_delay, t
        while not done:
            await FallingEdge(dut.clk)
            await ReadOnly()
            rdy1 = (int(dut.wb_l0_ready.value) >> 1) & 1
            fire1 = (int(dut.wb_l0_fire.value) & 1) and ((int(dut.wb_l0_onehot.value) >> 1) & 1)
            if rdy1 and avail_t is None:
                avail_t = t
            if fire1 and hit_delay is None:
                hit_delay = 0 if avail_t is None else (t - avail_t)
            t += 1

    mon = cocotb.start_soon(watch())
    await p.push(0xABCD, tag=isa.TAG_DATA)
    await ClockCycles(dut.clk, 16)
    done = True
    await mon
    await p.write(HM["run"], [0])
    _record("d200_single_urgent", {"eval_wait_clks": hit_delay})
    assert hit_delay == 0, f"{VARIANT}: delayed by {hit_delay} clocks"


@cocotb.test()
async def test_f7_sram_contention_and_activity(dut):
    """Exact 400-clk dual-lane SRAM + concurrent host reads + SRAM activity accounting."""
    p = await start(dut)
    await p.write(HM["sram"], link_routines([_make_loop(100), _make_loop(100)]))
    await _write_slots(p, 0, [reflex(op="CALL", f=0, state=0, ns=1)])
    await _write_slots(p, 1, [reflex(op="CALL", f=1, state=0, ns=1)])
    r = await _run_monitored(dut, p, 3, 400, active_slots=(0,), host_reads=True)
    g0, g1 = r["sram_grants"]
    s = g0 + g1
    sq = g0 * g0 + g1 * g1
    jain = round((s * s) / (2 * sq), 4) if sq else 0.0
    r["sram_jain"] = jain
    assert r["sram_reads"] + r["sram_writes"] + r["sram_idle"] == 400, r
    _record("f7_sram_activity", r)
    assert r["cycles"] == 400 and r["host_grants"] > 0 and jain >= 0.99, r
    assert max(r["sram_max_gap"]) <= 4, r
    if VARIANT in ("S0_C4wc", "S7_C4wc"):
        assert g0 + g1 >= 280, f"{VARIANT}: expected C4_wc SRAM throughput gain ({r})"
    else:
        assert g0 + g1 <= 210, f"{VARIANT}: mod-4 ceiling exceeded ({r})"
