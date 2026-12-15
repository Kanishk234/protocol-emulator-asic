"""Pinned local TRIPWIRE baseline runner (stdlib, Linux/POSIX)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import secrets
import signal
import subprocess as sp
import sys
import time
import xml.etree.ElementTree as ET

import case_contract as contract
import fabric_contract as fabric
import rtl_contract as rtl


def git(repo, *args):
    return sp.check_output(["git", "--no-replace-objects", "-C", str(repo), *args], text=True,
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
    return _counts(ET.parse(path).getroot())


def _counts(root, *, allow_empty=False):
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("not a JUnit results document")
    counts = _suite_counts(root)
    if not allow_empty and counts["tests"] == counts["skipped"]:
        raise ValueError("JUnit contains no executed cases")
    return counts


def run_lane(repo, argv, tools, limit, log, xml=None, *, env=None, exact=None):
    out = {"argv": argv, "timeout_seconds": limit, "log": log.name, "exit_code": None}
    start = time.monotonic()
    missing = [x for x in tools if not shutil.which(x)]
    if missing:
        log.write_text("Required tools absent. No command started.\n")
        return out | {"status": "blocked", "missing_tools": missing, "duration_seconds": 0}
    try:
        with log.open("xb") as f:
            p = sp.Popen(argv, cwd=repo, stdin=sp.DEVNULL, stdout=f, stderr=sp.STDOUT,
                         start_new_session=True, env=env)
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
    if xml and (out["status"] == "pass" or (exact and out["status"] == "fail")):
        try:
            if xml.is_symlink() or not xml.is_file():
                raise ValueError("JUnit must be a regular file")
            data = xml.read_bytes()
            root = ET.fromstring(data)
            # Keep evidence from nonzero exits too. Never upgrade a failed command.
            counts = _counts(root, allow_empty=bool(exact))
            out.update(junit=xml.name, junit_sha256=hashlib.sha256(data).hexdigest(),
                       junit_counts=counts)
            if exact:
                plan, suite_name = exact
                out["case_check"] = contract.grade(root, suite_name, plan, _case_outcome)
                if out["case_check"]["issues"]:
                    out.update(status="fail", reason="case contract mismatch")
            if counts["failures"] or counts["errors"]:
                out.update(status="fail", reason="JUnit records failures or errors")
        except (OSError, ValueError, ET.ParseError, LookupError):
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

def run_fabric(repo, output, env, plan):
    destination = output / "fabric"
    argv = [sys.executable, "-B", str(fabric.WRAPPER), "--repo", str(repo),
            "--out", str(destination)]
    try:
        child = fabric.environment(env, repo, output, plan["fabric"])
    except (ValueError, OSError, ImportError) as e:
        return {"status": "blocked", "reason": str(e), "exit_code": None}
    lane = run_lane(repo, argv, [], 700, output / "fabric-v2.log", env=child)
    if lane["status"] == "pass":
        try:
            lane["replay"] = fabric.verify(destination, repo, plan, _counts)
        except (KeyError, TypeError, AttributeError, OSError, ValueError, ET.ParseError, LookupError):
            lane.update(status="fail", reason="missing or inconsistent strict fabric evidence")
    elif lane["status"] == "fail":
        # GNU timeout in the upstream wrapper has its own per-simulator budget.
        for simulator in ("icarus", "verilator"):
            record = destination / "replay" / simulator / "exit"
            if record.is_file() and record.read_bytes() == b"124\n":
                lane.update(status="timeout", reason=simulator + " deadline expired")
                break
    return lane


def summary(report):
    lines = [f"{report['profile'] or 'legacy'}: {report.get('status', 'incomplete')}",
             "Scope: " + report["case_scope"], "Reference: " + report["commit"]]
    if "reason" in report:
        lines.append("Reason: " + report["reason"])
    for name, lane in report["lanes"].items():
        lines.append(f"{name}: {lane['status']}")
        if "reason" in lane:
            lines.append("  " + lane["reason"])
        if "case_check" in lane:
            rows = lane["case_check"]["observed"]
            if name == "unit":
                passed = sum(row["outcome"] == "passed" for row in rows)
                lines.append(f"  {passed} passed / {len(rows)} listed; "
                             f"{report['unit_expected']['count']} required, 5 slow excluded")
                rows = [row for row in rows if row["outcome"] != "passed"]
            for row in rows:
                lines.append("  " + "::".join(row["id"]) + ": " + row["outcome"])
            lines.extend("  " + issue for issue in lane["case_check"]["issues"])
        for row in lane.get("observed", []):
            lines.append("  " + ".".join(row["id"]) + ": " + row["sim_time_ns"] + " ns")
        if "decoder_calls" in lane:
            lines.append("  verified decoder calls: " + str(lane["decoder_calls"]))
        if "decoder_archive" in lane:
            archive = lane["decoder_archive"]
            lines.append(f"  replayed {archive['replayed']} calls from {archive['distinct_vcds']} private VCDs")
        if "replay" in lane:
            for backend, result in lane["replay"]["checked"].items():
                lines.append("  " + backend + ": " + ", ".join(result["cases"]))
    lines.extend(("Exact profile qualified: " + str(report["exact_cases_qualified"]),
                  "Not full-chip, full-suite or physical sign-off."))
    return "\n".join(lines) + "\n"


VERILATOR_PROFILES = {"rtl-verilator-peer": "rtl-i2c-peer", "rtl-verilator-top": "rtl-top"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--commit", required=True)
    p.add_argument("--out", required=True, type=Path, help="new output directory outside checkout")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--lane", action="append", choices=tuple(lanes(Path("."))))
    group.add_argument("--profile", choices=("capture-exact", "smoke-exact", "fast-exact", "reg-exact", "rtl-exact",
                                           *VERILATOR_PROFILES))
    args = p.parse_args()
    repo, output = args.repo.resolve(), args.out.resolve()
    if not re.fullmatch(r"[0-9a-f]{40}", args.commit):
        p.error("--commit requires the exact 40-digit SHA")
    if repo == output or repo in output.parents:
        p.error("--out must be outside checkout")
    if args.profile and Path(__file__).resolve().parent in output.parents:
        p.error("--out must be outside the kit")
    is_rtl = args.profile == "rtl-exact" or args.profile in VERILATOR_PROFILES
    if is_rtl and Path(__file__).resolve().parents[2] in output.parents:
        p.error("--out must be outside the kit checkout")
    if args.out.is_symlink() or output.exists():
        p.error("--out must be new")
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    configs = lanes(output)
    selected = set(args.lane or ["generator", "repo-audit", "capture-oracle"])
    report = {"schema":1, "scope":"local TRIPWIRE baseline; not tapeout sign-off", "commit":args.commit,
              "tree":None, "tools":{}, "lanes":{n:{"status":"not-run"} for n in configs}}
    report.update(profile=args.profile, exact_cases_qualified=False,
                  case_scope="capture-oracle only" if args.profile else "legacy; counts only")
    if args.profile in ("fast-exact", "reg-exact"):
        report["lanes"]["fabric-v2"] = {"status": "not-run"}
        report["case_scope"] = "capture-oracle + isolated HOST_IN fabric only"
    if args.profile == "reg-exact":
        report["case_scope"] = "non-slow software + capture preflight + isolated HOST_IN fabric"
    if args.profile == "rtl-exact":
        report["case_scope"] = "capture preflight + Icarus RTL top and independent I2C peer only"
    if args.profile in VERILATOR_PROFILES:
        report["case_scope"] = "capture preflight + Verilator " + VERILATOR_PROFILES[args.profile] + " only"
    env = exact = None
    def save():
        tmp = output / "receipt.tmp"
        tmp.write_text(json.dumps(report, indent=2) + "\n")
        tmp.replace(output / "receipt.json")
        text = output / "summary.tmp"
        text.write_text(summary(report))
        text.replace(output / "summary.txt")
    try:
        if args.profile:
            plan = contract.manifest()
            if args.profile in VERILATOR_PROFILES:
                target = VERILATOR_PROFILES[args.profile]
                selected = [*plan["profiles"]["smoke-exact"], target]
                spec = dict(plan["rtl"], backend="verilator", lanes={target: plan["rtl"]["lanes"][target]})
                rtl_plan = dict(plan, rtl=spec)
            else:
                selected = plan["profiles"][args.profile]
                rtl_plan = plan
            report.update(manifest_sha256=contract.MANIFEST_SHA256, required_lanes=selected,
                          runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          contract_sha256=hashlib.sha256(Path(contract.__file__).read_bytes()).hexdigest(),
                          required_cases=plan["required"], allowed_skips=plan["allowed_skips"])
            if is_rtl:
                report["rtl_expected"] = rtl_plan["rtl"]
                report["rtl_contract_sha256"] = hashlib.sha256(Path(rtl.__file__).read_bytes()).hexdigest()
            if "fabric-v2" in selected:
                report["fabric_expected"] = plan["fabric"]
                report["fabric_contract_sha256"] = hashlib.sha256(Path(fabric.__file__).read_bytes()).hexdigest()
            if "unit" in selected:
                report["unit_expected"] = plan["unit"]
                unit = contract.unit_plan(plan["unit"])
            if args.commit != plan["commit"]:
                raise ValueError("profile commit mismatch")
            if contract.selection_override() or not __debug__:
                raise ValueError("selection overrides or optimized Python not allowed")
            env = contract.environment(output)
        report["tree"] = identify(repo, args.commit)
        if args.profile:
            contract.preflight(repo, plan, report["tree"], git)
            report["tools"] = contract.tools(env, plan["tool_profile"])
            tag = "capture-" + secrets.token_hex(16)
            report["suite"] = tag
            exact = {plan["lane"]: (plan, tag)}
            argv = configs[plan["lane"]][0]
            argv[1:1] = ["-B", "-I", "-X", f"pycache_prefix={output / 'cache'}"]
            argv.extend(["-c", "pyproject.toml", "--confcutdir=.", "-p", "no:cacheprovider",
                         "-o", "junit_suite_name=" + tag])
            if "unit" in selected:
                label = "unit-" + secrets.token_hex(16)
                exact["unit"] = unit, label
                report["unit_suite"] = label
                env["HYPOTHESIS_STORAGE_DIRECTORY"] = str(output / "hypothesis")
                env["PYTHONPYCACHEPREFIX"] = str(output / "cache")
                spec = plan["unit"]
                configs["unit"] = (
                    [sys.executable, "-B", "-I", "-X", f"pycache_prefix={output / 'cache'}",
                     "-m", "pytest", "-q", "-c", "pyproject.toml", "--confcutdir=.",
                     "-p", "no:cacheprovider", "-p", "xdist", "-p", "xdist.looponfail",
                     "-p", "hypothesispytest", "-n", str(spec["workers"]), "-m", spec["selection"],
                     f"--junitxml={output / 'unit.xml'}", "-o", "junit_suite_name=" + label, "tools"],
                    ["sigrok-cli"], 1000, output / "unit.xml")
        else:
            report["tools"] = versions()
    except (ValueError, sp.SubprocessError, OSError, ImportError) as e:
        report["status"] = "blocked"
        report["reason"] = str(e) if isinstance(e, ValueError) else "source or tool preflight blocked"
        save()
        print("blocked:", report["reason"], file=sys.stderr)
        return 2
    save()
    order = selected if args.profile else [n for n in configs if n in selected]
    for n in order:
        if args.profile and n == "unit" and any(
                report["lanes"][k]["status"] != "pass" for k in selected if k != "unit"):
            report["lanes"][n]["reason"] = "requires successful fast profile including working decoder"
            continue
        if is_rtl and n in rtl_plan["rtl"]["lanes"] and any(
                report["lanes"][k]["status"] != "pass" for k in plan["profiles"]["smoke-exact"]):
            report["lanes"][n]["reason"] = "requires successful decoder smoke"
            continue
        report["lanes"][n] = {"status": "running"}
        save()
        if is_rtl and n in rtl_plan["rtl"]["lanes"]:
            report["lanes"][n] = rtl.run(n, repo, output, env, rtl_plan, report["tools"]["sigrok_launcher_sha256"],
                                          run_lane, _counts)
        elif n == "fabric-v2":
            report["lanes"][n] = run_fabric(repo, output, env, plan)
        else:
            argv, required, timeout, xml = configs[n]
            report["lanes"][n] = run_lane(repo, argv, required, timeout, output / (n + ".log"),
                                           xml, env=env, exact=exact.get(n) if exact else None)
        try:
            tree = identify(repo, args.commit)
            if args.profile:
                contract.preflight(repo, plan, tree, git)
                if "unit" in selected and unit != contract.unit_plan(plan["unit"]):
                    raise ValueError("unit roster or tool drift")
                if (contract.manifest() != plan or
                        report["tools"] != contract.tools(env, plan["tool_profile"])):
                    raise ValueError("tool drift")
        except (ValueError, sp.SubprocessError, OSError, ImportError):
            report.update(status="blocked", reason="checkout, input or tool verification changed during run")
            save()
            return 2
        save()
    states = {report["lanes"][n]["status"] for n in selected}
    report["status"] = "pass" if states == {"pass"} else "blocked" if states == {"blocked"} else "incomplete"
    if args.profile and report["status"] == "pass":
        report["exact_cases_qualified"] = True
    save()
    if args.profile:
        print(args.profile, report["status"], "exact_cases_qualified:", report["exact_cases_qualified"])
    return 0 if states == {"pass"} else 2 if states == {"blocked"} else 1

if __name__ == "__main__":
    sys.exit(main())
