"""Local Python-only unit tests for Phase 1 verification tooling (zero EDA required)."""
from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import formal_audit  # noqa: E402
import lane_c_mutation  # noqa: E402
import sram_clk_arc_activity  # noqa: E402
import top_wiring  # noqa: E402


def test_top_wiring_passes_stock_and_catches_all_negative_controls():
    rep = top_wiring.audit_structural(ROOT / "src")
    assert rep["all_ok"], f"unexpected structural failures: {rep['failed']}"
    assert rep["total_checks"] >= 24
    negs = top_wiring.run_negative_controls(ROOT / "src")
    assert len(negs) == 5
    assert all(n["caught"] for n in negs), negs


def test_formal_audit_finds_all_key_scripts_and_external_restrictions():
    rep = formal_audit.audit_formal_scripts(ROOT)
    assert rep["key_scripts_present"] == rep["audited_key_scripts"]
    assert rep["total_formal_scripts_in_repo"] >= 50
    assert rep["external_conditional_restrictions"][0]["check"] == "direct_lane_equiv_S0_vs_S7"


def test_mutation_catalog_has_25_unique_anchors():
    rep = lane_c_mutation.verify_anchors_only(ROOT / "src")
    assert rep["total"] == 25
    assert rep["anchors_unique_ok"] == 25, rep
    assert rep["anchors_missing"] == []
    assert rep["anchors_ambiguous"] == []


def test_sram_clk_arc_rejects_unqualified_liberty_and_handles_zero_bytes(tmp_path: Path):
    fake_lib = tmp_path / "fake.lib"
    fake_lib.write_text("library(fake){}", encoding="utf-8")
    ledger = tmp_path / "ledger.csv"
    ledger.write_text("time_ns,A_MEN,A_WEN,A_REN\n10,0,0,1\n30,1,0,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not an exact qualified stock macro model"):
        sram_clk_arc_activity.measure(
            fake_lib, ledger, 0, 40, 10, 20, "a" * 40, delivered_bytes=0
        )


def test_sram_clk_arc_rejects_illegal_wen_ren_and_missing_edges(tmp_path: Path, monkeypatch):
    # Test strict CSV/edge validation using a synthetic allowlisted model hash (test-only).
    body = (
        'internal_power unit : "1e-12 * J/toggle";\n'
        'leakage_power_unit : "1nW";\n'
        'cell_leakage_power : 100;\n'
        'pin (A_CLK) {\n'
        + "\n".join(
            f'  internal_power () {{ when : "{" & ".join((("A_MEN" if m else "!A_MEN"), ("A_WEN" if w else "!A_WEN"), ("A_REN" if r else "!A_REN")))}"; '
            f'rise_power("scalar") {{ values (10); }} fall_power("scalar") {{ values (0); }} }}'
            for m in (0, 1) for w in (0, 1) for r in (0, 1)
        )
        + "\n}\n"
    ).encode("utf-8")
    syn_lib = tmp_path / "syn.lib"
    syn_lib.write_bytes(body)
    digest = hashlib.sha256(body).hexdigest()
    monkeypatch.setitem(sram_clk_arc_activity.STOCK_LIBERTY, digest, "synthetic_unit_test_only")

    # 1. Valid 4-edge window, 0 delivered bytes -> N/A (not zero!)
    ok_ledger = tmp_path / "ok.csv"
    ok_ledger.write_text("time_ns,A_MEN,A_WEN,A_REN\n10,1,0,1\n30,1,1,0\n50,0,0,1\n70,0,1,0\n", encoding="utf-8")
    res0 = sram_clk_arc_activity.measure(syn_lib, ok_ledger, 0, 80, 10, 20, "b" * 40, delivered_bytes=0)
    assert res0["enabled_reads"] == 1
    assert res0["enabled_writes"] == 1
    assert res0["macro_clk_arc_plus_leak_pJ_per_delivered_byte"] == "N/A"
    assert Decimal(res0["liberty_estimated_clock_arc_energy_pJ"]) == Decimal("40")

    # 2. Valid 4-edge window, 2 delivered bytes -> exact (40 + 100*80*1e-6)/2
    res2 = sram_clk_arc_activity.measure(syn_lib, ok_ledger, 0, 80, 10, 20, "b" * 40, delivered_bytes=2)
    assert Decimal(res2["macro_clk_arc_plus_leak_pJ_per_delivered_byte"]) == Decimal("20.004")

    # 3. Illegal WEN==REN rejected
    bad_ledger = tmp_path / "bad.csv"
    bad_ledger.write_text("time_ns,A_MEN,A_WEN,A_REN\n10,1,1,1\n30,0,0,1\n50,0,0,1\n70,0,0,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="complementary"):
        sram_clk_arc_activity.measure(syn_lib, bad_ledger, 0, 80, 10, 20, "b" * 40)

    # 4. Missing edge rejected
    short_ledger = tmp_path / "short.csv"
    short_ledger.write_text("time_ns,A_MEN,A_WEN,A_REN\n10,1,0,1\n30,0,0,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="truncated"):
        sram_clk_arc_activity.measure(syn_lib, short_ledger, 0, 80, 10, 20, "b" * 40)
