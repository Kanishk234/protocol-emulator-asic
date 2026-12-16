"""Current-checkout digital regression; not a replay of physical qualification."""
import argparse
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[2]
SEED = 4194304
LANE_TIMEOUT = 900
ELAB = ("current_digital_elaboration", ("effective_selectors",))
P2 = ("test_rx_extra_slot", ("test_uart_aligned_host_take_and_rx_offer",))
P6 = ("test_p6_event_fence", ("paired_late_stop",))


@dataclass(frozen=True)
class Lane:
    bench: str
    tests: tuple
    # None means use the real testbench default, not an override of -1.
    selectors: tuple | None = None
    make_args: tuple = ()


LANES = {
    "default-and-p1": Lane("chip", (
        ELAB,
        ("test_chip", (
            "test_identity_time_sram", "test_lane_forwards_host_in_to_host_out",
            "test_pin_units_uart_tx_lean_and_full", "test_routine_on_the_rotation",
            "test_uart_program_loopback",
        )),
        ("test_uart_rolling_capture", (
            "test_rolling_wrap_under_concurrent_reads",
            "test_full_never_overwrites_and_invalid_release",
            "test_cursor_exhaustion_no_wrap_preseeded",
            "test_quiet_reset_and_rearm_new_epoch",
        )),
    )),
    "p2-and-p6-off": Lane("chip", (ELAB, P2, P6), (-1, -1)),
    "p2-on": Lane("chip", (ELAB, P2), (1, -1)),
    "p3": Lane("chan", (("test_chan", (
        "test_subscriber_combinations", "test_release_is_registered",
        "test_tap_dropped_saturates_and_clears", "test_accept_filter",
        "test_repoint_never_sees_a_stale_token", "test_sel_beyond_the_list",
        "test_random_against_model",
        "test_debug_tap_does_not_stall_required_reader",
    )),)),
    "p6-on": Lane("chip", (ELAB, P6), (-1, 0)),
    "p6-lost-delimiter": Lane("pin", (
        ("test_p6_event_fence", ("lost_delimiter_stays_fenced_until_new_admitted_boundary",)),
    ), make_args=("FULL=1", "RX_EVENT_TX_FENCE=1")),
}


def expected_cases(lane):
    return {f"{module}.{case}" for module, tests in lane.tests for case in tests}


def junit_cases(path, expected):
    root = ET.parse(path).getroot()
    if root.tag not in {"testsuites", "testsuite"}:
        raise ValueError(f"unexpected JUnit root: {root.tag}")
    cases = {}
    for case in root.iter("testcase"):
        ident = f"{case.get('classname')}.{case.get('name')}"
        if ident not in expected or ident in cases:
            raise ValueError(f"unexpected or duplicate case: {ident}")
        if case.find("skipped") is not None:
            status = "SKIPPED"
        elif case.find("failure") is not None or case.find("error") is not None:
            status = "FAIL"
        else:
            try:
                duration = float(case.get("sim_time_ns", "0"))
                status = "PASS" if math.isfinite(duration) and duration > 0 else "INVALID"
            except ValueError:
                status = "INVALID"
        cases[ident] = status
    return {ident: cases.get(ident, "NOT RUN") for ident in sorted(expected)}


def make_command(lane, simulator, output):
    cmd = [
        "timeout", "--kill-after=10s", f"{LANE_TIMEOUT}s",
        "make", "-C", str(ROOT / "test_internal" / lane.bench),
        f"SIM={simulator}", "GATES=no", "WAVES=0",
        f"SIM_BUILD={output / 'sim'}", f"COCOTB_RESULTS_FILE={output / 'results.xml'}",
        "COCOTB_TEST_MODULES=" + ",".join(module for module, _ in lane.tests),
        "COCOTB_TESTCASE=", "COCOTB_TEST_FILTER=", f"COCOTB_RANDOM_SEED={SEED}",
    ]
    if simulator == "verilator":
        cmd += ["BUILD_ARGS=-j2"]
    if lane.selectors is not None:
        slot, fence = lane.selectors
        cmd += [f"RX_EXTRA_SLOT_UNIT={slot}", f"RX_EVENT_FENCE_UNIT={fence}"]
    return cmd + list(lane.make_args)


