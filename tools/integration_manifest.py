"""Declarative Issue #14 integration configuration matrix, PR #23 spec-delta,
and explicit-denominator requirements-to-tests traceability ledger.

Read-only metadata generator & validator: never modifies src/, macro/, info.yaml,
frozen workflows, release tags, or open PR branches.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_MANIFEST = ROOT / "docs" / "reports" / "issue14_integration_manifest.json"
OUT_LEDGER = ROOT / "docs" / "reports" / "issue14_traceability_ledger.json"

PINNED_REFS = {
    "v1.1.0": "a04661389a8c6cf2ca8123534ca801d7d2bfed6d",
    "main": "fbf229cb3fc2f51e157d7e94cc9827218be8f882",
    "pr17_latency": "e0bbdefc7058ee6fff19c42569685c0f028172a4",
    "pr22_fairness": "7239a7454b7e97a604e3f0a98827ee04b9032c52",
    "pr23_v12": "cca0cc1aa76da5956910db5c9621053722a8934b",
    "pr24_ppa": "07b69da0a837faa7c96a6686adc5c9c9778d2bfd",
}

MERGED_MILESTONES = [
    {"pr": 4, "merge_commit": "f9e37cf4ae3f4b76e6246eeb623e4c9aa995680a", "scope": "Combined BITSYNC and data-loss (P1-P7)"},
    {"pr": 15, "merge_commit": "cfcc3a0028b63bb73772789efd6fd0eca900fa28", "scope": "HOST_OUT SPI read alignment"},
    {"pr": 16, "merge_commit": "a04661389a8c6cf2ca8123534ca801d7d2bfed6d", "scope": "PYNQ-Z2 FPGA build and test results (v1.1.0)"},
    {"pr": 19, "merge_commit": "af54d81a1f663b492d685e62bf3118ab420fadfc", "scope": "Compiler admission contract, GCD fast-path, witness checker, TEG ceiling (#9)"},
    {"pr": 20, "merge_commit": "d2649782e8147665be2f54be3c78b043043b7106", "scope": "Finite UART, SPI, I2C, and mixed operating envelopes (#12)"},
    {"pr": 21, "merge_commit": "61d1f224b438d1ea31a3d4d8b3f765feb5e1f5dc", "scope": "SRAM bandwidth characterization & isolated variants C0/C2/C3/C4_mod2/C4_wc (#10)"},
]

PROTECTED_PATHS = (
    "src/",
    "macro/",
    "info.yaml",
    "tools/tripwire_spec.py",
    ".github/workflows/gds.yaml",
    ".github/workflows/test.yaml",
    ".github/workflows/docs.yaml",
    ".github/workflows/fpga.yaml",
)

# Read-only v1.2 spec-delta record (PR #23, cca0cc1a; DO NOT MERGE before Jan 18, 2027).
PR23_V12_EXPECTED_DELTA = {
    "pr": 23,
    "head": PINNED_REFS["pr23_v12"],
    "hold_until": "2027-01-18",
    "ci_summary_checked": {"total": 78, "success": 71, "skipped": 3, "failed": 4},
    "failures": [
        {
            "check": "observed-bins (chip_tap, icarus)",
            "classification": "spec_delta_test_mismatch",
            "detail": "test_internal/chip/test_chip_tap_saturation.py:40 asserts HOST_OUT tap=1 readback; PR #23 BUG #167 intentionally forces HOST_OUT always blocking (tap=0).",
        },
        {
            "check": "observed-bins (chip_tap, verilator)",
            "classification": "spec_delta_test_mismatch",
            "detail": "Same BUG #167 HOST_OUT blocking contract mismatch as Icarus.",
        },
        {
            "check": "gds",
            "classification": "physical_closure_failure",
            "detail": "LibreLane failed on nom_slow_1p08V_125C setup violations, MaxSlewViolations, and DRT missing-route warnings (hold6553/A net _00000_ + 2001 similar). LVS/KLayout DRC/Routing DRC/Illegal Overlap reported clear.",
        },
        {
            "check": "audit",
            "classification": "expected_freeze_policy_failure",
            "detail": "ValueError: Changed qualified physical input: src/trw_chip.v (expected because v1.1.0 is frozen).",
        },
    ],
    "conflicts_with_main": ["docs/WORKLOG.md"],
    "conflicts_with_pr17": ["src/trw_chip.v", "test_internal/chip/tb_chip.v"],
    "overlaps_with_pr17": ["src/trw_chip.v", "src/trw_host.v", "test_internal/chip/tb_chip.v"],
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_output(repo: Path, *args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip()


def compute_merge_matrix(repo: Path = ROOT) -> dict:
    """Compute read-only git merge-tree compatibility if refs are locally available."""
    available = {}
    for label, ref in [
        ("main", "main"),
        ("v1.1.0", "v1.1.0"),
        ("pr/17", "pr/17"),
        ("pr/22", "pr/22"),
        ("pr/23", "pr/23"),
        ("pr/24", "pr/24"),
    ]:
        rc, out = _git_output(repo, "rev-parse", "--verify", ref)
        if rc == 0:
            available[label] = out

    results = {}
    if "main" in available:
        for label in ("pr/17", "pr/22", "pr/23", "pr/24"):
            if label not in available:
                continue
            rc, out = _git_output(repo, "merge-tree", "--write-tree", "main", label)
            conflicts = [line for line in out.splitlines() if "CONFLICT" in line]
            results[f"main+{label}"] = {"clean": rc == 0, "conflicts": conflicts}
    for a, b in (("pr/17", "pr/22"), ("pr/17", "pr/23"), ("pr/17", "pr/24"), ("pr/22", "pr/23"), ("pr/22", "pr/24"), ("pr/23", "pr/24")):
        if a in available and b in available:
            rc, out = _git_output(repo, "merge-tree", "--write-tree", a, b)
            conflicts = [line for line in out.splitlines() if "CONFLICT" in line]
            results[f"{a}+{b}"] = {"clean": rc == 0, "conflicts": conflicts}
    return {"refs_present": available, "merge_tree": results}


def build_manifest(repo: Path = ROOT) -> dict:
    q14_dir = repo / "test_internal" / "integration_q14"
    patch_hashes = {}
    if (q14_dir / "patches").is_dir():
        for p in sorted((q14_dir / "patches").glob("*.patch")):
            patch_hashes[str(p.relative_to(repo)).replace("\\", "/")] = sha256_file(p)
    src_hashes = {
        name: sha256_file(repo / "src" / name)
        for name in ("trw_chip.v", "trw_lane.v", "trw_host.v", "trw_pin_unit.v", "trw_pin_bs.v")
        if (repo / "src" / name).is_file()
    }
    return {
        "schema": "tripwire.issue14.integration_manifest.v1",
        "pinned_refs": PINNED_REFS,
        "merged_milestones": MERGED_MILESTONES,
        "protected_prefixes": list(PROTECTED_PATHS),
        "configurations": [
            {"id": "A_v110", "ref": PINNED_REFS["v1.1.0"], "role": "frozen_submission", "mutable": False, "status": "read_only_reference"},
            {"id": "B_main", "ref": PINNED_REFS["main"], "role": "merged_stock_baseline", "mutable": False, "ci_checks": "79/79 success"},
            {"id": "C_main_pr17_off", "refs": [PINNED_REFS["main"], PINNED_REFS["pr17_latency"]], "option": "ENABLE_AUTONOMOUS=0", "role": "default_off_compatibility", "status": "merge_tree_clean_9_protected_files_untested_on_new_main"},
            {"id": "D_pr17_on", "ref": PINNED_REFS["pr17_latency"], "option": "ENABLE_AUTONOMOUS=1", "role": "experimental_latency", "ci_checks": "68/68 success on parent f14710ed (+5/-103 vs main)"},
            {"id": "E_sram_variants", "ref": PINNED_REFS["main"], "variants": ["C0", "C2", "C3", "C4_mod2", "C4_wc"], "role": "isolated_sram_candidates_merged_pr21", "status": "digitally_qualified_not_adopted"},
            {"id": "F_fairness_variants", "ref": PINNED_REFS["pr22_fairness"], "variants": ["S0", "S2", "S3", "S4", "S7_toggle", "S7_toggle_C2", "S7_toggle_C4wc"], "role": "isolated_fairness_candidates_draft_pr22", "ci_checks": "69/69 success; unit.yaml conflict with main"},
            {"id": "G_pr23_v12", "ref": PINNED_REFS["pr23_v12"], "role": "team_v12_candidate", "hold_until": "2027-01-18", "ci_checks": "71/78 (chip_tap x2, gds, audit failed)"},
            {"id": "H_integrated_S7_C4wc", "base": PINNED_REFS["main"], "variants": ["S0_C0", "S0_C4wc", "S7_C0", "S7_C4wc", "S2_neg"], "role": "isolated_cross_feature_candidate_issue14", "status": "active_qualification_target"},
            {"id": "I_pr24_ppa_tools", "ref": PINNED_REFS["pr24_ppa"], "role": "physical_baseline_and_sram_activity_helper", "ci_checks": "69/69 success; clean merge with main"},
        ],
        "pr23_v12_expected_delta": PR23_V12_EXPECTED_DELTA,
        "git_merge_matrix": compute_merge_matrix(repo),
        "main_key_src_sha256": src_hashes,
        "q14_patch_sha256": patch_hashes,
        "vetoed_proposals": [
            {"id": "P5", "score": 45, "reason": "From-scratch C++ HyPFuzz harness: low ROI and unrunnable on local Windows."},
            {"id": "P7", "score": 35, "reason": "HARD VETO: Hours-long multi-corner LibreLane GDS x2 breaches free CI budget; PR17+PR23 unmergeable; PR23 pre-Jan-18 hold."},
            {"id": "P9", "score": 30, "reason": "HARD VETO: FPGA-in-the-loop fuzzing requires unavailable PYNQ-Z2 hardware (owned under #18)."},
            {"id": "P10", "score": 25, "reason": "HARD VETO: Rocq/Koika RTL rewrite violates src/*.v freeze and verifies a different artifact."},
        ],
    }


def build_traceability_ledger() -> dict:
    """Explicit-denominator requirements-to-tests ledger (no skips counted as passes!)."""
    items = [
        {"id": "I14-C1-ADM", "criterion": "C1", "domain": "Compiler admission vs producer/consumer obligations", "config": "B_main", "tests": ["tools/tripc/tests/test_admission.py", "test_internal/chan/test_admission_monitor.py"], "status": "pass_on_main_ci", "skip_counted_as_pass": False},
        {"id": "I14-C1-MOD", "criterion": "C1", "domain": "Cross-feature Python differential stress (5 urgent-chain=6 programs + admission tamper + SRAM C0/C2/C4_wc)", "config": "H_integrated_S7_C4wc", "tests": ["tools/tripsim/tests/test_integration_q14.py"], "status": "pass_local", "skip_counted_as_pass": False},
        {"id": "I14-C1-ENV", "criterion": "C1", "domain": "UART/SPI/I2C/mixed operating envelopes (#12)", "config": "B_main", "tests": ["test_internal/chip/test_envelope_uart.py", "test_internal/chip/test_envelope_spi.py", "test_internal/chip/test_envelope_i2c.py", "test_internal/chip/test_envelope_mixed.py"], "status": "pass_on_main_ci", "skip_counted_as_pass": False},
        {"id": "I14-C1-DL", "criterion": "C1", "domain": "Data-loss fixes, BITSYNC abort/status priority, FIFO/tap saturation", "config": "B_main", "tests": ["test_internal/chip/test_data_loss_i2c_recovery.py", "test_internal/chip/test_data_loss_sram_return.py", "test_internal/chip/test_chip_tap_saturation.py"], "status": "pass_on_main_ci", "skip_counted_as_pass": False},
        {"id": "I14-C1-SRAM", "criterion": "C1", "domain": "SRAM arbitration, wrap, lookahead, C0/C2/C4_wc (#10)", "config": "E_sram_variants", "tests": ["test_internal/sram_bw/test_sram_bw.py", "test_internal/sram_bw/check_synth_formal.py"], "status": "pass_on_main_ci", "skip_counted_as_pass": False},
        {"id": "I14-C1-INT", "criterion": "C1", "domain": "Cross-feature integration: S7_toggle + C4_wc + urgent-chain=6 + 8 Mbaud + triple flood", "config": "H_integrated_S7_C4wc", "tests": ["test_internal/integration_q14/test_integration_q14.py", "tools/tripsim/tests/test_integration_q14.py"], "status": "pending_q14_ci", "skip_counted_as_pass": False},
        {"id": "I14-C1-DFORM", "criterion": "C1", "domain": "Direct trw_lane.v formal equivalence (S7 vs S0), safety & C4_wc+S7 arbiter proof", "config": "H_integrated_S7_C4wc", "tests": ["test_internal/integration_q14/check_direct_formal.py"], "status": "pending_q14_ci", "skip_counted_as_pass": False},
        {"id": "I14-C1-PR17", "criterion": "C1", "domain": "PR #17 latency opt-in/off compatibility on current main", "config": "C_main_pr17_off / D_pr17_on", "tests": ["test_internal/chip/test_autonomous_production.py (on PR #17 parent f14710ed)"], "status": "deferred_requires_rebase_onto_main", "skip_counted_as_pass": False},
        {"id": "I14-C1-PR23", "criterion": "C1", "domain": "PR #23 v1.2 fault fixes & BUG #167 chip_tap spec-delta", "config": "G_pr23_v12", "tests": ["PR #23 check-runs (cca0cc1a)"], "status": "blocked_v12_hold_and_failures", "skip_counted_as_pass": False},
        {"id": "I14-C2-DEC", "criterion": "C2", "domain": "Independent protocol decoders (sigrok-cli UART & I2C + existing main captures)", "config": "H_integrated_S7_C4wc", "tests": ["test_internal/integration_q14/test_integration_q14.py (sigrok-cli)"], "status": "pending_q14_ci", "skip_counted_as_pass": False},
        {"id": "I14-C2-COV", "criterion": "C2", "domain": "Structural line/branch/toggle coverage (explicit denominator on main)", "config": "B_main", "tests": ["docs/reports/phase4_coverage_closure.json", ".github/workflows/phase4-functional.yaml (56 jobs)"], "status": "pass_on_main_ci", "skip_counted_as_pass": False},
        {"id": "I14-C2-WIN-SIGROK", "criterion": "C2", "domain": "Local Windows sigrok-cli/Icarus/Verilator/Yosys/SBY/WSL execution", "config": "local_windows", "tests": ["unavailable locally; WSL E_ACCESSDENIED"], "status": "blocked_local_env_covered_by_ci", "skip_counted_as_pass": False},
        {"id": "I14-C3-PPA", "criterion": "C3", "domain": "Fresh PnR/STA/GDS/SDF on integrated S7_toggle_C4wc", "config": "H_integrated_S7_C4wc", "tests": ["deferred to Issue #13 post-RTL-adoption"], "status": "deferred_issue13", "skip_counted_as_pass": False},
        {"id": "I14-C3-PR23-GDS", "criterion": "C3", "domain": "PR #23 v1.2 GDS closure (nom_slow_1p08V_125C setup/slew/hold-pin)", "config": "G_pr23_v12", "tests": ["PR #23 gds job 160368593620"], "status": "failed_on_pr23", "skip_counted_as_pass": False},
        {"id": "I14-C4-FPGA", "criterion": "C4", "domain": "PYNQ-Z2 FPGA & external electrical validation (#18)", "config": "hardware", "tests": ["owned by team under Issue #18"], "status": "deferred_issue18", "skip_counted_as_pass": False},
        {"id": "I14-C5-REP", "criterion": "C5", "domain": "Reproducible manifest, independent audit & PR handoff", "config": "H_integrated_S7_C4wc", "tests": ["tools/integration_manifest.py", "tools/tests/test_integration_manifest.py"], "status": "pass_local", "skip_counted_as_pass": False},
    ]
    counts: dict[str, int] = {}
    for row in items:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    return {
        "schema": "tripwire.issue14.traceability_ledger.v1",
        "denominator_total": len(items),
        "status_counts": dict(sorted(counts.items())),
        "zero_skips_as_passes": all(not r["skip_counted_as_pass"] for r in items),
        "items": items,
    }


def validate_artifacts(manifest: dict, ledger: dict) -> None:
    if not ledger["zero_skips_as_passes"]:
        raise ValueError("Ledger contains a skip counted as a pass")
    if ledger["denominator_total"] != len(ledger["items"]):
        raise ValueError("Ledger denominator mismatch")
    criteria = {row["criterion"] for row in ledger["items"]}
    missing = {"C1", "C2", "C3", "C4", "C5"} - criteria
    if missing:
        raise ValueError(f"Orphaned Issue #14 criteria: {sorted(missing)}")
    if not manifest.get("pr23_v12_expected_delta", {}).get("failures"):
        raise ValueError("Missing PR #23 expected delta failures")
    if manifest["pr23_v12_expected_delta"]["hold_until"] != "2027-01-18":
        raise ValueError("PR #23 hold date altered")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write", action="store_true", help="Write JSON artifacts under docs/reports/")
    ap.add_argument("--check", action="store_true", help="Validate generated JSON artifacts")
    args = ap.parse_args()
    manifest = build_manifest(ROOT)
    ledger = build_traceability_ledger()
    validate_artifacts(manifest, ledger)
    if args.write:
        OUT_MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n")
        OUT_LEDGER.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"Wrote {OUT_MANIFEST} and {OUT_LEDGER}")
    if args.check:
        if json.loads(OUT_MANIFEST.read_text(encoding="utf-8"))["pinned_refs"] != PINNED_REFS:
            raise SystemExit("Manifest pinned_refs drift")
        validate_artifacts(
            json.loads(OUT_MANIFEST.read_text(encoding="utf-8")),
            json.loads(OUT_LEDGER.read_text(encoding="utf-8")),
        )
        print("OK: integration manifest and traceability ledger valid")


if __name__ == "__main__":
    main()
