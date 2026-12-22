#!/usr/bin/env python3
"""Replay maintained mutation catalogs and count only behavioral detections."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_case(block, work, source, full, module, timeout):
    xml = work / "result.xml"
    with (work / "run.log").open("w") as log:
        command = ["make", "SIM=icarus", f"SRC_DIR={source}", f"SIM_BUILD={work / 'sim'}",
                   f"COCOTB_RESULTS_FILE={xml}"]
        if block == "pin":
            command.append(f"FULL={full}")
        if module:
            command.append(f"COCOTB_TEST_MODULES={module}")
        try:
            process = subprocess.run(command, cwd=ROOT / "test_internal" / block,
                                     stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "timeout", [], []
    if not xml.exists():
        return "build_or_infrastructure_error", [], []
    cases = ET.parse(xml).findall(".//testcase")
    names = [(test.get("classname"), test.get("name")) for test in cases]
    failures = [name for name, test in zip(names, cases) if test.find("failure") is not None]
    if not names or any(test.find("skipped") is not None or test.find("error") is not None for test in cases):
        return "incomplete", names, failures
    if failures:
        return "killed", names, failures
    return ("survived" if process.returncode == 0 else "build_or_infrastructure_error"), names, []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("block", choices=("lane", "chan", "pin"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--only", type=int, action="append")
    parser.add_argument("--full", type=int, choices=(0, 1), default=1)
    parser.add_argument("--module")
    parser.add_argument("--chip", action="store_true", help="Use the chip harness for a targeted retest")
    parser.add_argument("--timeout", type=int, default=120)
    args = parser.parse_args()
    harness = "chip" if args.chip else args.block
    catalog = ROOT / "test_internal" / args.block / "mutate.sh"
    body = catalog.read_text().split("MUTANTS=(\n", 1)[1].split("\n)\n", 1)[0]
    entries = subprocess.check_output(
        ["bash", "-c", 'MUTANTS=(\n' + body + '\n); printf "%s\\0" "${MUTANTS[@]}"']
    ).decode().rstrip("\0").split("\0")
    args.output.mkdir(parents=True, exist_ok=True)
    baseline = Path(tempfile.mkdtemp(prefix="baseline-", dir=args.output.resolve()))
    status, expected, _ = run_case(harness, baseline, ROOT / "src", args.full, args.module, args.timeout)
    if status != "survived":
        raise SystemExit(f"Baseline failed: {baseline}")
    rows = []
    for idx, entry in enumerate(entries, 1):
        if args.only is not None and idx not in args.only:
            continue
        filename, edit, label = entry.split("#", 2)
        with tempfile.TemporaryDirectory(prefix=f"mutant-{idx:02}-") as scratch:
            source = Path(scratch) / "src"
            shutil.copytree(ROOT / "src", source)
            changed = source / filename
            subprocess.run(["sed", "-i", edit, str(changed)], check=True)
            row = {"id": idx, "label": label, "file": filename, "status": "not_applied"}
            if sha(changed) != sha(ROOT / "src" / filename):
                work = Path(tempfile.mkdtemp(prefix=f"mutant-{idx:02}-", dir=args.output.resolve()))
                status, names, failures = run_case(harness, work, source, args.full, args.module, args.timeout)
                if names != expected and status in {"survived", "killed"}:
                    status = "incomplete"
                row.update(status=status, failures=failures, work=work.name, mutant_sha256=sha(changed))
            rows.append(row)
            print(idx, row["status"], label, flush=True)
    inputs = {Path(__file__), catalog, *sorted((ROOT / "src").glob("*.v")),
              *sorted((ROOT / "src").glob("*.vh"))}
    for directory in (ROOT / "test_internal" / harness, ROOT / "test"):
        for pattern in ("*.py", "tb_*.v", "Makefile"):
            inputs.update(directory.glob(pattern))
    receipt = {
        "block": args.block, "harness": harness, "full": args.full, "module": args.module,
        "timeout_seconds": args.timeout, "baseline_cases": expected, "mutants": rows,
        "python_version": sys.version.split()[0],
        "icarus_version": subprocess.check_output(["iverilog", "-V"], stderr=subprocess.DEVNULL)
        .decode().splitlines()[0],
        "source_sha256": {str(p.relative_to(ROOT)): sha(p) for p in sorted(inputs)},
    }
    (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    main()
