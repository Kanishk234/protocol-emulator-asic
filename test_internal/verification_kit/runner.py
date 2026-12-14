"""Pinned local TRIPWIRE baseline runner (stdlib, Linux/POSIX)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess as sp
import sys
import time
import xml.etree.ElementTree as ET

def git(repo, *args):
    return sp.check_output(["git", "-C", str(repo), *args], text=True,
                           stderr=sp.DEVNULL, timeout=20).strip()

def identify(repo, commit):
    if git(repo, "rev-parse", "--show-toplevel") != str(repo):
        raise ValueError("checkout must be the repository root")
    if git(repo, "rev-parse", "HEAD") != commit:
        raise ValueError("checkout does not match requested commit")
    if git(repo, "status", "--porcelain=v1", "--untracked-files=no", "--ignore-submodules=none"):
        raise ValueError("tracked worktree or index drift")
    return git(repo, "rev-parse", "HEAD^{tree}")

# Narrow dialects used by the baseline lanes (pytest and cocotb). Do not
# flatten arbitrary XML or silently accept new result markers as passes.
_COUNTERS = ("tests", "failures", "errors", "skipped")
_SUITE_ATTRS = {*_COUNTERS, "name", "package", "time", "timestamp", "hostname", "id"}
_CASE_ATTRS = {"name", "classname", "time", "file", "line", "lineno",
               "sim_time_ns", "ratio_time", "status"}
_STATUS = {"passed": "passed", "pass": "passed", "skipped": "skipped",
           "failed": "failures", "failure": "failures", "error": "errors"}
_OUTCOMES = {"skipped": "skipped", "failure": "failures", "error": "errors"}


def _container(node, attrs):
    if (node.attrib.keys() - attrs or (node.text or "").strip()
            or any((child.tail or "").strip() for child in node)):
        raise ValueError(f"unsupported {node.tag} attributes or payload")


def _leaf(node, attrs):
    if len(node) or node.attrib.keys() - attrs:
        raise ValueError(f"unsupported {node.tag} detail")


def _metadata(node):
    if node.tag in {"system-out", "system-err"}:
        _leaf(node, set())
    elif node.tag == "property":  # cocotb places random_seed directly in the suite
        _leaf(node, {"name", "value"})
    elif node.tag == "properties":
        _container(node, set())
        for prop in node:
            if prop.tag != "property":
                raise ValueError("unexpected properties child")
            _leaf(prop, {"name", "value"})
    else:
        raise ValueError("unexpected JUnit child")


def _case_outcome(case):
    _container(case, _CASE_ATTRS)
    status = case.get("status")
    if status is not None:
        status = _STATUS.get(status.lower())
        if status is None:
            raise ValueError("unknown testcase status")
    outcome = None
    for child in case:
        if child.tag in _OUTCOMES:
            _leaf(child, {"message", "type"})
            if outcome is not None:
                raise ValueError("multiple testcase outcomes")
            outcome = _OUTCOMES[child.tag]
        else:
            _metadata(child)
    if status and outcome and status != outcome:
        raise ValueError("contradictory testcase status")
    result = outcome or status or "passed"
    if result == "passed" and not case.get("name", "").strip():
        raise ValueError("anonymous testcase cannot establish a pass")
    return result


def _suite_counts(node):
    _container(node, _SUITE_ATTRS)
    counts = dict.fromkeys(_COUNTERS, 0)
    for child in node:
        if node.tag == "testsuites":
            if child.tag != "testsuite":
                raise ValueError("expected a direct testsuite")
            for key, value in _suite_counts(child).items():
                counts[key] += value
        elif child.tag == "testcase":
            counts["tests"] += 1
            outcome = _case_outcome(child)
            if outcome != "passed":
                counts[outcome] += 1
        else:
            _metadata(child)
    for key, value in counts.items():
        raw = node.get(key)
        if raw is not None and (not re.fullmatch("[0-9]+", raw) or int(raw) != value):
            raise ValueError(f"inconsistent JUnit {key}")
    return counts


def junit(path):
    """Count listed cases (including skips); require execution in the document."""
    root = ET.parse(path).getroot()
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("not a JUnit results document")
    counts = _suite_counts(root)
    if counts["tests"] == counts["skipped"]:
        raise ValueError("JUnit contains no executed cases")
    return counts


def run_lane(repo, argv, tools, limit, log, xml=None):
    out = {"argv": argv, "timeout_seconds": limit, "log": log.name, "exit_code": None}
    start = time.monotonic()
    missing = [x for x in tools if not shutil.which(x)]
    if missing:
        log.write_text("Required tools absent. No command started.\n")
        return out | {"status": "blocked", "missing_tools": missing, "duration_seconds": 0}
    try:
        with log.open("xb") as f:
            p = sp.Popen(argv, cwd=repo, stdin=sp.DEVNULL, stdout=f, stderr=sp.STDOUT,
                         start_new_session=True)
            try:
                ret = p.wait(timeout=limit)
            except sp.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                out.update(exit_code=p.wait(), status="timeout")
            else:
                out.update(exit_code=ret, status="pass" if ret == 0 else "fail")
    except OSError:
        out.update(status="blocked", reason="command could not start or log was not writable")
    if xml and out["status"] == "pass":
        try:
            if xml.is_symlink():
                raise ValueError("JUnit must not be a symlink")
            counts = junit(xml)
            with xml.open("rb") as f:
                out.update(junit=xml.name, junit_sha256=hashlib.file_digest(f, "sha256").hexdigest(),
                           junit_counts=counts)
            if counts["failures"] or counts["errors"]:
                out.update(status="fail", reason="JUnit records failures or errors")
        except (OSError, ValueError, ET.ParseError):
            out.update(status="fail", reason="missing, invalid, or empty JUnit")
    out["duration_seconds"] = round(time.monotonic() - start, 3)
    return out

def lanes(output):
    py = sys.executable
    def make(path, label):
        xml = output / f"{label}.xml"
        return (["make", "-C", path, "SIM=icarus", f"SIM_BUILD={output / ('build-' + label)}",
                 f"COCOTB_RESULTS_FILE={xml}"], ["make","iverilog","vvp","cocotb-config","sigrok-cli"], 650, xml)
    xml = output / "unit.xml"
    return {
        "generator": ([py, "tools/gen/gen.py", "--check"], [], 60, None),
        "repo-audit": ([py, "scripts/ci/repo_audit.py"], [], 90, None),
        "capture-oracle": ([py,"-m","pytest","-q","tools/kernels/tests/test_capture_replay.py",
                            f"--junitxml={output / 'capture.xml'}"], ["sigrok-cli"], 120, output / "capture.xml"),
        "unit": ([py,"-m","pytest","-q","-n","6","-m","not slow",f"--junitxml={xml}"], ["sigrok-cli"], 1000, xml),
        "rtl-top": make("test", "rtl-top"),
        "rtl-i2c-peer": make("test_internal/i2c_peer", "rtl-i2c-peer")
    }

def versions():
    data = {"python": sys.version.split()[0]}
    for t, flag in [("git","--version"),("make","--version"),("iverilog","-V"),
                    ("vvp","-V"),("cocotb-config","--version"),("sigrok-cli","--version")]:
        if not shutil.which(t):
            data[t] = None
            continue
        try:
            line = sp.check_output([t,flag],stderr=sp.STDOUT,text=True,timeout=4).splitlines()[0]
            # Only bounded version-like data, not raw diagnostics or environment values.
            m = re.search(r"\b\d+\.\d+(?:\.\d+)?(?:[-+a-zA-Z0-9.]*)", line[:160])
            data[t] = m.group(0) if m else "unknown"
        except (sp.SubprocessError, OSError, IndexError):
            data[t] = "unknown"
    return data

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--commit", required=True)
    p.add_argument("--out", required=True, type=Path, help="new output directory outside checkout")
    p.add_argument("--lane", action="append", choices=tuple(lanes(Path("."))))
    args = p.parse_args()
    repo, output = args.repo.resolve(), args.out.resolve()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        p.error("--commit requires the exact 40-digit SHA")
    if repo == output or repo in output.parents:
        p.error("--out must be outside checkout")
    output.mkdir(parents=False, exist_ok=False)
    configs = lanes(output)
    selected = set(args.lane or ["generator", "repo-audit", "capture-oracle"])
    report = {"schema":1, "scope":"local TRIPWIRE baseline; not tapeout sign-off", "commit":args.commit,
              "tree":None, "tools":versions(), "lanes":{n:{"status":"not-run"} for n in configs}}
    def save():
        tmp = output / "receipt.tmp"
        tmp.write_text(json.dumps(report, indent=2) + "\n")
        tmp.replace(output / "receipt.json")
    try:
        report["tree"] = identify(repo, args.commit)
    except (ValueError, sp.SubprocessError, OSError):
        report["status"] = "blocked"
        report["reason"] = "cannot verify clean checkout at requested commit"
        save()
        return 2
    save()
    for n, (argv, required, timeout, xml) in configs.items():
        if n in selected:
            report["lanes"][n] = run_lane(repo, argv, required, timeout, output / (n + ".log"), xml)
            try:
                identify(repo, args.commit)
            except (ValueError, sp.SubprocessError, OSError):
                report.update(status="blocked", reason="checkout changed during run")
                save()
                return 2
            save()
    states = {report["lanes"][n]["status"] for n in selected}
    report["status"] = "pass" if states == {"pass"} else "blocked" if states == {"blocked"} else "incomplete"
    save()
    return 0 if states == {"pass"} else 2 if states == {"blocked"} else 1

if __name__ == "__main__":
    sys.exit(main())
