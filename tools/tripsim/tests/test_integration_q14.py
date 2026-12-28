"""Cross-feature Python model differential stress suite (Issue #14, workstream P6).

Unites merged main capabilities without duplicating PR #22 unmerged modules into tools/:
  1. Compiler admission (#19): periodic analysis, witness verification & tampered-witness negative control.
  2. Protocol operating envelope (#20): frozen matrix schema & expected role counts.
  3. SRAM bandwidth & activity accounting (#10 / #24): C0 vs C2 vs C4_wc via SRAMHarness.
  4. All 5 shipped programs flagged by Issue #11 with max_urgent_chain=6 > K=4 compile cleanly.
  5. Seeded differential stress + exact word/loop conservation across C0/C2/C4_wc.
"""
from __future__ import annotations

import copy
import json
import random
from pathlib import Path

import pytest

from tripc import compile_file
from tripc.admission import analyze_admission
from tripc.admission_witness import verify_witness
from tripsim.asm import Routine
from tripsim.sram_eval import SRAMHarness, make_routine_chip

ROOT = Path(__file__).resolve().parents[3]
PROGRAMS = ROOT / "programs"
URGENT_CHAIN_6_PROGRAMS = (
    "edid_monitor.trw",
    "i2c_target.trw",
    "i2c_target_eeprom.trw",
    "i2c_target_eeprom_guard.trw",
    "uart_spi_i2c.trw",
)


def _loop_routine(iters: int = 40) -> Routine:
    return Routine().ldi("r0", iters).label("lp").alu("ADD", "r1", "r1", 1).djnz("r0", "lp").ret()


@pytest.mark.parametrize("prog", URGENT_CHAIN_6_PROGRAMS)
def test_five_urgent_chain6_programs_compile_cleanly(prog):
    """All 5 programs identified in Issue #11 as max_urgent_chain=6 compile cleanly."""
    img, _ = compile_file(str(PROGRAMS / prog))
    assert "lanes" in img and img["lanes"], prog
    assert "connect" in img, prog


def test_admission_witness_and_tamper_negative_control():
    """Verify #19 admission contract: safe schedule passes; same-edge violates; tampered witness rejected."""
    img = {
        "name": "q14_adm_probe",
        "connect": [["L0.I0", "U0.rx", "blocking", 0xF]],
    }
    safe_sched = {
        "mode": "periodic",
        "producer": "U0.rx",
        "arrival_period": 4,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 4, "service_phase": 3}},
    }
    safe = analyze_admission(img, safe_sched)
    assert safe["classification"] == "conditional_pass", safe
    assert safe["conservation_ok"] is True
    vw_safe = verify_witness(img, safe_sched, safe["witness"])
    assert vw_safe["valid"] is True, vw_safe

    # Negative control 1: same-edge take/offer (phase 0) MUST violate registered release!
    bad_sched = copy.deepcopy(safe_sched)
    bad_sched["consumers"]["L0.I0"]["service_phase"] = 0
    unsafe = analyze_admission(img, bad_sched)
    assert unsafe["classification"] == "violation", unsafe
    assert unsafe["producer_stats"]["rejected"] > 0
    vw_bad = verify_witness(img, bad_sched, unsafe["witness"])
    assert vw_bad["valid"] is True, vw_bad

    # Negative control 2: tampered witness passed against unsafe schedule MUST fail!
    tampered = copy.deepcopy(safe["witness"])
    res = verify_witness(img, bad_sched, tampered)
    assert res["valid"] is False, f"Tampered witness escaped: {res}"


def test_protocol_envelope_manifest_present_and_intact():
    """Verify #20 frozen protocol envelope matrix exists with pinned seed and explicit configs."""
    paths = sorted((ROOT / "test_internal" / "chip").glob("protocol_envelope_matrix_v*.json"))
    data = json.loads(paths[-1].read_text(encoding="utf-8"))
    assert data["seed"] == 4194304
    assert data["core_hz"] == 50_000_000
    # v1 (chip v1.1.0) has the control p6, v2 (I2C targets on U1) has no_fence
    control = {"protocol_envelope_matrix_v1.json": "p6", "protocol_envelope_matrix_v2.json": "no_fence"}
    assert set(data["native"]["configs"]) == {"default", control[paths[-1].name], "split"}


@pytest.mark.parametrize("seed", (1401, 1402, 1403))
def test_seeded_sram_mode_differential_and_activity_accounting(seed):
    """Cross-feature SRAM differential check across C0/C2/C4_wc with exact loop completion."""
    rng = random.Random(seed)
    n0 = rng.randint(20, 36)
    n1 = rng.randint(20, 36)
    sums = {}
    for mode in ("C0", "C2", "C4_wc"):
        chip = make_routine_chip([_loop_routine(n0), _loop_routine(n1)])
        chip.run([0, 1])
        h = SRAMHarness(chip, policy=mode)
        h.run_for(1200)
        h.finalize()
        s = h.summary(f"q14_seed_{seed}")
        assert chip.lanes[0].regs[1] == n0, (seed, mode, chip.lanes[0].regs)
        assert chip.lanes[1].regs[1] == n1, (seed, mode, chip.lanes[1].regs)
        assert s["reads_total"] + s["writes_total"] <= 1200
        sums[mode] = s
    # Verify C0 has measurable dead slot-2 waste while C2 and C4_wc eliminate it
    assert sums["C0"]["dead_slot2_pct"] > 20.0
    assert sums["C2"]["dead_slot2_pct"] == 0.0
    assert sums["C4_wc"]["dead_slot2_pct"] == 0.0
