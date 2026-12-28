"""Tests for Issue #11 lane scheduling & fairness evaluation harness."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import pytest

from tripc import compile_file, load as trw_load
from tripsim import Chip, isa
from tripsim.asm import Routine, link_routines, reflex
from tripsim.fairness_eval import FAIR_POLICIES, SRAM_MODES, jain, make_loop_routine, run_fairness

PROGRAMS = Path(__file__).resolve().parents[3] / "programs"


def test_s0_lockstep_matches_stock_chip():
    a, b = Chip(lanes=2), Chip(lanes=2)
    for c in (a, b):
        c.load_sram(link_routines([make_loop_routine(40)]))
        c.lanes[0].load_slot(0, reflex(op="CALL", f=0, state=0, ns=1))
        c.lanes[0].load_slot(1, reflex(op="ADD", dst="r2", a="r2", b=1, state=1, urgent=False))
        c.run([0])
    # Match cycle-by-cycle on regs/state/rb (note entry_ret lags stock Lane.rpc by 1 clk during ENTRY)
    run_fairness(a, 200, policy="S0", sram_mode="C0")
    b.run_for(200)
    assert a.lanes[0].regs == b.lanes[0].regs
    assert a.lanes[0].state == b.lanes[0].state
    assert a.lanes[0].rb == b.lanes[0].rb


@pytest.mark.parametrize("policy", ("S0", "S3", "S4", "S7_toggle"))
def test_catchall_uart_rolling_capture_preserved(policy):
    """Real uart_rolling_capture.trw: all 16 CTRL messages hit slot 0 (ACK), 0 hit catch-all drop slot 1."""
    img, _ = compile_file(str(PROGRAMS / "uart_rolling_capture.trw"))
    chip = Chip(lanes=2)
    trw_load(chip, img)
    sent = [0]
    def feed_ctrl(c, t):
        hin = c.fabric.producers["HOST_IN"]
        if sent[0] < 16 and hin.free() and hin._load is None:
            hin.load(isa.TAG_CTRL, sent[0] + 1)
            sent[0] += 1
    r = run_fairness(chip, 1200, policy=policy, active_slots=(0, 1, 2, 3, 4), env=feed_ctrl)
    assert r["slot_grants"].get("L0.s0", 0) == 16, r["slot_grants"]
    assert r["slot_grants"].get("L0.s1", 0) == 0, r["slot_grants"]


@pytest.mark.parametrize("policy,expect_drops", [
    ("S0", 0), ("S2", 8), ("S3", 0), ("S4", 0), ("S7_toggle", 0),
])
def test_same_state_catchall_negative_control(policy, expect_drops):
    """S2 (per-slot RR) MUST silently drop 50% of CTRL messages on a same-state catch-all;
    3-class RR (S3/S4/S7_toggle) preserves 100%."""
    chip = Chip(lanes=2)
    chip.connect("L0.I1", "HOST_IN")
    chip.lanes[0].load_slot(0, reflex(op="MOV", dst="r0", a="I1", tag="CTRL", deq=True))
    chip.lanes[0].load_slot(1, reflex(op="MOV", dst="none", a="I1", deq=True))
    chip.run([0])
    sent = [0]
    def feed_ctrl(c, t):
        hin = c.fabric.producers["HOST_IN"]
        if sent[0] < 16 and hin.free() and hin._load is None:
            hin.load(isa.TAG_CTRL, sent[0] + 1)
            sent[0] += 1
    r = run_fairness(chip, 200, policy=policy, active_slots=(0, 1), env=feed_ctrl)
    assert r["slot_grants"].get("L0.s0", 0) == 16 - expect_drops, r["slot_grants"]
    assert r["slot_grants"].get("L0.s1", 0) == expect_drops, r["slot_grants"]


@pytest.mark.parametrize("policy", ("S0", "S3", "S4", "S7_toggle"))
def test_f10_uart_spi_i2c_flood(policy):
    """Real uart_spi_i2c.trw: S0 starves UART (0%); S3/S4/S7_toggle serve BOTH SPI & UART."""
    img, _ = compile_file(str(PROGRAMS / "uart_spi_i2c.trw"))
    chip = Chip(lanes=2)
    trw_load(chip, img)
    chip.host_fifo_depth = 10_000
    s_i, u_i = [0], [0]
    source = {c[0]: c[1] for c in img["connect"]}   # lane 1 reads SPI on I0 and UART on I1
    def flood(c, t):
        spi = c.fabric.producers[source["L1.I0"]]
        uart = c.fabric.producers[source["L1.I1"]]
        if spi.free() and spi._load is None:
            spi.load(isa.TAG_DATA, 0xA0 | (s_i[0] & 0x0F))
            s_i[0] += 1
        if uart.free() and uart._load is None:
            uart.load(isa.TAG_DATA, 0x200 | ((0x50 + (u_i[0] & 0x0F)) << 1))
            u_i[0] += 1
    r = run_fairness(chip, 600, policy=policy, active_slots=(0, 1, 2, 3, 4, 5), env=flood)
    tags = Counter(tag for tag, _ in chip.host_out)
    if policy == "S0":
        assert tags[isa.TAG_CTRL] == 0 and "L1.s3" in r["slot_starved"]
    else:
        assert tags[isa.TAG_DATA] > 0 and tags[isa.TAG_CTRL] > 0, (policy, tags)
        assert not r["cls_starved"], (policy, r["cls_starved"])


def test_f10b_triple_flood_reveals_s4_hole_and_s7_toggle_fix():
    """Under simultaneous P=1 urgent + active routine + I0 + I1 flood:
    - S0 starves rt AND I0 AND I1
    - S4 bounds rt (<= 4) BUT STILL starves I0 & I1!
    - S7_toggle bounds rt (<= 7) AND services BOTH I0 and I1!
    """
    res = {}
    for pol in ("S0", "S4", "S7_toggle"):
        chip = Chip(lanes=2)
        chip.load_sram(link_routines([make_loop_routine(500)]))
        chip.connect("L0.I0", "U0.rx")
        chip.connect("L0.I1", "U1.rx")
        chip.lanes[0].load_slot(0, reflex(op="CALL", f=0, state=0, ns=1))
        chip.lanes[0].load_slot(1, reflex(op="ADD", dst="r2", a="r2", b=1, state=1, urgent=True))
        chip.lanes[0].load_slot(2, reflex(op="MOV", dst="r3", a="I0", state=1, urgent=False))
        chip.lanes[0].load_slot(3, reflex(op="MOV", dst="r3", a="I1", state=1, urgent=False))
        chip.fabric.producers["U0.rx"].load(isa.TAG_DATA, 0x11)
        chip.fabric.producers["U1.rx"].load(isa.TAG_DATA, 0x22)
        chip.fabric.commit()
        chip.run([0])
        res[pol] = run_fairness(chip, 500, policy=pol, active_slots=(0, 1, 2, 3))

    assert "L0" in res["S0"]["rt_starved"]
    assert not res["S4"]["rt_starved"] and res["S4"]["rt_wait"]["L0"]["max"] <= 4
    assert res["S4"]["cls_grants"]["L0.c0"] == 0 and res["S4"]["cls_grants"]["L0.c1"] == 0  # S4 hole!
    assert not res["S7_toggle"]["rt_starved"] and res["S7_toggle"]["rt_wait"]["L0"]["max"] <= 7
    assert res["S7_toggle"]["cls_grants"]["L0.c0"] > 0 and res["S7_toggle"]["cls_grants"]["L0.c1"] > 0
    assert res["S7_toggle"]["cls_wait"]["L0.c0"]["max"] <= 24
    assert res["S7_toggle"]["cls_wait"]["L0.c1"]["max"] <= 24


@pytest.mark.parametrize("sram_mode,max_gap_lim,min_total", [
    ("C0", 4, 190),
    ("C2", 3, 260),
    ("C4_wc", 4, 260),  # DJNZ suppresses 1-ahead prefetch for 1 clk; throughput +34% over C0
])
def test_s7_toggle_compatible_with_c0_c2_c4wc(sram_mode, max_gap_lim, min_total):
    chip = Chip(lanes=2)
    chip.load_sram(link_routines([make_loop_routine(100), make_loop_routine(100)]))
    chip.lanes[0].load_slot(0, reflex(op="CALL", f=0, state=0, ns=1))
    chip.lanes[1].load_slot(0, reflex(op="CALL", f=1, state=0, ns=1))
    chip.run([0, 1])
    r = run_fairness(chip, 400, policy="S7_toggle", sram_mode=sram_mode, active_slots=(0,), adv_host=True)
    assert r["sram_jain"] >= 0.99
    max_gap = max(r["sram_gaps"]["L0"]["max"], r["sram_gaps"]["L1"]["max"])
    assert max_gap <= max_gap_lim
    assert sum(r["sram_grants"].values()) >= min_total
