"""Independent RTL scoreboard & fairness suite for Issue #11.

Runs identical workloads on unmodified S0 and isolated RTL variants
(S2 negative control, S3, S4, S7_toggle, S7_toggle_C2, S7_toggle_C4wc)
on both Icarus and Verilator with zero `force` statements.

Tests:
  1. test_same_state_catchall_preservation  : S2 MUST drop 8/16 CTRL; S0/S3/S4/S7* drop 0!
  2. test_uart_rolling_capture_catchall     : Real uart_rolling_capture.trw, 16/16 CTRL ACKed, 0 drops.
  3. test_f10_cross_class_i0_i1_flood       : S0 starves I1 (0 grants); S3/S4/S7* serve both ~50/50.
  4. test_f3_urgent_storm_vs_routine        : S0/S3 starve rt; S4 bounds <=4; S7* bounds <=7.
  5. test_f10b_triple_flood                 : S0 starves all; S4 starves I0/I1; S7* bounds ALL 3 tiers!
  6. test_d200_single_urgent_latency        : Single isolated urgent event: 0-clk eval wait vs S0.
  7. test_f7_dual_lane_sram_fairness        : Dual-lane SRAM loops + concurrent host reads (exact 400 clk).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly

from chiplib import HM, S, start, tripc
from host import load_sequence, port_word, slot_words
from tripsim import isa
from tripsim.asm import Routine, link_routines, reflex

VARIANT = os.environ.get("FAIRNESS_VARIANT", "S0")
SIM = os.environ.get("FAIRNESS_SIM", "icarus")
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
    """Connect consumer <- producer using real fabric port register encoding (D-044)."""
    c_idx = S.FABRIC_CONSUMERS.index(consumer)
    await p.write(HM["ports"] + c_idx, [port_word(consumer, producer, accept=accept)])


async def _send_hin(p, tag: int, data: int) -> None:
    """Push one HOST_IN token with tag encoded in address offset (HM['host_in'] + tag) and free-poll."""
    await p.push(data & 0xFFFF, tag=tag)


async def _run_monitored(dut, p, run_mask: int, clocks: int, active_slots=(), host_reads: bool = False):
    """Run and measure an EXACT `clocks`-cycle window (excludes trailing SPI halt clocks!)."""
    slot_grants = {s: 0 for s in active_slots}
    slot_elig_since = {s: None for s in active_slots}
    slot_max_wait = {s: 0 for s in active_slots}
    slot_open_wait = {s: 0 for s in active_slots}
    rt_grants = 0
    rt_elig_since = None
    rt_max_wait = 0
    rt_open_wait = 0
    sram_grants = [0, 0]
    sram_last = [None, None]
    sram_max_gap = [0, 0]
    host_grants = 0
    t = 0
    done = False

    async def watch():
        nonlocal t, rt_grants, rt_elig_since, rt_max_wait, rt_open_wait, host_grants
        while not done:
            await FallingEdge(dut.clk)
            await ReadOnly()
            l0 = int(dut.wb_l_en.value) & 1
            l1 = (int(dut.wb_l_en.value) >> 1) & 1
            he = int(dut.wb_h_en.value) & 1
            se = int(dut.wb_s_en.value) & 1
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

            # Stop recording metrics at EXACTLY `clocks` run cycles (while still checking invariants)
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
        # Exercise concurrent host SRAM burst reads during the active measurement window
        while t < clocks:
            await p.read(HM["sram"], 2)
    else:
        await ClockCycles(dut.clk, clocks)
    # Wait until exact `clocks` observed run cycles have completed before halting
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
        "sram_max_gap": sram_max_gap,
        "host_grants": host_grants,
    }


def _make_loop(iters=500):
    return Routine().ldi("r0", iters).label("lp").alu("ADD", "r1", "r1", 1).djnz("r0", "lp").ret()


@cocotb.test()
async def test_same_state_catchall_preservation(dut):
    """S2 negative control MUST drop 8/16 CTRL on same-state catch-all; S0/S3/S4/S7* drop 0."""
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
        await _send_hin(p, isa.TAG_CTRL, i + 1)
    await ClockCycles(dut.clk, 20)
    await p.write(HM["run"], [0])
    done = True
    await mon
    res = {"s0": slot0, "s1_drop": slot1}
    _record("same_state_catchall", res)
    if VARIANT == "S2":
        assert slot1 == 8 and slot0 == 8, f"S2 negative control must drop 8/16: {res}"
    else:
        assert slot0 == 16 and slot1 == 0, f"{VARIANT} corrupted catch-all: {res}"


@cocotb.test()
async def test_uart_rolling_capture_catchall(dut):
    """Real uart_rolling_capture.trw: all 16 CTRL commands hit ACK (s0), 0 hit drop (s1).
    Note: S2 happens to pass this program coincidentally because slot 4 (CALL release in ACK)
    clears bits 0..4 of slot_mask (0xFE0) before the next CTRL arrives in IDLE;
    test_same_state_catchall_preservation provides the decisive S2 negative control.
    """
    p = await start(dut)
    img, _ = tripc.compile_text((PROGRAMS / "uart_rolling_capture.trw").read_text(encoding="utf-8"))
    for addr, words in load_sequence(img, run=False):
        await p.write(addr, words)
    p.set_ui(0, 1)
    s0 = 0
    s1 = 0
    done = False

    async def watch():
        nonlocal s0, s1
        while not done:
            await FallingEdge(dut.clk)
            await ReadOnly()
            if (int(dut.wb_run.value) & 1) and (int(dut.wb_l0_fire.value) & 1):
                oh = int(dut.wb_l0_onehot.value) & 0xFFF
                if oh & 1:
                    s0 += 1
                if oh & 2:
                    s1 += 1

    mon = cocotb.start_soon(watch())
    await p.write(HM["run"], [1])
    for i in range(16):
        await _send_hin(p, isa.TAG_CTRL, i + 1)
        await ClockCycles(dut.clk, 60)
    await ClockCycles(dut.clk, 80)
    await p.write(HM["run"], [0])
    done = True
    await mon
    res = {"s0_ack": s0, "s1_drop": s1}
    _record("uart_rolling_capture_catchall", res)
    assert s0 == 16 and s1 == 0, f"{VARIANT}: {res}"


@cocotb.test()
async def test_f10_cross_class_i0_i1_flood(dut):
    """Continuous I0 + I1 non-urgent contention (zero force via HOST_IN multicast + non-deq)."""
    p = await start(dut)
    await _connect(p, "L0.I0", "HOST_IN", 0xF)
    await _connect(p, "L0.I1", "HOST_IN", 0xF)
    await _write_slots(p, 0, [
        reflex(op="MOV", dst="r2", a="I0", deq=False),
        reflex(op="MOV", dst="r3", a="I1", deq=False),
    ])
    await _send_hin(p, isa.TAG_DATA, 0x1234)
    await ClockCycles(dut.clk, 4)
    r = await _run_monitored(dut, p, 1, 200, active_slots=(0, 1))
    _record("f10_cross_class_i0_i1", r)
    g0, g1 = r["slot_grants"]["0"], r["slot_grants"]["1"]
    if VARIANT == "S0":
        assert g0 > 150 and g1 == 0, f"S0 baseline must starve I1: {r}"
    else:
        assert g0 > 60 and g1 > 60, f"{VARIANT} starved a class: {r}"
        assert abs(g0 - g1) <= 2, f"{VARIANT} imbalanced: {r}"
        assert max(r["slot_max_wait"]["0"], r["slot_max_wait"]["1"]) <= 2, r


@cocotb.test()
async def test_f3_urgent_storm_vs_routine(dut):
    """P=1 urgent storm vs active SRAM loop routine."""
    p = await start(dut)
    await p.write(HM["sram"], link_routines([_make_loop(300)]))
    await _write_slots(p, 0, [
        reflex(op="CALL", f=0, state=0, ns=1),
        reflex(op="ADD", dst="r2", a="r2", b=1, state=1, urgent=True),
    ])
    r = await _run_monitored(dut, p, 1, 250, active_slots=(0, 1))
    _record("f3_urgent_storm_vs_routine", r)
    if VARIANT in ("S0", "S2", "S3"):
        assert r["rt_grants"] == 0, f"{VARIANT} expected rt starved under P=1 urgent: {r}"
    elif VARIANT == "S4":
        assert r["rt_grants"] > 20 and r["rt_max_wait"] <= 4, r
    else:  # S7_toggle*
        assert r["rt_grants"] > 10 and r["rt_max_wait"] <= 7, r


@cocotb.test()
async def test_f10b_triple_flood(dut):
    """Simultaneous P=1 urgent + active routine + continuous I0 + I1.
    Exposes S4 hole (I0 & I1 stay 0!) and proves S7_toggle* bounds ALL 3 tiers!
    """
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
    await _send_hin(p, isa.TAG_DATA, 0x55AA)
    await ClockCycles(dut.clk, 4)
    r = await _run_monitored(dut, p, 1, 300, active_slots=(1, 2, 3))
    _record("f10b_triple_flood", r)
    g2, g3 = r["slot_grants"]["2"], r["slot_grants"]["3"]
    if VARIANT in ("S0", "S2", "S3"):
        assert r["rt_grants"] == 0 and g2 == 0 and g3 == 0, r
    elif VARIANT == "S4":
        # Note: at t=4 (before CALL's first SRAM ENTRY returns rt_ok), u_yield fires once
        # with rt_ok==0 so I0 gets at most 1 startup grant; for all remaining 295 clocks
        # while rt_ok==1, rt beats nu on every yield -> I0 and I1 stay completely starved!
        assert r["rt_grants"] > 20 and r["rt_max_wait"] <= 4, r
        assert g2 <= 1 and g3 == 0 and r["slot_max_wait"]["2"] >= 290 and r["slot_max_wait"]["3"] >= 290, (
            f"S4 must exhibit documented F10b non-urgent hole: {r}"
        )
    else:  # S7_toggle*
        assert r["rt_grants"] > 10 and r["rt_max_wait"] <= 7, r
        assert g2 > 0 and g3 > 0, f"{VARIANT} starved I0/I1 under triple flood: {r}"
        assert r["slot_max_wait"]["2"] <= 24 and r["slot_max_wait"]["3"] <= 24, r


@cocotb.test()
async def test_d200_single_urgent_latency(dut):
    """Single isolated urgent event (u_streak==0) preserves exact 0-clk eval wait vs S0.
    Starts watcher BEFORE issuing push() so the urgent fire pulse during trailing SPI CS clocks is captured!
    """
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
    await _send_hin(p, isa.TAG_DATA, 0xABCD)
    await ClockCycles(dut.clk, 16)
    done = True
    await mon
    await p.write(HM["run"], [0])
    _record("d200_single_urgent", {"eval_wait_clks": hit_delay, "seen_avail": avail_t is not None})
    assert hit_delay == 0, f"{VARIANT}: single urgent event delayed by {hit_delay} clocks (seen_avail={avail_t})!"


@cocotb.test()
async def test_f7_dual_lane_sram_fairness(dut):
    """Dual-lane SRAM loops + concurrent host SRAM reads over an EXACT 400-clock window."""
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
    _record("f7_dual_lane_sram", r)
    assert r["cycles"] == 400, r
    assert r["host_grants"] > 0, f"{VARIANT}: expected concurrent host SRAM grants ({r})"
    assert jain >= 0.99, f"{VARIANT}: SRAM Jain {jain} < 0.99 ({r})"
    assert max(r["sram_max_gap"]) <= (3 if VARIANT == "S7_toggle_C2" else 4), r
    if VARIANT in ("S7_toggle_C2", "S7_toggle_C4wc"):
        assert g0 + g1 >= 250, f"{VARIANT}: expected C2/C4_wc SRAM throughput gain over C0 ({r})"
    else:
        assert g0 + g1 <= 210, f"{VARIANT}: stock C0 mod-4 ceiling exceeded in 400 clk ({r})"
