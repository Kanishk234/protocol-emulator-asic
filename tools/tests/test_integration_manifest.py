"""Tests for Issue #14 integration manifest & explicit-denominator traceability ledger."""
from __future__ import annotations

import integration_manifest as im


def test_manifest_and_ledger_invariants():
    manifest = im.build_manifest()
    ledger = im.build_traceability_ledger()
    im.validate_artifacts(manifest, ledger)
    assert manifest["pinned_refs"]["main"] == "fbf229cb3fc2f51e157d7e94cc9827218be8f882"
    assert manifest["pr23_v12_expected_delta"]["hold_until"] == "2027-01-18"
    # Ensure hard-vetoed proposals stay explicitly documented
    vetoed_ids = {v["id"] for v in manifest["vetoed_proposals"]}
    assert {"P5", "P7", "P9", "P10"} <= vetoed_ids
    # Ensure zero skips counted as passes and all 5 criteria covered
    assert ledger["zero_skips_as_passes"] is True
    assert ledger["denominator_total"] == len(ledger["items"])
    assert {r["criterion"] for r in ledger["items"]} == {"C1", "C2", "C3", "C4", "C5"}


def test_validate_catches_tampered_skip_as_pass():
    manifest = im.build_manifest()
    ledger = im.build_traceability_ledger()
    ledger["items"][0]["skip_counted_as_pass"] = True
    ledger["zero_skips_as_passes"] = False
    try:
        im.validate_artifacts(manifest, ledger)
    except ValueError as exc:
        assert "skip" in str(exc).lower()
    else:
        raise AssertionError("Expected ValueError for skip_counted_as_pass=True")


def test_pr23_conflicts_and_failures_recorded():
    manifest = im.build_manifest()
    delta = manifest["pr23_v12_expected_delta"]
    checks = {f["check"] for f in delta["failures"]}
    assert "observed-bins (chip_tap, icarus)" in checks
    assert "observed-bins (chip_tap, verilator)" in checks
    assert "gds" in checks
    assert "audit" in checks
    assert "src/trw_chip.v" in delta["conflicts_with_pr17"]
