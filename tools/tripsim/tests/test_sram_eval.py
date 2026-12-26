"""Regression and ablation tests for Issue #10 SRAM bandwidth harness & service model."""
from __future__ import annotations

from pathlib import Path
import pytest

from tripc import compile_file, compile_text, load as trw_load
from tripc.service import routine_service
from tripsim import Chip
from tripsim.asm import Routine
from tripsim.sram_eval import POLICIES, SRAMHarness, make_routine_chip

PROGRAMS = Path(__file__).resolve().parents[3] / "programs"


def _alu(n=32):
    r = Routine()
    for _ in range(n):
        r.alu("ADD", "r0", "r0", 1)
    return r.ret()


def _ldst_wrap(base=496, n=32):
    r = Routine()
    r.ldi("r0", base).ldi("r1", n).ldi("r2", 1).label("lp")
    r.st("r2", "r0", 0).ld("r3", "r0", 0)
    r.alu("ADD", "r0", "r0", 1).alu("ADD", "r2", "r2", 1)
    return r.djnz("r1", "lp").ret()


def test_c0_lockstep_matches_stock_chip():
    chip_a = make_routine_chip([_ldst_wrap(496, 20), _alu(32)])
    chip_b = make_routine_chip([_ldst_wrap(496, 20), _alu(32)])
    chip_a.run([0, 1])
    chip_b.run([0, 1])
    h = SRAMHarness(chip_a, "C0")
    for _ in range(600):
        h.step()
        chip_b.step()
        assert chip_a.lanes[0].regs == chip_b.lanes[0].regs
        assert chip_a.lanes[1].regs == chip_b.lanes[1].regs
        # SRAMHarness models real RTL 1-clock ret==2 ENTRY latency (rpc updates on t+1);
        # stock tripsim/lane.py updates rpc on t. They match exactly on every other clock.
        if h.entry_ret[0] is None:
            assert chip_a.lanes[0].rpc == chip_b.lanes[0].rpc
        assert chip_a.sram.mem == chip_b.sram.mem


@pytest.mark.parametrize("policy", POLICIES)
def test_all_policies_preserve_wrap_data_and_ordering(policy):
    chip = make_routine_chip([_ldst_wrap(496, 32), None])
    chip.run([0])
    h = SRAMHarness(chip, policy)
    for _ in range(2000):
        h.step()
        if chip.lanes[0].state == 1 and chip.lanes[0].rb == 0:
            break
    assert chip.lanes[0].rb == 0 and chip.lanes[0].regs[3] == 32
    for i in range(32):
        assert chip.sram.mem[(496 + i) & 511] == i + 1
    assert h.summary("wrap")["useful_access_ratio"] == 1.0


def test_straight_line_ablation_ordering_and_c2b_trap():
    out = {}
    for pol in POLICIES:
        chip = make_routine_chip([_alu(64), _alu(64)])
        chip.run([0, 1])
        h = SRAMHarness(chip, pol)
        for _ in range(500):
            h.step()
            if all(l.state == 1 and l.rb == 0 for l in chip.lanes):
                break
        assert chip.lanes[0].regs[0] == 64 and chip.lanes[1].regs[0] == 64
        out[pol] = h.summary("dual_alu")["cycles"]
    # Exact architectural ordering: C4 saturates at ~2 clk/insn, C2/C3 at ~3, C0/C2b at ~4
    assert out["C4_wc"] == out["C4_mod2"] <= 140
    assert out["C3"] <= out["C2"] <= 205
    assert out["C2b"] >= 260 and out["C0"] >= 265


def test_adversarial_host_flood_does_not_starve_lanes():
    # Host requests every single clock: C2 and C4_wc stay strictly bounded!
    adv = [(t, 32 + (t & 7), False) for t in range(1, 500)]
    res = {}
    for pol in ("C0", "C2", "C4_mod2", "C4_wc"):
        chip = make_routine_chip([_alu(64), _alu(64)])
        chip.run([0, 1])
        h = SRAMHarness(chip, pol, host_cooldown=4, host_raw_reads=adv)
        for _ in range(500):
            h.step()
            if all(l.state == 1 and l.rb == 0 for l in chip.lanes):
                break
        assert chip.lanes[0].regs[0] == 64 and chip.lanes[1].regs[0] == 64
        res[pol] = h.summary("adv")
    # C2 stays immune (<=205 clk, max gap 3); C4_wc beats C2 (<=185 clk, max gap 3)
    assert res["C2"]["cycles"] <= 205
    assert res["C2"]["access_gaps"]["L0"]["max"] <= 3
    assert res["C4_wc"]["cycles"] < res["C2"]["cycles"]
    assert res["C4_wc"]["access_gaps"]["L0"]["max"] <= 3


def test_host_spi_trailing_speculative_read_accounting():
    chip = make_routine_chip([_alu(32), None])
    chip.run([0])
    # Four 1-word SPI reads -> 4 useful + 4 trailing speculative discarded!
    bursts = [(10 + i * 240, 32 + i, 1) for i in range(4)]
    h = SRAMHarness(chip, "C0", host_spi_reads=bursts, host_sck_div=8)
    h.run_for(1200)
    assert h.host_reads_delivered == 4 and h.spec_discarded_host == 4
    s = h.summary("spi_1w")
    assert s["classification"]["speculative_discarded"] == 4
    assert s["useful_access_ratio"] < 1.0


def test_uart_rolling_capture_8mbaud_negative_control_and_fixes():
    src = (PROGRAMS / "uart_rolling_capture.trw").read_text()
    img, _ = compile_text(src.replace("param BAUD = 115200", "param BAUD = 8000000"))
    bclk = 50_000_000 / 8_000_000
    nbytes = 32
    bits = [1, 1]
    for b in range(nbytes):
        bits.append(0)
        bits.extend((b >> i) & 1 for i in range(8))
        bits.append(1)
    total = int(len(bits) * bclk) + 400

    for pol, expect_ok in (("C0", False), ("C2", True), ("C4_wc", True)):
        chip = Chip(lanes=2)
        trw_load(chip, img)
        chip.ui_in = 1
        chip._sync = [(1, 0), (1, 0)]
        h = SRAMHarness(chip, pol)
        h.run_for(total, env=lambda c, _b=bits, _bc=bclk: setattr(
            c, "ui_in", _b[int(c.cycle / _bc)] if int(c.cycle / _bc) < len(_b) else 1
        ))
        pub = chip.sram.mem[160]
        ovr = chip.pins[0].flags["OVERRUN"]
        if expect_ok:
            assert ovr == 0 and pub == nbytes
            got = [(chip.sram.mem[32 + i] >> 1) & 0xFF for i in range(nbytes)]
            assert got == list(range(nbytes))
        else:
            assert ovr == 1 and pub < nbytes


def test_service_slot_period_parameterization():
    img, _ = compile_file(str(PROGRAMS / "i2c_target_eeprom.trw"))
    s4 = routine_service(img, "store_byte")
    s3 = routine_service(img, "store_byte", slot_period=3)
    assert s4["slot_period"] == 4 and s4["bound_clocks"] == 51
    assert s3["slot_period"] == 3 and s3["bound_clocks"] == 39
    assert "three clocks" in s3["assumptions"][1]
    with pytest.raises(ValueError):
        routine_service(img, "store_byte", slot_period=2)