def run_lane(lane, simulator, output, *, sealed=False):
    output.mkdir()
    cmd = make_command(lane, simulator, output)
    env = dict(os.environ)
    # Do not inherit mode or test selection from another local run.
    for key in (
        "MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "RX_EXTRA_SLOT_UNIT", "RX_EVENT_FENCE_UNIT",
        "RX_EVENT_TX_FENCE", "MODULE", "TESTCASE", "COCOTB_TESTCASE", "COCOTB_TEST_FILTER",
        "COCOTB_TEST_MODULES", "COCOTB_RESULTS_FILE", "VERILATOR_TRACE", "PYTHONOPTIMIZE",
        "SRC_DIR", "TB_DIR", "MACRO_DIR", "EXTRA_VERILOG_SOURCES", "VERILOG_SOURCES",
        "TOPLEVEL", "COCOTB_TOPLEVEL", "TOPLEVEL_LANG", "EXTRA_ARGS", "SIM_ARGS",
        "CUSTOM_COMPILE_DEPS", "CUSTOM_SIM_DEPS", "VERILOG_INCLUDE_DIRS",
        "COCOTB_PLUSARGS", "PLUSARGS", "SIM_CMD_PREFIX", "SIM_CMD_SUFFIX",
        "GATES", "NETLIST", "PDK_ROOT", "FULL", "FRAC", "EXTRA_SLOT", "PYTHONPATH",
    ):
        env.pop(key, None)
    if sealed:
        for key in ("COMPILE_ARGS", "ICARUS_BIN_DIR", "VERILATOR_BIN_DIR"):
            env.pop(key, None)
    slot, fence = lane.selectors or (-1, -1)
    env.update(TRW_CI_EXPECT_SLOT=str(slot), TRW_CI_EXPECT_FENCE=str(fence))
    start = time.monotonic()
    expected = expected_cases(lane)
    cases = dict.fromkeys(sorted(expected), "NOT RUN")
    code = None
    error = None
    try:
        with (output / "run.log").open("w", encoding="utf-8") as log:
            print(json.dumps(cmd), file=log, flush=True)
            code = subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
        results = output / "results.xml"
        if results.is_file():
            cases = junit_cases(results, expected)
        else:
            error = "missing terminal JUnit XML"
    except (OSError, ET.ParseError, ValueError) as e:
        error = str(e)
    finally:
        shutil.rmtree(output / "sim", ignore_errors=True)
    if code in (124, 137):
        status = "TIMEOUT/TERMINATED"
    elif error or (code != 0 and "FAIL" not in cases.values()):
        status = "ERROR"
    elif code != 0 or any(s != "PASS" for s in cases.values()):
        status = "FAIL"
    else:
        status = "PASS"

    return dict(status=status, cases=cases, returncode=code, error=error,
                elapsed_seconds=round(time.monotonic()-start, 2), command=cmd)


def check_checkout(expected_commit):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    if not re.fullmatch(r"[0-9a-f]{40}", expected_commit) or git("rev-parse", "HEAD") != expected_commit:
        raise ValueError("checkout does not match the requested GitHub commit")
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("GitHub checkout is not clean")


def summary(simulator, commit, rows):
    lines = [
        f"### Current digital regression: {simulator}",
        "",
        f"Commit: {commit or 'local working copy (not a CI commit receipt)'}",
        "",
        "Coverage: directed RTL simulation only. Frozen replay, formal proofs, "
        "physical qualification and gate-level checks are separate and not run by this job.",
        "",
        "| Lane | Status | Passed / expected |",
        "|---|---|---:|",
    ]
    for name, row in rows.items():
        cases = row["cases"]
        lines.append(f"| {name} | {row['status']} | {sum(s == 'PASS' for s in cases.values())}/{len(cases)} |")
    for name, row in rows.items():
        for ident, status in row["cases"].items():
            if status != "PASS":
                lines.append(f"- {name}: `{ident}` **{status}**")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--simulator", required=True, choices=["icarus", "verilator"])
    parser.add_argument("--output", required=True, type=Path, help="New directory for logs/results")
    parser.add_argument("--expected-commit", help="Require a clean checkout of this exact SHA")
    parser.add_argument("--lane", choices=LANES, action="append", help="Run only selected lanes locally")
    args = parser.parse_args(argv)
    if args.lane and args.expected_commit:
        parser.error("commit receipts require all lanes")
    if args.expected_commit:
        check_checkout(args.expected_commit)
    output = args.output.resolve()
    output.mkdir(parents=True)
    rows = {}
    for name, lane in LANES.items():
        if args.lane and name not in args.lane:
            rows[name] = dict(status="NOT RUN", cases=dict.fromkeys(sorted(expected_cases(lane)), "NOT RUN"))
            continue
        row = rows[name] = run_lane(lane, args.simulator, output / name, sealed=bool(args.expected_commit))
        print(f"{name}: {row['status']} ({row['elapsed_seconds']} s)", flush=True)
        if row["error"]:
            print(row["error"], flush=True)
    report = summary(args.simulator, args.expected_commit, rows)
    (output / "summary.md").write_text(report)
    (output / "receipt.json").write_text(json.dumps(dict(
        simulator=args.simulator, commit=args.expected_commit, seed=SEED, lanes=rows,
    ), indent=2) + "\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report)
    print(report)
    return int(any(r["status"] != "PASS" for name, r in rows.items() if not args.lane or name in args.lane))


if __name__ == "__main__":
    raise SystemExit(main())
