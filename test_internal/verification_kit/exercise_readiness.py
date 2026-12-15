"""Run offline readiness CLI controls against private reviewed inputs."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import readiness as r


def exercise(args, tmp):
    reg = ["--reg", args.reg, "--reg-sha256", r.REG]
    rtl = ["--rtl", args.rtl, "--rtl-sha256", r.RTL]
    formal = ["--formal", args.formal, "--formal-sha256", r.FORMAL]
    count = 0

    def check(states, *options, pin=r.proofs.PIN, full=False, no_site=False):
        nonlocal count
        cmd = [sys.executable, "-B", str(Path(r.__file__)), "--commit", pin, *options]
        if no_site:
            cmd.insert(1, "-S")
        if not full:
            cmd.append("--bounded")
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
        result = json.loads(proc.stdout)
        stages = result["stages"]
        labels = {"P": "PASS", "B": "BLOCKED", "F": "FAIL", "N": "NOT-RUN"}
        expected = [labels[s] for s in states]
        r.require([stages[k]["status"] for k in ("reg", "rtl", "formal")] == expected, "lane precedence")
        r.require(all(stages[k]["status"] == "UNSUPPORTED" for k in r.PHYSICAL), "physical scope")
        gate = "FAIL" if "F" in states else ("PASS" if states == "PPP" else "BLOCKED")
        logical = "FAIL" if "F" in states[:2] else ("PASS" if states[:2] == "PP" else "BLOCKED")
        r.require(stages["logical"]["status"] == logical and result["bounded_gate"] == gate
                  and result["suite_gate"] == ("FAIL" if gate == "FAIL" else "BLOCKED"), "gate result")
        r.require(result["signoff"] is False and result["jobs_started"] == 0, "invalid authority")
        r.require(proc.returncode == int(full or gate != "PASS"), "CLI exit")
        if no_site:
            r.require(stages["reg"].get("category") == "unit-environment", "missing prerequisite")
        count += 1

    for state in ("FAIL", "TIMEOUT", "BLOCKED", "UNSUPPORTED", "NOT-RUN"):
        r.require(r.gate(["PASS", state]) == (state if state in ("FAIL", "TIMEOUT") else "BLOCKED"),
                  "aggregation")
    r.require(r.gate([]) == "BLOCKED", "empty gate")
    check("PPP", *reg, *rtl, *formal, full=True)
    check("PPP", *reg, *rtl, *formal)
    check("BPP", *reg, *rtl, *formal, no_site=True)
    check("NNN")
    check("NPP", *rtl, *formal)
    check("PNP", *reg, *formal)
    check("PPN", *reg, *rtl)
    check("BBB", *reg, *rtl, *formal, pin="0"*40)
    check("BPP", *reg, *reg, *rtl, *formal)
    check("PBP", *reg, *rtl, "--rtl-sha256", r.DECODER, *formal)
    check("PPB", *reg, *rtl, *formal[:2])
    check("PBP", *reg, "--rtl", args.rtl, "--rtl-sha256", r.REG, *formal)
    check("PFP", *reg, "--rtl", args.decoder_control, "--rtl-sha256", r.DECODER, *formal)
    check("PBP", *reg, "--rtl", args.missing_control, "--rtl-sha256", r.NO_TOOLS, *formal)
    check("PPB", *reg, *rtl, *formal, *formal)

    # Copy only the tiny, fixed proof report and runner evidence. No checkout,
    # cache, generated executable or path supplied by the archived commands.
    report = tmp / "formal.json"
    report.write_bytes(r.bounded(args.formal))
    for role, src in (("reg", args.reg), ("rtl", args.rtl)):
        files = ["receipt.json", "summary.txt", "capture.xml", "capture-oracle.log",
                 "generator.log", "repo-audit.log"]
        if role == "reg":
            files += ["unit.log", "unit.xml", "fabric-v2.log", "fabric/receipt.json",
                      "fabric/replay/receipt.json"]
            for backend in ("tripsim", "icarus", "verilator"):
                parts = ["samples.json", "graded.json"]
                if backend != "tripsim":
                    parts += ["exit", "results.xml", "runtime.json", "run.log"]
                files.extend(f"fabric/replay/{backend}/{part}" for part in parts)
        else:
            for lane in ("rtl-top", "rtl-i2c-peer"):
                files.extend(f"{lane}/{part}" for part in ("run.log", "decoder.jsonl", "results.xml"))
                files.extend(p.relative_to(src) for p in (src / lane / "decoder-blobs").iterdir())
        for name in files:
            dest = tmp / role / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(r.bounded(src / name, 1024*1024))
    reg[1], rtl[1], formal[1] = tmp / "reg", tmp / "rtl", report
    check("PPP", *reg, *rtl, *formal)

    @contextmanager
    def change(file, data):
        original = file.read_bytes()
        if data is None:
            file.unlink()
        else:
            file.write_bytes(data)
        try:
            yield
        finally:
            file.write_bytes(original)

    for name in ("unit.xml", "generator.log", "summary.txt", "fabric/replay/icarus/results.xml",
                 "fabric/replay/verilator/exit", "fabric/replay/tripsim/graded.json"):
        with change(reg[1] / name, b"drift\n"):
            check("BPP", *reg, *rtl, *formal)
    for name in ("capture.xml", "rtl-top/decoder.jsonl", "rtl-i2c-peer/results.xml"):
        with change(rtl[1] / name, None):
            check("PBP", *reg, *rtl, *formal)
    blobs = rtl[1] / "rtl-top/decoder-blobs"
    with change(next(blobs.glob("*.vcd")), b"drift\n"):
        check("PBP", *reg, *rtl, *formal)
    (blobs / "extra.stdout").write_bytes(b"unexpected")
    check("PBP", *reg, *rtl, *formal)
    (blobs / "extra.stdout").unlink()
    for data in (b"{", b'{"status":"pass"}', b'{"status":"pass","status":"pass"}',
                 report.read_bytes().replace(b'"whole_chip": false', b'"whole_chip": true')):
        with change(report, data):
            check("PPB", *reg, *rtl, *formal)
            check("PPB", *reg, *rtl, *formal[:-1], r.sha(data))
    with change(reg[1] / "receipt.json", b'{"status":"pass"}'):
        check("BPP", *reg, *rtl, *formal)
    link = tmp / "link.json"
    link.symlink_to(report)
    check("PPB", *reg, "--formal", link, *formal[2:], *rtl)
    check("PPP", *reg, *rtl, *formal)
    print(f"{count} CLI and 6 reducer controls matched; full suite not qualified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reg", "rtl", "formal", "decoder-control", "missing-control"):
        parser.add_argument("--" + name, type=Path, required=True)
    with tempfile.TemporaryDirectory() as folder:
        exercise(parser.parse_args(), Path(folder))
