"""Issue #28 Workload B: dedicated 7-clock busy urgent-reaction sweep across L0 and L1.

Reuses `test_internal/chip/test_reaction_full_lane.py`'s exact `firmware()` helper with
deterministic arrival phases 0..15 cycles (covering mod-4 SRAM rotation and ring phases),
both lanes fully loaded + continuous host token flood, plus explicit negative controls
(`urgent=False` and `above=1`). Procedural Python monitor only (zero SVA -> exact Icarus
== Verilator parity).

Env vars:
  WLB_OUT   Output JSON path (default: build/load_test/wlb.json)
  WLB_SIM   Simulator label (verilator | icarus)
"""
from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "test_internal" / "chip"))

from chiplib import load_sequence, start
from tripc.compiler import compile_text

import metrics as M  # noqa: E402
import test_reaction_full_lane as TR  # noqa: E402


async def _begin(dut, text: str, *, clock: bool):
    """Load firmware while starting the dut.clk driver at most once per test."""
    p = await start(dut, clock=clock)
    for address, words in load_sequence(compile_text(text)[0]):
        await p.write(address, words)
    return p


async def _sweep_deterministic(
    dut, p, lanes: int, phases: range, repeats: int = 8, min_gap: int = 16
) -> tuple[list[list[int]], int]:
    """Deterministic arrival sweep across cycle phases 0..len(phases)-1 on all lanes."""
    now, busy, sent = 0, True, []
    changes, answers = [[] for _ in range(lanes)], [[] for _ in range(lanes)]

    async def watch():
        nonlocal now
        old = int(dut.uo_out.value)
        while True:
            await RisingEdge(dut.clk)
            now += 1
            await FallingEdge(dut.clk)
            new = int(dut.uo_out.value)
            for k in range(lanes):
                if ((old ^ new) >> k) & 1:
                    answers[k].append((now, (new >> k) & 1))
            old = new

    async def toggle(k: int):
        level = 0
        for rep in range(repeats):
            for ph in phases:
                await ClockCycles(dut.clk, min_gap + ph)
                # Intra-cycle edge at deterministic offset (1..19 ns inside 20 ns clock)
                await Timer(1 + ((k * 7 + rep * 3 + ph) % 19), unit="ns")
                level ^= 1
                p.set_ui(k, level)
                changes[k].append((now, level))
        await ClockCycles(dut.clk, 40)

    async def host():
        while busy:
            await p.push(len(sent), tries=40)
            sent.append(len(sent) + lanes)

    watching = cocotb.start_soon(watch())
    talking = cocotb.start_soon(host())
    tasks = [cocotb.start_soon(toggle(k)) for k in range(lanes)]
    for tk in tasks:
        await tk
    busy = False
    await talking
    for _ in range(25):
        await p.poll()
    watching.cancel()
    for given, seen in zip(changes, answers):
        assert [lv for _, lv in given] == [lv for _, lv in seen], "reaction edge mismatch"
    clocks = [[b - a for (a, _), (b, _) in zip(given, seen)] for given, seen in zip(changes, answers)]
    return clocks, len(sent)


@cocotb.test()
async def run_wlb_suite(dut):
    sim_name = os.environ.get("WLB_SIM", "unknown")
    out_path = Path(os.environ.get("WLB_OUT", str(ROOT / "build" / "load_test" / f"wlb_{sim_name}.json")))
    phases = range(16)

    # 1. Both L0 and L1 fully busy (12/12 slots each + SRAM routine + host flood)
    p = await _begin(dut, TR.firmware(lanes=2, full=True, urgent=True, above=0), clock=True)
    clocks_2l, tokens_2l = await _sweep_deterministic(dut, p, lanes=2, phases=phases, repeats=8)
    hists_2l = {f"L{k}": {str(c): n for c, n in sorted(Counter(clocks_2l[k]).items())} for k in range(2)}
    stats_2l = {f"L{k}": M.percentiles(clocks_2l[k]) for k in range(2)}
    full_2lane_pass = all(max(clocks_2l[k]) == 7 and min(clocks_2l[k]) == 7 for k in range(2))

    # 2. Negative control A: urgent=False (must exceed 7 clocks when routine waits!)
    p2 = await _begin(dut, TR.firmware(lanes=1, full=True, urgent=False, above=0), clock=False)
    dut.ui_drv.value = 0x10
    p2.ui = 0x10
    clocks_nu, _ = await _sweep_deterministic(dut, p2, lanes=1, phases=phases, repeats=6)
    hist_nu = {str(c): n for c, n in sorted(Counter(clocks_nu[0]).items())}
    nu_caught = max(clocks_nu[0]) > 7

    # 3. Negative control B: 1 ready urgent rule above watched rule (must take 8 clocks!)
    p3 = await _begin(dut, TR.firmware(lanes=1, full=True, urgent=True, above=1), clock=False)
    clocks_ab1, _ = await _sweep_deterministic(dut, p3, lanes=1, phases=phases, repeats=4, min_gap=20)
    hist_ab1 = {str(c): n for c, n in sorted(Counter(clocks_ab1[0]).items())}
    ab1_caught = min(clocks_ab1[0]) == 8 and max(clocks_ab1[0]) == 8

    payload = {
        "schema": "tripwire.issue28.wlb.v1",
        "sim": sim_name,
        "phases": list(phases),
        "tokens_roundtrip_2lane": tokens_2l,
        "full_2lane_histograms": hists_2l,
        "full_2lane_stats": stats_2l,
        "full_2lane_pass": full_2lane_pass,
        "negctrl_no_urgent_hist": hist_nu,
        "negctrl_no_urgent_caught": nu_caught,
        "negctrl_above1_hist": hist_ab1,
        "negctrl_above1_caught": ab1_caught,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    dut._log.info(f"[WLB] 2lane={hists_2l} nu={hist_nu} ab1={hist_ab1}")
    assert full_2lane_pass, f"Expected exact 7-clk reaction on both lanes: {hists_2l}"
    assert nu_caught, f"Negative control urgent=False not caught: {hist_nu}"
    assert ab1_caught, f"Negative control above=1 not caught: {hist_ab1}"
