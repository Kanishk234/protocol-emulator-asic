#!/usr/bin/env python3
"""Lane C formal proof-assumption & cover-reachability inventory (Phase 1).

Statically audits existing formal scripts in scripts/formal_*.py to classify proof mode
(unbounded prove / bounded BMC / cover / conditional), explicit assumptions, and
negative controls — without claiming unrestricted equivalence or rerunning all historical proofs.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

KEY_PROOFS = [
    ("scripts/formal_channels.py", "Channel fabric ownership, backpressure & tap/blocking semantics"),
    ("scripts/formal_lane_isolation.py", "Lane isolation & state separation"),
    ("scripts/formal_lane_host_guard.py", "Lane host-write guard"),
    ("scripts/formal_sram_rotation.py", "Fixed mod-4 SRAM rotation (slot 0=L0, 1=L1, 2=idle, 3=host)"),
    ("scripts/formal_scheduler.py", "Scheduler invariants"),
    ("scripts/formal_lean_disabled_state.py", "Lean-unit disabled-state safety & reachability"),
    ("scripts/formal_pin_rx.py", "Pin RX framing & sample-point checks"),
    ("scripts/formal_pin_unit.py", "Pin unit arbitration & flags"),
    ("scripts/formal_tx_arithmetic.py", "TX arithmetic proof"),
    ("scripts/formal_status_queue.py", "Status queue bounds"),
    ("scripts/formal_i2c_prefix_composition.py", "Cold I2C prefix guard-safety composition"),
]


def audit_formal_scripts(root: Path = ROOT) -> dict:
    entries = []
    for rel, desc in KEY_PROOFS:
        p = root / rel
        if not p.exists():
            entries.append({"script": rel, "desc": desc, "present": False})
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        # Also inspect any referenced formal/*.sv and formal/*.sby files!
        refs = sorted(set(re.findall(r"formal/[A-Za-z0-9_./-]+\.(?:sv|sby|v)", txt)))
        combined = txt
        for ref in refs:
            rp = root / ref
            if rp.exists():
                combined += "\n" + rp.read_text(encoding="utf-8", errors="replace")
        has_prove = bool(re.search(r"mode\s+prove|\bTASKS\b.*prove|'prove'|\"prove\"", combined))
        has_bmc = bool(re.search(r"mode\s+bmc|'bmc'|\"bmc\"", combined))
        has_cover = bool(re.search(r"mode\s+cover|\bcover\s*\(|_cover\b", combined))
        n_assume = len(re.findall(r"\bassume\s*\(", combined))
        n_assert = len(re.findall(r"\bassert\s*\(", combined))
        n_cover = len(re.findall(r"\bcover\s*\(", combined))
        has_negctrl = bool(re.search(r"neg|mutat|fault|corrupt|bad_|wrong_", txt, re.I))
        mode_labels = []
        if has_prove:
            mode_labels.append("unbounded_prove_or_k_ind")
        if has_bmc:
            mode_labels.append("bounded_bmc")
        if has_cover:
            mode_labels.append("cover_reachability")
        entries.append({
            "script": rel,
            "desc": desc,
            "present": True,
            "referenced_formal_files": refs,
            "modes_detected": mode_labels,
            "assume_count": n_assume,
            "assert_count": n_assert,
            "cover_count": n_cover,
            "has_negative_control_markers": has_negctrl,
        })

    # Explicitly record the known conditional restrictions from draft PR #25 (unmerged).
    external_restrictions = [
        {
            "source": "draft PR #25 (f38c23c6, unmerged — NOT part of v1.1.0)",
            "check": "direct_lane_equiv_S0_vs_S7",
            "mode": "bounded_bmc (depth 6) + cover",
            "assumptions": [
                "!(!f_rt_ok && f_u_any && f_nu_any)  // S0 ignores urgent when !rt_ok; S7 prioritizes urgent",
                "f_u_streak < 2'd3                   // no active yield-to-non-urgent",
                "cls_cnt <= 2'd1                     // <= 1 non-urgent ready class",
                "sticky-high out_all_taken contract  // matches trw_fabric.v",
            ],
            "note": "Do NOT represent as unrestricted equivalence.",
        }
    ]

    all_formal_files = sorted(str(p.relative_to(root)).replace("\\", "/") for p in (root / "scripts").glob("formal_*.py"))
    return {
        "schema": "tripwire.phase1.formal_audit.v1",
        "total_formal_scripts_in_repo": len(all_formal_files),
        "audited_key_scripts": len(entries),
        "key_scripts_present": sum(1 for e in entries if e["present"]),
        "key_scripts_with_cover": sum(1 for e in entries if e.get("cover_count", 0) > 0),
        "key_scripts_with_negctrl": sum(1 for e in entries if e.get("has_negative_control_markers")),
        "entries": entries,
        "external_conditional_restrictions": external_restrictions,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()
    rep = audit_formal_scripts()
    text = json.dumps(rep, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
