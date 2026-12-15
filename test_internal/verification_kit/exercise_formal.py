"""Opt-in CLI controls. Requires real externally sealed bundles, never edits them."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from formal_evidence import INPUTS, PIN, PLAN, check, index, tx


def cli(*options, bitsync="pass", lean="pass", pin=PIN, reason=None, script=None):
    script = script or Path(__file__).with_name("formal_evidence.py")
    cmd = [sys.executable, "-B", str(script),
           "--commit", pin, *options]
    proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=15)
    ok = bitsync == lean == "pass"
    check(proc.returncode == (0 if ok else 1), "exit status")
    result = json.loads(proc.stdout)
    check(result["status"] == ("pass" if ok else "blocked") and result["solvers_run"] is False
          and result["whole_chip"] is False and result["coverage_credit"] is False, "claim")
    for name, expected in (("bitsync", bitsync), ("lean", lean)):
        lane = result["lanes"][name]
        check(lane["status"] == expected and (name + " " + expected).encode() in proc.stderr, name)
        check(("evidence" in lane) == (expected == "pass"), "partial evidence")
        if expected == "pass":
            check(lane["engine_logs"]["file_count"] == (24 if name == "bitsync" else 5),
                  "raw engine count")
        if expected == "blocked" and reason:
            check(reason in lane["reason"], "wrong rejection " + lane["reason"])
    if bitsync == "pass":
        cases = result["lanes"]["bitsync"]["evidence"]["integration"]["cases"]
        case, = [v for v in cases if v["id"] == "qualified_cover"]
        check(case["console_cover_steps"] == [3, 4, 4, 5, 7] and case["witnesses"] == 6
              and case["goals"][-1] == ["status_queue_reference.vh:53", 8], "abbreviated summary")
    return result


@contextmanager
def changed(path, data):
    original = tx.read(path)
    if data is None:
        path.unlink()
    else:
        path.write_bytes(data)
    try:
        yield
    finally:
        path.write_bytes(original)


def exercise(args, tmp):
    left = ["--bitsync", args.bitsync, "--bitsync-seal", args.bitsync_seal]
    right = ["--lean", args.lean, "--lean-seal", args.lean_seal]
    baseline = cli(*left, *right)
    cli(*left, lean="not-run")
    cli(*right, bitsync="not-run")
    cli(*left, *right, pin="1" * 40, bitsync="blocked", lean="blocked", reason="source pin")
    cli("--bitsync", args.bitsync, *right, bitsync="blocked", reason="external seal")
    cli(*left, "--lean", args.lean, "--lean-seal", "0" * 64, lean="blocked", reason="file digest")

    # A missing or different prerequisite must block before importing a local module.
    script = tmp / "formal_evidence.py"
    script.write_bytes(tx.read(Path(__file__).resolve().with_name(script.name)))
    cli(*left, *right, bitsync="blocked", lean="blocked", reason="local lean", script=script)
    (tmp / "lean_tx").mkdir()
    (tmp / "lean_tx/review.py").write_text("raise AssertionError('unapproved module')\n")
    cli(*left, *right, bitsync="blocked", lean="blocked", reason="local lean", script=script)

    def copy(name):
        dest = tmp / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(tx.read(args.bitsync / name))

    # Only the reviewed, bounded BITSYNC inputs, logs, receipts and VCDs.
    for name in ("seal.txt", "source_status", "provenance.log", "inputs.sha256"):
        copy(name)
    sources = tx.read(tmp / "inputs.sha256")
    check(tx.sha(sources) == INPUTS, "input inventory")
    for name in index(sources):
        copy("design/" + name)
    for family, plan in PLAN.items():
        copy(family + ".exit")
        copy(family + "/result.json")
        for names in plan.values():
            for case in names:
                prefix = Path(family) / case
                copy(prefix.with_suffix(".log"))
                for name in ("status", "logfile.txt", "PASS", "FAIL"):
                    if (args.bitsync / prefix / name).exists():
                        copy(prefix / name)
                for part in ("logfile.txt", "logfile2.txt"):
                    path = prefix / "engine_0" / part
                    if (args.bitsync / path).exists():
                        copy(path)
                for wave in (args.bitsync / prefix / "engine_0").glob("trace*.vcd"):
                    copy(prefix / "engine_0" / wave.name)
    # Lean copies use only the adapter's source, marker, staging and log subset.
    lean_dir = tmp / "lean_bundle"
    run = Path("base/build/formal_lean_disabled_state")
    def lean_copy(name):
        dest = lean_dir / name
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(tx.read(args.lean / name))

    for name in ("seal.txt", "provenance.log", "fresh.exit"):
        lean_copy(name)
    for name in tx.SOURCES:
        lean_copy(Path("base") / name)
    for pattern in ("result.json", "*.log", "*/status", "*/PASS", "*/FAIL", "*/logfile.txt",
                    "*/config.sby", "*/src/*", "*-source/*", "native/*", "*/engine_0/*.vcd",
                    "*/engine_0/logfile.txt"):
        for src in (args.lean / run).glob(pattern):
            lean_copy(src.relative_to(args.lean))
    right[1] = lean_dir
    left[1] = tmp
    check(cli(*left, *right) == baseline, "relocated proof bytes")
    # Each of the 29 exact paths must be individually required.
    primary = [tmp / family / name / "engine_0/logfile.txt" for family, plan in PLAN.items()
               for names in plan.values() for name in names]
    secondary = [p.with_name("logfile2.txt") for p in primary if p.with_name("logfile2.txt").exists()]
    lean_primary = [lean_dir / run / name / "engine_0/logfile.txt"
                    for names in tx.GROUPS.values() for name in names]
    check((len(primary), len(secondary), len(lean_primary)) == (17, 7, 5), "inventory size")
    for path in primary + secondary + lean_primary:
        with changed(path, None):
            cli(*left, *right, **({"lean": "blocked"} if path in lean_primary else {"bitsync": "blocked"}),
                reason="engine log inventory")
    seal = tmp / "seal.txt"
    with changed(seal, None):
        cli(*left, *right, bitsync="blocked")
    with changed(tmp / "design/src/trw_pin_bs.v", None):
        cli(*left, *right, bitsync="blocked")
    folder = tmp / "integration/qualified_cover"
    marker = folder / "PASS"
    with changed(marker, b"".join(tx.read(marker).splitlines(keepends=True)[:-3])):
        cli(*left, *right, bitsync="blocked", reason="abbreviated console")
    with changed(folder / "engine_0/trace5.vcd", None):
        cli(*left, *right, bitsync="blocked", reason="wave inventory")
    with changed(tmp / "merged/missing_mode_write/status", b"PASS 0 0\n"):
        cli(*left, *right, bitsync="blocked", reason="status file")

    engine = folder / "engine_0/logfile.txt"
    for mutation in (b"", tx.read(engine)[:-1], tx.read(engine).splitlines(keepends=True)[0]):
        with changed(engine, mutation):
            cli(*left, *right, bitsync="blocked")
    secondary = tmp / "cone/baseline_control/engine_0/logfile2.txt"
    with changed(secondary, tx.read(engine)):
        cli(*left, *right, bitsync="blocked", reason="standalone witness replay")
    extra = engine.with_name("logfile3.txt")
    extra.write_bytes(tx.read(engine))
    cli(*left, *right, bitsync="blocked", reason="engine log inventory")
    extra.unlink()

    # Change the same harmless time stamp in every log; reseal both nested hashes.
    # The job-relative raw engine digest must detect even a consistent change.
    outer = folder.with_suffix(".log")
    receipt = tmp / "integration/result.json"
    def edit(data):
        changed_data = data.replace(b"0:00:00  Solver:", b"0:00:01  Solver:", 1)
        check(changed_data != data, "missing solver line")
        return changed_data

    original = tx.read(outer)
    altered = edit(original)
    old_json = tx.read(receipt)
    new_json = old_json.replace(tx.sha(original).encode(), tx.sha(altered).encode())
    modified = tx.read(seal).replace(tx.sha(old_json).encode(), tx.sha(new_json).encode())
    with (changed(engine, edit(tx.read(engine))), changed(outer, altered),
          changed(folder / "logfile.txt", altered), changed(receipt, new_json), changed(seal, modified)):
        cli(*left[:-1], tx.sha(modified), *right, bitsync="blocked", reason="inventory digest")

    # A valid-looking five-row summary cannot replace the omitted sixth engine event.
    outer = folder.with_suffix(".log")
    shortened = b"".join(line for line in tx.read(outer).splitlines(keepends=True)
                         if b"Reached cover statement in step 8 " not in line)
    with changed(outer, shortened), changed(folder / "logfile.txt", shortened):
        cli(*left, *right, bitsync="blocked", reason="missing engine cover")

    # Re-seal deliberately bad private copies to isolate semantic checks.
    for family, keys, value, reason in [
            ("cone", ["scope"], "whole chip", "static scope"),
            ("cone", ["baseline_control", "status"], "PASS", "task receipt"),
            ("integration", ["proofs", "qualified", "engine"], "smtbmc z3", "task receipt"),
            ("integration", ["proofs", "qualified_cover", "cover_steps"], [3, 4, 4, 5], "task receipt"),
            ("merged", ["proofs", "extra"], {}, "case identities")]:
        path = tmp / family / "result.json"
        raw = tx.read(path)
        obj = node = json.loads(raw)
        for key in keys[:-1]:
            node = node[key]
        node[keys[-1]] = value
        new = json.dumps(obj).encode()
        modified = tx.read(seal).replace(tx.sha(raw).encode(), tx.sha(new).encode())
        with changed(path, new), changed(seal, modified):
            cli(*left[:-1], tx.sha(modified), *right, bitsync="blocked", reason=reason)
    check(cli(*left, *right) == baseline, "positive restoration")
    print("PASS: CLI prerequisites, seals, pins, scope, six-goal cover and standalone engine controls")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bitsync", "lean"):
        parser.add_argument("--" + name, type=Path, required=True)
        parser.add_argument("--" + name + "-seal", required=True)
    with tempfile.TemporaryDirectory() as scratch:
        exercise(parser.parse_args(), Path(scratch))
