#!/usr/bin/env python3
"""Lane C structural top-level connectivity & contract audit (Phase 1).

Uses spec/tripwire.yaml as the official oracle to verify logical connectivity in
src/tt_um_tripwire.v, src/trw_chip.v, and src/trw_sram.v (distinguishing logical
connectivity from physical routing/STA/LVS).

Includes 5 deliberate negative controls executed against isolated temp copies of src/.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(src_dir: Path, name: str) -> str:
    return (src_dir / name).read_text(encoding="utf-8")


def _strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//.*?$", "", text, flags=re.M)
    return text


def audit_structural(src_dir: Path, spec_path: Path | None = None) -> dict:
    """Audit logical top-level connectivity and SRAM/pin contracts against spec oracle."""
    spec_path = spec_path or (ROOT / "spec" / "tripwire.yaml")
    spec_text = spec_path.read_text(encoding="utf-8")
    checks: list[dict] = []

    def rec(cid: str, ok: bool, detail: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "detail": detail})

    tt = _strip_comments(_read(src_dir, "tt_um_tripwire.v"))
    chip = _strip_comments(_read(src_dir, "trw_chip.v"))
    sram = _strip_comments(_read(src_dir, "trw_sram.v"))

    # 1. tt_um_tripwire wrapper binds all 8 Tiny Tapeout ports directly to trw_chip.
    for port in ("ui_in", "uo_out", "uio_in", "uio_out", "uio_oe", "ena", "clk", "rst_n"):
        ok = bool(re.search(rf"\.{port}\s*\(\s*{port}\s*\)", tt))
        rec(f"tt_port_{port}", ok, f"tt_um_tripwire.{port} -> u_chip.{port}")

    # 2. Host pad map matches spec/tripwire.yaml: host: [ui4, ui5, ui6, uo3, uo6]
    import yaml
    spec_data = yaml.safe_load(spec_text)
    host_list = spec_data.get("pads", {}).get("host", [])
    host_spec_ok = host_list == ["ui4", "ui5", "ui6", "uo3", "uo6"]
    rec(
        "spec_host_pins_present",
        host_spec_ok,
        f"spec/tripwire.yaml pads.host = {host_list} (expected [ui4, ui5, ui6, uo3, uo6])",
    )
    rec(
        "chip_host_inputs",
        bool(re.search(r"\.csn\s*\(\s*ui_s\[4\]\s*\)", chip))
        and bool(re.search(r"\.sck\s*\(\s*ui_s\[5\]\s*\)", chip))
        and bool(re.search(r"\.mosi\s*\(\s*ui_s\[6\]\s*\)", chip)),
        "ui_s[4]=CS_n, ui_s[5]=SCK, ui_s[6]=MOSI wired to u_host",
    )
    rec(
        "chip_uo_out_map",
        bool(re.search(r"assign\s+uo_out\s*=\s*\{\s*pad_out\[7\]\s*,\s*irq\s*,\s*pad_out\[5:4\]\s*,\s*miso\s*,\s*pad_out\[2:0\]\s*\}", chip)),
        "uo_out = {pad_out[7], irq, pad_out[5:4], miso, pad_out[2:0]} (uo3=MISO, uo6=IRQ)",
    )
    rec(
        "chip_uio_owner_map",
        bool(re.search(r"assign\s+uio_out\s*=\s*pad_out\[15:8\]", chip))
        and bool(re.search(r"assign\s+uio_oe\s*=\s*pad_oe\[15:8\]", chip)),
        "uio_out/uio_oe driven from pad_out/pad_oe[15:8]",
    )

    # 3. 2-FF input synchronizer & pad bus ordering (P1/P7).
    rec(
        "chip_input_sync_16b",
        bool(re.search(r"trw_sync\s+#\(\.W\s*\(16\)\)\s+u_sync\s*\(\s*\.clk\s*\(\s*clk\s*\)\s*,\s*\.d\s*\(\s*\{\s*uio_in\s*,\s*ui_in\s*\}\s*\)\s*,\s*\.q\s*\(\s*s\s*\)\s*\)", chip)),
        "16-bit trw_sync synchronizes {uio_in, ui_in} before internal use",
    )
    rec(
        "chip_pad_bus_24b",
        bool(re.search(r"wire\s+\[23:0\]\s+pads\s*=\s*\{\s*uio_s\s*,\s*uo_out\s*,\s*ui_s\s*\}", chip)),
        "pads[23:0] = {uio_s, uo_out, ui_s} (units see synchronized inputs + uo_out loopback)",
    )

    # 4. Fixed SRAM rotation & reset-gated wrapper contracts (R1).
    rec(
        "chip_sram_host_slot3",
        bool(re.search(r"\.host_slot\s*\(\s*slot\s*==\s*2'd3\s*\)", chip)),
        "u_host.host_slot bound strictly to slot == 2'd3",
    )
    rec(
        "chip_sram_lane_slot_k",
        bool(re.search(r"\.my_slot\s*\(\s*slot\s*==\s*k\s*\)", chip)),
        "u_lane.my_slot bound strictly to slot == k",
    )
    rec(
        "chip_sram_rst_clk",
        bool(re.search(r"trw_sram\s+u_sram\s*\([^)]*\.clk\s*\(\s*clk\s*\)[^)]*\.rst_n\s*\(\s*rst_n\s*\)", chip, flags=re.S)),
        "u_sram receives chip clk and rst_n",
    )
    rec(
        "chip_tnow_sync_reset",
        bool(re.search(r"if\s*\(\s*!rst_n\s*\)\s*tnow\s*<=\s*16'd0", chip)),
        "tnow resets synchronously to 0 on !rst_n",
    )

    # 5. SRAM macro pin ties & BIST-disabled contract.
    rec(
        "sram_men_rst_gated",
        bool(re.search(r"wire\s+men\s*=\s*en\s*&&\s*rst_n\s*;", sram))
        and bool(re.search(r"\.A_MEN\s*\(\s*men\s*\)", sram)),
        "A_MEN gated by en && rst_n",
    )
    rec(
        "sram_wen_ren_complementary",
        bool(re.search(r"\.A_WEN\s*\(\s*we\s*\)", sram))
        and bool(re.search(r"\.A_REN\s*\(\s*!we\s*\)", sram)),
        "A_WEN=we, A_REN=!we (never simultaneously high)",
    )
    rec(
        "sram_dly_bm_fixed",
        bool(re.search(r"\.A_DLY\s*\(\s*1'b1\s*\)", sram))
        and bool(re.search(r"\.A_BM\s*\(\s*16'hFFFF\s*\)", sram)),
        "A_DLY=1'b1 and A_BM=16'hFFFF",
    )
    bist_ports = {
        "A_BIST_CLK": "1'b0",
        "A_BIST_EN": "1'b0",
        "A_BIST_MEN": "1'b0",
        "A_BIST_WEN": "1'b0",
        "A_BIST_REN": "1'b0",
        "A_BIST_ADDR": "9'd0",
        "A_BIST_DIN": "16'd0",
        "A_BIST_BM": "16'd0",
    }
    bist_bad = [
        p for p, val in bist_ports.items()
        if not re.search(rf"\.{p}\s*\(\s*{re.escape(val)}\s*\)", sram)
    ]
    rec(
        "sram_bist_tied_off",
        len(bist_bad) == 0,
        "all 8 A_BIST_* pins tied off" if not bist_bad else f"bad BIST pins: {bist_bad}",
    )
    rec(
        "sram_instance_name_sram",
        bool(re.search(r"RM_IHPSG13_1P_512x16_c2_bm_bist\s+sram\s*\(", sram)),
        "macro instance named `sram` (matches config.json u_sram.sram)",
    )

    # 6. Delivered top defaults: optional experimental parameters off (-1).
    rec(
        "chip_optins_default_off",
        bool(re.search(r"parameter\s+integer\s+RX_EXTRA_SLOT_UNIT\s*=\s*-1", chip))
        and bool(re.search(r"parameter\s+integer\s+RX_EVENT_FENCE_UNIT\s*=\s*-1", chip)),
        "RX_EXTRA_SLOT_UNIT=-1 and RX_EVENT_FENCE_UNIT=-1 in delivered trw_chip.v",
    )

    passed = sum(1 for c in checks if c["ok"])
    failed = [c for c in checks if not c["ok"]]
    return {
        "schema": "tripwire.phase1.top_wiring.v1",
        "scope": "logical connectivity & contract audit (not physical routing/STA/LVS)",
        "total_checks": len(checks),
        "passed": passed,
        "failed_count": len(failed),
        "all_ok": len(failed) == 0,
        "failed": failed,
        "checks": checks,
    }


NEGATIVE_CONTROLS = [
    ("neg_swap_miso_irq", "trw_chip.v",
     "assign uo_out  = {pad_out[7], irq, pad_out[5:4], miso, pad_out[2:0]};",
     "assign uo_out  = {pad_out[7], miso, pad_out[5:4], irq, pad_out[2:0]};",
     "chip_uo_out_map"),
    ("neg_host_slot_always_on", "trw_chip.v",
     ".host_slot (slot == 2'd3)",
     ".host_slot (1'b1)",
     "chip_sram_host_slot3"),
    ("neg_sram_bist_enabled", "trw_sram.v",
     ".A_BIST_EN   (1'b0)",
     ".A_BIST_EN   (1'b1)",
     "sram_bist_tied_off"),
    ("neg_sram_ren_not_inverted", "trw_sram.v",
     ".A_REN       (!we)",
     ".A_REN       (we)",
     "sram_wen_ren_complementary"),
    ("neg_optin_extra_slot_on", "trw_chip.v",
     "parameter integer RX_EXTRA_SLOT_UNIT = -1",
     "parameter integer RX_EXTRA_SLOT_UNIT = 1",
     "chip_optins_default_off"),
]


def run_negative_controls(src_dir: Path) -> list[dict]:
    results = []
    for cid, fname, old, new, expected_fail_id in NEGATIVE_CONTROLS:
        with tempfile.TemporaryDirectory(prefix=f"tw_neg_{cid}_") as td:
            tmp_src = Path(td) / "src"
            shutil.copytree(src_dir, tmp_src)
            target = tmp_src / fname
            txt = target.read_text(encoding="utf-8")
            if old not in txt:
                results.append({"id": cid, "caught": False, "reason": f"anchor missing: {old}"})
                continue
            target.write_text(txt.replace(old, new, 1), encoding="utf-8")
            res = audit_structural(tmp_src)
            failed_ids = {f["id"] for f in res["failed"]}
            caught = expected_fail_id in failed_ids
            results.append({
                "id": cid,
                "expected_fail_id": expected_fail_id,
                "actual_failed_ids": sorted(failed_ids),
                "caught": caught,
            })
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, default=ROOT / "src")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--with-negative-controls", action="store_true")
    args = ap.parse_args()
    rep = audit_structural(args.src)
    if args.with_negative_controls:
        negs = run_negative_controls(args.src)
        rep["negative_controls"] = negs
        rep["negative_controls_caught"] = sum(1 for n in negs if n["caught"])
        rep["negative_controls_total"] = len(negs)
        neg_ok = all(n["caught"] for n in negs)
    else:
        neg_ok = True
    text = json.dumps(rep, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0 if (rep["all_ok"] and neg_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
