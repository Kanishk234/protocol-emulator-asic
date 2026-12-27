#!/usr/bin/env python3
"""Lane C predeclared 25-mutant targeted mutation campaign (Phase 1).

Injects 25 isolated single-fault mutations across control, handshake, reset, memory,
timing, and interface contracts into temporary copies of src/ (never modifying src/).

Runs the unmutated reference first; classifies every mutant as:
  killed | survived | equivalent_or_invalid | not_applied | timeout | tool_error
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shlex
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# 25 targeted mutations: (id, category, harness, module, filter, file, old, new, desc)
MUTANTS = [
    # --- Group 1: Chip rotation, host & reset (5) ---
    ("M01", "rotation", "chip", "test_rot", None, "trw_chip.v",
     ".host_slot (slot == 2'd3)", ".host_slot (1'b1)",
     "Host allowed SRAM access on every rotation slot"),
    ("M02", "rotation", "chip", "test_rot", None, "trw_chip.v",
     ".my_slot (slot == k)", ".my_slot (slot[0] == k[0])",
     "Lane granted another lane's SRAM slot"),
    ("M03", "reset", "chip", "test_rot", None, "trw_chip.v",
     "if (!rst_n) tnow <= 16'd0;", "if (!rst_n) tnow <= 16'd1;",
     "Global time resets to 1 instead of 0 (shifts rotation phase)"),
    ("M04", "interface", "chip", "test_l3", "^test_l3\\.test_l3_uart_tx$", "trw_chip.v",
     "assign uo_out  = {pad_out[7], irq, pad_out[5:4], miso, pad_out[2:0]};",
     "assign uo_out  = {pad_out[7], irq, pad_out[5:4], 1'b0, pad_out[2:0]};",
     "MISO stuck low on uo_out[3]"),
    ("M05", "interface", "chip", "test_l3", "^test_l3\\.test_l3_i2c_controller$", "trw_chip.v",
     "assign uio_oe  = pad_oe[15:8];", "assign uio_oe  = 8'h00;",
     "All uio_oe forced to input (breaks open-drain drive)"),

    # --- Group 2: SRAM wrapper contracts (5) ---
    ("M06", "sram", "chip", "test_rot", None, "trw_sram.v",
     "wire men = en && rst_n;", "wire men = en;",
     "A_MEN not gated by rst_n (allows access during reset; note test_rot starts after reset)"),
    ("M07", "sram", "chip", "test_rot", None, "trw_sram.v",
     ".A_REN       (!we),", ".A_REN       (1'b1),",
     "A_REN stuck high (read+write simultaneously high)"),
    ("M08", "sram", "chip", "test_rot", None, "trw_sram.v",
     ".A_WEN       (we),", ".A_WEN       (1'b0),",
     "A_WEN stuck low (drops all SRAM writes)"),
    ("M09", "sram", "chip", "test_rot", None, "trw_sram.v",
     ".A_BM        (16'hFFFF),", ".A_BM        (16'h00FF),",
     "SRAM byte mask drops upper 8 bits"),
    ("M10", "sram", "chip", "test_rot", None, "trw_sram.v",
     ".A_ADDR      (addr),", ".A_ADDR      ({1'b0, addr[7:0]}),",
     "SRAM address bit 8 aliased to 0 (halves memory)"),

    # --- Group 3: Channel producer & fabric handshakes (5) ---
    ("M11", "handshake", "chan", "test_chan", None, "trw_chan_prod.v",
     "assign free = !valid || all_taken;", "assign free = 1'b1;",
     "Producer ignores backpressure (always reports free)"),
    ("M12", "handshake", "chan", "test_chan", None, "trw_chan_prod.v",
     "valid <= 1'b1;\n                    seq   <= !seq;\n                    tok   <= tok_in;",
     "valid <= 1'b1;\n                    seq   <= seq;\n                    tok   <= tok_in;",
     "Producer depth-1 sequence bit fails to toggle on load"),
    ("M13", "handshake", "chan", "test_chan", None, "trw_chan_prod.v",
     "if (EXTRA_SLOT == 0) begin : g_depth1\n            assign free = !valid || all_taken;\n            assign load = load_req && free;\n\n            always @(posedge clk) begin\n                if (!rst_n) begin",
     "if (EXTRA_SLOT == 0) begin : g_depth1\n            assign free = !valid || all_taken;\n            assign load = load_req && free;\n\n            always @(posedge clk) begin\n                if (1'b0) begin",
     "Producer depth-1 skips synchronous reset"),
    ("M14", "handshake", "chan", "test_chan", None, "trw_chan_port.v",
     "wire drop     = tap && avail && !take && s_load;",
     "wire drop     = 1'b0;",
     "Consumer drop pulse suppressed on tap miss"),
    ("M15", "handshake", "chan", "test_chan", None, "trw_chan_port.v",
     "assign avail    = present && accepted;", "assign avail    = 1'b0;",
     "Consumer avail suppressed (never offers token)"),

    # --- Group 4: Lane & ALU control (5) ---
    ("M16", "control", "lane", "test_lane", None, "trw_lane.v",
     "wire [11:0] onehot = rt_ok ? first_urgent : first_ready;",
     "wire [11:0] onehot = first_ready;",
     "Urgent preemption disabled when routine waits"),
    ("M17", "control", "lane", "test_lane", None, "trw_lane.v",
     "wire fire = rt_ok ? (|urgent_ready) : (|ready);",
     "wire fire = 1'b0;",
     "Reflex slot firing suppressed"),
    ("M18", "alu", "alu", "test_alu", None, "trw_alu.v",
     "`TRW_OP_ADD:   d = a + b;", "`TRW_OP_ADD:   d = a - b;",
     "ALU ADD inverted to SUB"),
    ("M19", "alu", "alu", "test_alu", None, "trw_alu.v",
     "`TRW_OP_XOR:   d = a ^ b;", "`TRW_OP_XOR:   d = a | b;",
     "ALU XOR corrupted to OR"),
    ("M20", "alu", "alu", "test_alu", None, "trw_alu.v",
     "default:      r = (d == 16'h0000);", "default:      r = (d != 16'h0000);",
     "ALU zero flag polarity inverted"),

    # --- Group 5: Pin RX/TX/timing & synchronizer (5) ---
    ("M21", "sync", "chip", "test_l3", "^test_l3\\.test_l3_uart_tx$", "trw_sync.v",
     "q  <= s1;", "q  <= d;",
     "2-FF synchronizer collapsed (bypasses stage 1)"),
    ("M22", "timing", "pin", "test_pin_rx", None, "trw_pin_unit.v",
     "overrun <= ovr_set || (overrun && !clr_overrun);",
     "overrun <= ovr_set || overrun;",
     "Pin-unit overrun W1C clear ignored"),
    ("M23", "timing", "pin", "test_pin_tx", None, "trw_pin_unit.v",
     "late    <= late_set || (late && !clr_late);",
     "late    <= late_set || late;",
     "Pin-unit late flag W1C clear ignored"),
    ("M24", "host", "host", "test_host", None, "trw_host.v",
     "run    <= {NL{1'b0}};", "run    <= {NL{1'b1}};",
     "Host resets RUN bits high instead of halted"),
    ("M25", "interface", "pins", "test_pins", None, "trw_pins.v",
     "own <= {16{3'd7}};", "own <= 48'd0;",
     "Pad owner table resets all pads to unit 0 instead of none (7)"),
]


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


import os


def _run_cocotb(
    harness: str, module: str, flt: str | None, src_dir: Path, work_dir: Path, timeout: int
) -> tuple[str, list[str], list[str]]:
    xml = work_dir / "results.xml"
    log = work_dir / "run.log"
    cmd = [
        "make", "SIM=icarus",
        f"SRC_DIR={src_dir}",
        f"SIM_BUILD={work_dir / 'build'}",
        f"COCOTB_RESULTS_FILE={xml}",
        f"COCOTB_TEST_MODULES={module}",
    ]
    if harness == "pin":
        cmd.append("FULL=1")
    env = os.environ.copy()
    env.pop("TESTCASE", None)
    env.pop("COCOTB_TESTCASE", None)
    if flt:
        env["COCOTB_TEST_FILTER"] = shlex.quote(flt).replace("$", "$$")
    else:
        env.pop("COCOTB_TEST_FILTER", None)
    with log.open("w", encoding="utf-8") as fh:
        try:
            proc = subprocess.run(cmd, cwd=ROOT / "test_internal" / harness, env=env,
                                  stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "timeout", [], []
        except FileNotFoundError:
            return "tool_error", [], []
    if not xml.exists():
        return "build_or_tool_error", [], []
    root_el = ET.parse(xml).getroot()
    cases = [t for t in root_el.findall(".//testcase") if t.find("skipped") is None]
    names = [f"{t.get('classname')}.{t.get('name')}" for t in cases]
    fails = [f"{t.get('classname')}.{t.get('name')}" for t in cases if t.find("failure") is not None]
    errs = [f"{t.get('classname')}.{t.get('name')}" for t in cases if t.find("error") is not None]
    if errs:
        return "tool_error", names, errs
    if fails:
        return "killed", names, fails
    if not names or proc.returncode != 0:
        return "tool_error", names, []
    return "survived", names, []


def verify_anchors_only(src_dir: Path) -> dict:
    """Offline check confirming exact mutant anchors exist in src/ (zero simulator needed)."""
    rows = []
    for mid, cat, harness, mod, flt, fname, old, new, desc in MUTANTS:
        p = src_dir / fname
        present = p.exists() and (old in p.read_text(encoding="utf-8"))
        count = p.read_text(encoding="utf-8").count(old) if p.exists() else 0
        rows.append({
            "id": mid, "category": cat, "harness": harness, "module": mod, "filter": flt,
            "file": fname, "anchor_present": present, "anchor_occurrences": count,
            "desc": desc,
        })
    return {
        "schema": "tripwire.phase1.mutation_catalog.v1",
        "total": len(rows),
        "anchors_unique_ok": sum(1 for r in rows if r["anchor_occurrences"] == 1),
        "anchors_missing": [r["id"] for r in rows if not r["anchor_present"]],
        "anchors_ambiguous": [r["id"] for r in rows if r["anchor_occurrences"] > 1],
        "rows": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, default=ROOT / "src")
    ap.add_argument("--out", type=Path, default=Path("results/mutation_report.json"))
    ap.add_argument("--check-anchors-only", action="store_true")
    ap.add_argument("--timeout", type=int, default=180)
    args = ap.parse_args()

    if args.check_anchors_only:
        rep = verify_anchors_only(args.src)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(json.dumps({"total": rep["total"], "unique_ok": rep["anchors_unique_ok"],
                          "missing": rep["anchors_missing"], "ambiguous": rep["anchors_ambiguous"]}, indent=2))
        return 0 if not rep["anchors_missing"] and not rep["anchors_ambiguous"] else 1

    # Full CI execution: baseline check per (harness, module, filter) first!
    pairs = sorted({(h, m, flt or "") for _, _, h, m, flt, *_ in MUTANTS})
    baselines: dict[tuple[str, str, str], dict] = {}
    with tempfile.TemporaryDirectory(prefix="tw_mut_base_") as td:
        for h, m, flt in pairs:
            wd = Path(td) / f"{h}_{m}_{abs(hash(flt)) % 10000}"
            wd.mkdir(parents=True, exist_ok=True)
            st, names, fails = _run_cocotb(h, m, flt or None, args.src, wd, args.timeout)
            baselines[(h, m, flt)] = {"status": st, "tests": len(names), "fails": fails}
            print(f"BASELINE {h}/{m} [{flt or 'all'}]: {st} ({len(names)} tests)", flush=True)

    rows = []
    for mid, cat, h, m, flt, fname, old, new, desc in MUTANTS:
        b = baselines[(h, m, flt or "")]
        if b["status"] != "survived":
            rows.append({"id": mid, "category": cat, "harness": h, "module": m, "filter": flt,
                         "file": fname, "desc": desc, "status": "baseline_failed"})
            continue
        with tempfile.TemporaryDirectory(prefix=f"tw_{mid}_") as td:
            msrc = Path(td) / "src"
            shutil.copytree(args.src, msrc)
            tgt = msrc / fname
            txt = tgt.read_text(encoding="utf-8")
            occ = txt.count(old)
            if occ != 1:
                rows.append({"id": mid, "category": cat, "harness": h, "module": m, "filter": flt,
                             "file": fname, "desc": desc, "status": "not_applied",
                             "reason": f"anchor occurrences={occ}"})
                continue
            tgt.write_text(txt.replace(old, new, 1), encoding="utf-8")
            wd = Path(td) / "run"
            wd.mkdir(parents=True, exist_ok=True)
            st, names, fails = _run_cocotb(h, m, flt, msrc, wd, args.timeout)
            rows.append({
                "id": mid, "category": cat, "harness": h, "module": m, "filter": flt,
                "file": fname, "desc": desc, "status": st,
                "failing_tests": fails[:5], "tests_run": len(names),
                "mutant_sha256": _sha256(tgt)[:16],
            })
            print(f"{mid} [{cat}] {st}: {desc}", flush=True)

    counts: dict[str, int] = {}
    for r in rows:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    rep = {
        "schema": "tripwire.phase1.mutation_report.v2",
        "denominator": len(rows),
        "counts": counts,
        "baselines": {f"{h}/{m}[{flt}]": v for (h, m, flt), v in baselines.items()},
        "mutants": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("SUMMARY:", counts, flush=True)
    # Fail closed on baseline/infrastructure failures (honest survivors are recorded in JSON).
    bad = counts.get("baseline_failed", 0) + counts.get("tool_error", 0) + counts.get("build_or_tool_error", 0) + counts.get("not_applied", 0)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
