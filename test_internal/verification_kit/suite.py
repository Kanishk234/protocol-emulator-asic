"""TRIPWIRE suite front door. Planning is the only default action."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
KIT = "905508c293cb620b6443f462c261f157324c5432"
REV = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
VERSION = "1.0.0"
STOCK = {
    "runner.py": "bf941f3bc282b24fa1d613bca2ea075a9ac3d484f87d145406935065f1043177",
    "case_contract.py": "c60aa94366111b819ef159f84ed00f1cfda7b7746d8a8b519a5b50eac71fd656",
    "decoder_tee.py": "5ba36006cc713515b3fee27d4369692526b9e20c0a37a05c01412a2b4115cb69",
    "rtl_contract.py": "499b1da856898624b33607caa80919ad15b43926347c941acbf28409cbf422ca",
    "fabric_contract.py": "ceebe53a820f6fcca73bb1cbd2fe69cc9e541dd898db5c1a644063387e558567",
    "capture-exact.json": "cf1802fa676f7722fe4eb92ec1e5af420914d59688ed8166940dc016e5e8e0f3",
}
BASE = ["generator", "repo-audit"]
RTL = {"rtl": ("rtl-exact", ["rtl-top", "rtl-i2c-peer"]),
       "verilator-top": ("rtl-verilator-top", ["rtl-top"]),
       "verilator-peer": ("rtl-verilator-peer", ["rtl-i2c-peer"])}
PROFILES = ("smoke", "fast", "regression", "rtl", "verilator-top", "verilator-peer", "stress")
LANES = set(BASE + ["capture-oracle", "unit", "rtl-top", "rtl-i2c-peer"])
BUDGET = dict(zip(BASE + ["capture-oracle", "fabric-v2", "unit", "rtl-top", "rtl-i2c-peer"],
                  (60, 90, 120, 700, 1000, 650, 650), strict=True))
EXIT = {"pass": 0, "fail": 1, "timeout": 1, "blocked": 2, "unverified": 3}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def read(path, limit=32 << 20):
    require(path.resolve(strict=True) == path, "linked artifact")
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and 0 < st.st_size <= limit, "absent or oversized artifact")
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
        require(os.path.samestat(st, os.fstat(stream.fileno())) and len(raw) == st.st_size,
                "artifact changed while reading")
    return raw


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def stock_plan():
    for name, expected in STOCK.items():
        require(digest(read(HERE / name)) == expected, "stock input drift: " + name)
    return json.loads(read(HERE / "capture-exact.json"), object_pairs_hook=unique)


def plan(profile, stock):
    scope = dict(schema="tripwire.suite.plan.v1", suite_version=VERSION, kit_base=KIT, logical_revision=REV,
                 profile=profile, executes=False, no_signoff=True)
    if profile == "stress":
        prior = {2: 1000000, 3: 1000000, 4: 1000000, 6: 100000, 13: 100000}
        return scope | dict(capability="execution-gated", stock_profile=None, lanes=[],
                            reason="Requires separately reviewed native supervisor and sealed shard receipts.",
                            roster=[dict(shard=i, seed=0x400000+i, clocks=prior.get(i, 100000),
                                         evidence_family=("v4/v5r2 or separate native 100k" if i in prior else "native v6"))
                                    for i in range(20)],
                            official_campaign="20 × 5,000,000 distinct frozen shards; not run by this entry point")
    if profile == "smoke":
        names, stock_profile = BASE, None
        scope.update(capability="linux-command-smoke", prerequisites=["trusted project venv", "Git", "PyYAML"])
    else:
        stock_profile, extras = RTL.get(profile, ({"fast": "fast-exact", "regression": "reg-exact"}.get(profile), []))
        names = (stock["profiles"]["smoke-exact"] + extras if extras else stock["profiles"][stock_profile])
        scope.update(capability="linux-exact-stock", tool_profile=stock["tool_profile"], prerequisites=["trusted pinned checkout and project venv",
                     "stock exact tool and recording preflight; see README for selected profile"],
                     capture_cases=stock["required"], allowed_skips=stock["allowed_skips"])
        if "fabric-v2" in names:
            scope["fabric"] = {k: stock["fabric"][k] for k in ("cases", "checked", "seed", "sim_time_ns", "python", "cocotb", "tools")}
        if "unit" in names:
            scope["unit"] = {k: stock["unit"][k] for k in ("count", "roster_sha256", "allowed_skips", "excluded_slow", "python", "packages")}
        if extras:
            scope["rtl"] = {"backend": "verilator" if profile.startswith("verilator") else "icarus",
                            "seed": stock["rtl"]["seed"], "python": stock["rtl"]["python"], "cocotb": stock["rtl"]["cocotb"],
                            "lanes": {n: stock["rtl"]["lanes"][n] for n in extras}}
    return scope | dict(stock_profile=stock_profile, lanes=[dict(name=n, child_timeout_seconds=BUDGET[n])
                                                         for n in names])


def same_json(actual, expected):
    """Unlike Python equality, distinguish booleans, integers and floats."""
    return json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(expected, sort_keys=True, allow_nan=False)


def verify_decoder(lane_root, row, lane_name, cfg, launcher, start_ns):
    """Rebind stock decoder replay to unchanged bounded retained bytes; no decoder run."""
    import decoder_tee as tee
    import rtl_contract as rtl

    require(isinstance(launcher, str) and re.fullmatch(r"[0-9a-f]{64}", launcher), "missing decoder pin")
    require(digest(read(lane_root / "sigrok-cli")) == STOCK["decoder_tee.py"], "retained decoder observer drift")
    ledger = lane_root / "decoder.jsonl"
    raw = read(ledger, tee.MAX_CALLS * tee.MAX_RECORD_BYTES)
    require(ledger.stat().st_mtime_ns >= start_ns and row["decoder_sha256"] == digest(raw),
            "stale or changed decoder ledger")
    count = rtl._decodes(raw, lane_name, cfg, launcher)
    require(type(row["decoder_calls"]) is int and row["decoder_calls"] == count, "decoder count drift")
    sizes = {}
    for call in tee.records(raw):
        for role, suffix in (("input", ".vcd"), ("output", ".stdout")):
            name = call[role+"_sha256"] + suffix
            size = call[role+"_bytes"]
            require(0 < size <= tee.MAX_BYTES and (name not in sizes or sizes[name] == size),
                    "contradictory decoder blob size")
            sizes[name] = size
    folder = lane_root / "decoder-blobs"
    # Read at most MAX_CALLS * 2 distinct host files, once each.
    require(folder.resolve(strict=True) == folder and folder.is_dir(), "redirected decoder archive")
    names = set()
    for entry in folder.iterdir():
        require(entry.name in sizes and len(names) < tee.MAX_CALLS * 2, "unexpected decoder blob")
        names.add(entry.name)
    require(names == sizes.keys(), "incomplete decoder archive")
    for name, size in sizes.items():
        path = folder / name
        data = read(path, tee.MAX_BYTES)
        require(path.stat().st_mtime_ns >= start_ns and len(data) == size and digest(data) == name.split(".")[0],
                "stale or changed decoder blob")
    expected = {"schema": "tripwire.decoder-archive.v1", "replayed": count,
                "distinct_vcds": sum(n.endswith(".vcd") for n in sizes), "unique_bytes": sum(sizes.values()),
                "max_blob_bytes": tee.MAX_BYTES, "max_calls": tee.MAX_CALLS,
                "ledger_sha256": digest(raw), "inventory_sha256": digest(json.dumps(sizes, sort_keys=True).encode())}
    require(same_json(row["decoder_archive"], expected), "decoder replay rollup drift")


def verify(output, spec, stock, exit_code, start_ns, repo):
    """Verify a fresh local stock child. This is not an imported attestation."""
    path = output / "receipt.json"
    require(path.stat().st_mtime_ns >= start_ns, "stale stock receipt")
    raw = read(path)
    r = json.loads(raw, object_pairs_hook=unique)
    expected = [lane["name"] for lane in spec["lanes"]]
    require(type(r["schema"]) is int and r["schema"] == 1 and r["commit"] == REV and r["profile"] == spec["stock_profile"], "wrong stock binding")
    lanes = r["lanes"]
    require(set(lanes) == (LANES | ({"fabric-v2"} if "fabric-v2" in expected else set())) and
            all(lanes[n]["status"] == "not-run" for n in lanes.keys() - set(expected)), "wrong lane inventory")
    if spec["stock_profile"]:
        require(r["required_lanes"] == expected and r["required_cases"] == stock["required"] and
                r["allowed_skips"] == stock["allowed_skips"] and
                r["manifest_sha256"] == STOCK["capture-exact.json"] and r["runner_sha256"] == STOCK["runner.py"]
                and r["contract_sha256"] == STOCK["case_contract.py"], "stock case or provenance drift")
    if "rtl" in spec and r.get("status") != "blocked":
        expected_rtl = dict(stock["rtl"], backend=spec["rtl"]["backend"], lanes=spec["rtl"]["lanes"])
        require(same_json(r["rtl_expected"], expected_rtl) and
                r["rtl_contract_sha256"] == STOCK["rtl_contract.py"] and
                digest(read(HERE / "decoder_tee.py")) == expected_rtl["decoder_tee_sha256"], "RTL contract binding drift")
    states = [lanes[n]["status"] for n in expected]
    require(set(states) <= {"pass", "fail", "timeout", "blocked", "not-run", "running"}, "unknown lane status")
    import case_contract
    import fabric_contract
    import rtl_contract
    import runner

    for n in expected:
        lane = lanes[n]
        if lane["status"] != "pass":
            continue
        require(type(lane["exit_code"]) is int and lane["exit_code"] == 0, "nonzero passing lane")
        rtl_lane = n in {"rtl-top", "rtl-i2c-peer"}
        log_name = n + "/run.log" if rtl_lane else n + ".log"
        logfile = output / log_name
        require(lane["log"] == log_name and logfile.is_file() and not logfile.is_symlink() and
                logfile.stat().st_mtime_ns >= start_ns, "missing/stale/cross-lane log")
        if n in BASE:
            require(lane["argv"] == runner.lanes(output)[n][0], "wrong command-only lane")
        if n == "fabric-v2":
            require(lane["replay"] == fabric_contract.verify(output / "fabric", repo, stock, runner._counts),
                    "strict fabric evidence drift")
        if n in {"unit", "capture-oracle", "rtl-top", "rtl-i2c-peer"}:
            xml_name = n + "/results.xml" if rtl_lane else ("capture" if n == "capture-oracle" else n) + ".xml"
            xml = output / xml_name
            xml_bytes = read(xml)
            require(lane["junit"] == xml_name and xml.stat().st_mtime_ns >= start_ns and
                    digest(xml_bytes) == lane["junit_sha256"], "missing/stale/cross-lane JUnit")
            tree = ET.fromstring(xml_bytes)
            counts = runner._counts(tree)
            require(counts == lane["junit_counts"] and
                    not any(counts[x] for x in ("failures", "errors", "skipped")), "nonpassing JUnit")
            if rtl_lane:
                cfg = stock["rtl"]["lanes"][n]
                module = output / n / "source" / cfg["directory"] / (cfg["module"] + ".py")
                require(lane["seed"] == stock["rtl"]["seed"] and
                        same_json(lane["source"], rtl_contract._sources(repo, REV, output / n / "source", False)),
                        "RTL tracked source or seed drift")
                verify_decoder(output / n, lane, n, cfg, r["tools"]["sigrok_launcher_sha256"], start_ns)
                observed = rtl_contract._cases(xml_bytes, stock["rtl"]["seed"], cfg, module, runner._counts)
                require(observed == lane["observed"] and digest(read(logfile)) == lane["log_sha256"],
                        "exact RTL evidence drift")
            else:
                contract = stock if n == "capture-oracle" else case_contract.unit_plan(stock["unit"])
                tag = r["suite"] if n == "capture-oracle" else r["unit_suite"]
                prefix = "capture" if n == "capture-oracle" else "unit"
                require(re.fullmatch(prefix + r"-[0-9a-f]{32}", tag), "bad per-run suite tag")
                check = case_contract.grade(tree, tag, contract, runner._case_outcome)
                require(not check["issues"] and check == lane["case_check"], "exact JUnit case mismatch")
    if exit_code == 0:
        require(r["status"] == "pass" and set(states) == {"pass"} and r["tree"] == stock["tree"]
                and r["exact_cases_qualified"] is bool(spec["stock_profile"]), "incomplete successful child")
        status = "pass"
    elif r.get("status") == "blocked":
        status = "blocked"
    elif "timeout" in states:
        status = "timeout"
    elif "fail" in states:
        status = "fail"
    elif "blocked" in states:
        status = "blocked"
    else:
        status = "unverified"
    by_lane = {n: {k: lanes[n][k] for k in ("status", "reason", "missing_tools", "exit_code", "junit_counts")
                  if k in lanes[n]} for n in expected}
    return dict(status=status, stock_receipt_sha256=digest(raw), lane_results=by_lane,
                stock_exact_cases=(status == "pass" and bool(spec["stock_profile"])),
                reason=r.get("reason"), child_exit=exit_code)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=("plan", "run"), default="plan")
    parser.add_argument("--profile", choices=PROFILES, default="fast")
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    try:
        stock = stock_plan()
        spec = plan(args.profile, stock)
        if args.action == "plan":
            require(args.repo is None and args.out is None, "plan does not consume or write paths")
            print(json.dumps(spec, indent=2))
            return 0
        require(args.repo is not None and args.out is not None, "run requires --repo and --out")
        repo = args.repo.resolve(strict=True)
        output = args.out.absolute()
        require(output.parent.resolve(strict=True) == output.parent and not output.is_symlink()
                and not output.exists() and not output.is_relative_to(repo)
                and not output.is_relative_to(HERE.parents[1]) and repo != HERE.parents[1],
                "run requires a fresh output outside both separate checkouts")
        mode = output.parent.stat()
        require(sys.platform != "linux" or (mode.st_uid == os.getuid() and not mode.st_mode & 0o077), "use a private owned output parent")
        output.mkdir(mode=0o700)
    except (ValueError, OSError, KeyError, TypeError) as e:
        parser.error(str(e))
    child = output / "stock"
    cmd = [sys.executable, "-B", str(HERE / "runner.py"), "--repo", str(repo), "--commit", REV, "--out", str(child)]
    if spec["stock_profile"]:
        cmd.extend(["--profile", spec["stock_profile"]])
    else:
        for lane in spec["lanes"]:
            cmd.extend(["--lane", lane["name"]])
    report = dict(schema="tripwire.suite.result.v1", invocation=os.urandom(16).hex(), plan=spec,
                  status="unverified", reason="No verified terminal receipt yet.")
    def save():
        tmp = output / "suite.tmp"
        tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        tmp.replace(output / "suite.json")
    save()
    if sys.platform != "linux" or sys.prefix == sys.base_prefix or args.profile == "stress":
        report.update(status="blocked", reason=(spec.get("reason") or "Execution requires a Linux project venv."))
    else:
        try:
            # The stock runner owns the per-lane timeouts and subprocess groups.
            start = time.time_ns()
            with (output / "stock.log").open("xb") as log:
                result = subprocess.run(cmd, cwd=HERE, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
            report.update(verify(child, spec, stock, result.returncode, start, repo))
        except (ValueError, KeyError, TypeError, OSError, ET.ParseError, subprocess.SubprocessError):
            report.update(status="unverified", reason="Stock terminal receipt or artifacts are missing or inconsistent.")
    save()
    print(f"{args.profile}: {report['status']} ({output / 'suite.json'})")
    return EXIT[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
