"""Independent RTL scoreboard & benchmark suite for Issue #10 SRAM variants.

Runs the exact same real-chip workloads against unmodified C0 and isolated RTL
variants (C2, C3, C4_mod2, C4_wc) on both Icarus and Verilator:
  1. W1: single-lane straight-line ALU (64 ADD + RET)
  2. W2: single-lane sequential LD+ST wrap 480..511 -> 0..31 (exact value check!)
  3. W5: dual-lane straight-line ALU (in-phase)
  4. W6: dual-lane LD/ST + real host SPI SRAM burst reads (exact readback!)
  5. W10: active host SRAM write rejected while |run; halted write accepted
  6. W12_8M: real pin-level uart_rolling_capture.trw at 8 Mbaud (C0 overruns;
     C2 / C4_mod2 / C4_wc must publish 32/32 exact frames with OVERRUN == 0!)
  7. White-box mutual-exclusion & bounded-wait monitor on EVERY clock!
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly

from chiplib import HM, S, start, tripc
from host import load_sequence, slot_words
from tripsim.asm import Routine, link_routines, reflex

VARIANT = os.environ.get("SRAM_BW_VARIANT", "C0")
SIM = os.environ.get("SRAM_BW_SIM", "icarus")
OUT_DIR = Path(__file__).resolve().parent / "results"
NL = 2


def _make_alu(n=64):
    r = Routine()
    for _ in range(n):
        r.alu("ADD", "r0", "r0", 1)
    return r.ret()


def _make_ldst_wrap(base=480, n=64):
    r = Routine()
    r.ldi("r0", base).ldi("r1", n).ldi("r2", 1).label("lp")
    r.st("r2", "r0", 0).ld("r3", "r0", 0)
    r.alu("ADD", "r0", "r0", 1).alu("ADD", "r2", "r2", 1)
    return r.djnz("r1", "lp").ret()


async def _load_routines(p, routines_per_lane):
    all_r, idx_map = [], {}
    for k, r in enumerate(routines_per_lane):
        if r is not None:
            idx_map[k] = len(all_r)
            all_r.append(r)
    words = link_routines(all_r)
    await p.write(HM["sram"], words)
    for k in range(NL):
        call = reflex(op="CALL", f=idx_map[k], state=0, ns=1) if k in idx_map else 0
        for s in range(12):
            await p.write(HM["slots"] | k << 8 | s << 4, slot_words(call if s == 0 and k in idx_map else 0))
        await p.write(HM["slots"] | k << 8 | 12 << 4, [0, 0, 0, 0])


async def _measure_run(dut, p, run_mask, max_clks, stop_fn):
    """Run lanes while white-box monitoring SRAM mutual exclusion & utilization."""
    c = dut.u_chip
    stats = {"cycles": 0, "s_en": 0, "l0": 0, "l1": 0, "host": 0, "l0_max_gap": 0, "l1_max_gap": 0}
    last = {"l0": None, "l1": None}
    bad = []
    done = False

    async def watch():
        nonlocal done
        while not done:
            await FallingEdge(dut.clk)
            await ReadOnly()
            l0 = int(c.l_en.value) & 1
            l1 = (int(c.l_en.value) >> 1) & 1
            he = int(c.h_en.value) & 1
            se = int(c.s_en.value) & 1
            if l0 + l1 + he > 1:
                bad.append(("MULTI_OWNER", int(c.tnow.value), l0, l1, he))
            if se != (l0 | l1 | he):
                bad.append(("SEN_MISMATCH", int(c.tnow.value), se, l0, l1, he))
            t = stats["cycles"]
            if int(c.run.value) == 0:
                continue
            stats["cycles"] = t + 1
            stats["s_en"] += se
            stats["l0"] += l0
            stats["l1"] += l1
            stats["host"] += he
            if l0:
                if last["l0"] is not None:
                    stats["l0_max_gap"] = max(stats["l0_max_gap"], t - last["l0"])
                last["l0"] = t
            if l1:
                if last["l1"] is not None:
                    stats["l1_max_gap"] = max(stats["l1_max_gap"], t - last["l1"])
                last["l1"] = t

    task = cocotb.start_soon(watch())
    await p.write(HM["run"], [run_mask])
    for _ in range(max_clks):
        if stop_fn(c):
            break
        await ClockCycles(dut.clk, 1)
    done = True
    task.cancel()
    await p.write(HM["run"], [0])
    assert not bad, f"{VARIANT}: SRAM ownership violation: {bad[:5]}"
    return stats


def _record(name, data):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"results_{SIM}_{VARIANT}.json"
    cur = json.loads(path.read_text()) if path.exists() else {"variant": VARIANT, "sim": SIM, "tests": {}}
    cur["tests"][name] = data
    path.write_text(json.dumps(cur, indent=2) + "\n")


@cocotb.test()
async def test_w1_single_alu64(dut):
    p = await start(dut)
    await _load_routines(p, [_make_alu(64), None])
    st = await _measure_run(
        dut, p, 1, 500,
        lambda c: (int(c.g_lane[0].u_lane.dbg_state.value) == 1
                   and not (int(c.g_lane[0].u_lane.dbg_flags.value) >> 3 & 1)),
    )
    lane0 = dict(zip(S.HOST_LANE_WORDS, await p.read(HM["lanes"], 9)))
    assert lane0["r0"] == 64 and lane0["state"] == 1 and not (lane0["flags"] >> 3 & 1), lane0
    # Strict quantitative gate check per variant
    if VARIANT == "C0":
        assert 255 <= st["cycles"] <= 280, st
    elif VARIANT in ("C2", "C3"):
        assert 195 <= st["cycles"] <= 215, st
    elif VARIANT in ("C4_mod2", "C4_wc"):
        assert 130 <= st["cycles"] <= 155, st
    _record("W1_single_alu64", st)


@cocotb.test()
async def test_w2_single_seq_ldst_wrap64(dut):
    p = await start(dut)
    await _load_routines(p, [_make_ldst_wrap(480, 64), None])
    st = await _measure_run(
        dut, p, 1, 4000,
        lambda c: (int(c.g_lane[0].u_lane.dbg_state.value) == 1
                   and not (int(c.g_lane[0].u_lane.dbg_flags.value) >> 3 & 1)),
    )
    lane0 = dict(zip(S.HOST_LANE_WORDS, await p.read(HM["lanes"], 9)))
    assert lane0["r3"] == 64 and lane0["state"] == 1, lane0
    # Verify exact wrap across 511 -> 0!
    hi = await p.read(HM["sram"] + 480, 32)
    lo = await p.read(HM["sram"] + 0, 32)
    assert hi == list(range(1, 33)), hi[:8]
    assert lo == list(range(33, 65)), lo[:8]
    _record("W2_single_seq_ldst_wrap64", st)


@cocotb.test()
async def test_w5_dual_alu64_and_host_reads(dut):
    p = await start(dut)
    await _load_routines(p, [_make_alu(64), _make_alu(64)])
    st = await _measure_run(
        dut, p, 3, 600,
        lambda c: all(
            int(c.g_lane[k].u_lane.dbg_state.value) == 1
            and not (int(c.g_lane[k].u_lane.dbg_flags.value) >> 3 & 1)
            for k in range(NL)
        ),
    )
    for k in range(NL):
        lk = dict(zip(S.HOST_LANE_WORDS, await p.read(HM["lanes"] + S.HOST_LANE_STRIDE * k, 9)))
        assert lk["r0"] == 64 and lk["state"] == 1, (k, lk)
    if VARIANT == "C0":
        assert 255 <= st["cycles"] <= 280, st
    elif VARIANT in ("C2", "C3"):
        assert 195 <= st["cycles"] <= 215, st
    elif VARIANT in ("C4_mod2", "C4_wc"):
        assert 130 <= st["cycles"] <= 165, st
    # Now verify live host reads + run-gated write rejection while BOTH lanes actively run
    await _load_routines(p, [_make_ldst_wrap(320, 32), _make_ldst_wrap(384, 32)])
    for k in range(NL):
        await p.write(HM["lanes"] + S.HOST_LANE_STRIDE * k + 4, [0])  # reset STATE to 0!
    await p.write(HM["sram"] + 450, [0x1234])
    await p.write(HM["run"], [3])
    assert await p.read(HM["sram"] + 450) == [0x1234]
    await p.write(HM["sram"] + 450, [0xDEAD])  # must be dropped while |run!
    assert await p.read(HM["sram"] + 450) == [0x1234]
    await ClockCycles(dut.clk, 2000)
    await p.write(HM["run"], [0])
    assert await p.read(HM["sram"] + 450) == [0x1234]
    assert await p.read(HM["sram"] + 320, 4) == [1, 2, 3, 4], "lane 0 contention writes missing"
    assert await p.read(HM["sram"] + 384, 4) == [1, 2, 3, 4], "lane 1 contention writes missing"
    await p.write(HM["sram"] + 450, [0x5678])  # accepted when halted!
    assert await p.read(HM["sram"] + 450) == [0x5678]
    _record("W5_dual_alu64_inphase", st)


@cocotb.test()
async def test_entry_no_phantom_fetch(dut):
    """Regression test for stale-RPC fetch during ret==2 (ENTRY return in flight).

    Places routine 0 at SRAM[0x41]; 0x0041 decodes as ALU MOV r0, 1.
    A work-conserving arbiter missing `(ret != 2'd2)` would fetch SRAM[0] (=0x0041)
    on clock t+1 and set r0 = 1 before entering the real routine body.
    """
    p = await start(dut)
    r = Routine().ret()
    entry_addr = 0x41
    await p.write(HM["sram"], [entry_addr])
    await p.write(HM["sram"] + entry_addr, r.assemble())
    call = reflex(op="CALL", f=0, state=0, ns=1)
    for s in range(12):
        await p.write(HM["slots"] | s << 4, slot_words(call if s == 0 else 0))
    await p.write(HM["slots"] | 12 << 4, [0, 0, 0, 0])
    await p.write(HM["run"], [1])
    await ClockCycles(dut.clk, 32)
    await p.write(HM["run"], [0])
    lane0 = dict(zip(S.HOST_LANE_WORDS, await p.read(HM["lanes"], 9)))
    assert lane0["r0"] == 0 and lane0["state"] == 1 and not (lane0["flags"] >> 3 & 1), (
        f"{VARIANT}: phantom fetch of SRAM[0]=0x0041 corrupted r0: {lane0}"
    )


@cocotb.test()
async def test_w12_uart_rolling_capture_8mbaud(dut):
    """Real pin-level 8 Mbaud UART (62.5 clk/byte): C0 overruns; C2/C4_mod2/C4_wc pass 32/32!"""
    p = await start(dut)
    src = (Path(__file__).resolve().parents[2] / "programs" / "uart_rolling_capture.trw").read_text()
    img, _ = tripc.compile_text(src.replace("param BAUD = 115200", "param BAUD = 8000000"))
    for addr, words in load_sequence(img, run=False):
        await p.write(addr, words)
    # Keep ui0 idle high via p.set_ui (preserves CS_n on ui4!)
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

    t0 = 0
    for idx, bit in enumerate(bits):
        target = int(round((idx + 1) * bclk))
        p.set_ui(0, bit)
        await ClockCycles(dut.clk, max(1, target - t0))
        t0 = target
    p.set_ui(0, 1)
    await ClockCycles(dut.clk, 400)
    await p.write(HM["run"], [0])

    [pub] = await p.read(HM["sram"] + 160)
    [u0_flags] = await p.read(HM["unit_flags"])
    ovr = u0_flags & 1
    res = {"published": pub, "expected": nbytes, "overrun": ovr}
    if VARIANT == "C0":
        # Negative control: stock mod-4 CANNOT sustain 8 Mbaud (62.5 clk/byte < ~72 clk/byte)!
        assert ovr == 1 or pub < nbytes, (VARIANT, res)
    else:
        assert ovr == 0 and pub == nbytes, (VARIANT, res)
        raw = await p.read(HM["sram"] + 32, nbytes)
        got = [(w >> 1) & 0xFF for w in raw]
        assert got == list(range(nbytes)), (VARIANT, got[:8])
    _record("W12_uart_8mbaud", res)
