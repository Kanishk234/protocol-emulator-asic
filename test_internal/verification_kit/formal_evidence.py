"""Read-only cross-check of two externally sealed proof bundles. No solver is run."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys


def lean_reviewer():
    # Read the reviewed local prerequisite, never a reviewer in an evidence tree.
    path = Path(__file__).resolve().parent / "lean_tx" / "review.py"
    if path.resolve() != path or not path.is_file() or path.stat().st_size > 65536:
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != (
            "2c1dd085c5d369198a9856893b7e9ece64ea3cf6627f75e9eb698c955b3bc60f"):
        return None
    spec = importlib.util.spec_from_file_location("lean_tx_review", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    tx = lean_reviewer()
except (OSError, RuntimeError):
    tx = None


PIN = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
TREE = "c657c98848beaa93804d342a75cbf05d654f9a96"
INPUTS = "5493755e318336d6f460e22c086f6ba271845f882816d38da7050a8ec3da3121"
# Canonical static claim metadata, excluding tasks (times, logs and waves).
# Includes exact assumptions, tool versions, source and generated-input IDs.
CLAIMS = {
    "cone": "9bb27478e7e903ed414c8c110c1ce392a7bd71aa47ff01e34e445c673a100ed9",
    "integration": "4d760a75b0386e5c56294d235aeabab556b583b941bc4c1cf4e0c84604722286",
    "merged": "a49decc70dbcdbcfefd88c72fec359f908dd238d24a23a06e5e2c92a6edc77f3",
}
PROOFS = {"cone": ["safety"], "integration": ["qualified", "lean_qualified"],
          "merged": ["full", "lean", "mode_full", "mode_lean"]}
Q = "status_queue_reference.vh:"
F = "pin_unit_flags.vh:"
COVERS = {
    "reachable": [(Q+"47", 2), (Q+"45", 2), (Q+"54", 3), (Q+"53", 3)],
    "qualified_cover": [(F+"45", 3), (F+"46", 4), (F+"47", 4),
                        (Q+"54", 5), (Q+"45", 7), (Q+"53", 8)],
    "lean_qualified_cover": [(F+"45", 3), (F+"46", 4)],
}
FAULTS = {
    "baseline_control": [(Q+"40", 3), (Q+"41", 3)],
    "lose_second_pending": [(Q+"41", 3)],
    "ignore_old_pending": [(Q+"43", 3)],
    "suppress_loss": [(Q+"44", 2)],
    "wrong_level": [("merged_pin_output.vh:13", 1)],
    "missing_se0": [("merged_pin_output.vh:14", 1)],
    "missing_mode_write": [("mode_bad.v:29", 1)],
}
PLAN = {
    "cone": {"proofs": [*PROOFS["cone"], "reachable"], "baseline_control": ["baseline_control"],
             "mutation_controls": ["lose_second_pending", "ignore_old_pending", "suppress_loss"]},
    "integration": {"proofs": [*PROOFS["integration"], "qualified_cover", "lean_qualified_cover"]},
    "merged": {"proofs": PROOFS["merged"],
               "fault_controls": ["wrong_level", "missing_se0", "missing_mode_write"]},
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


# Exact standalone raw engine logs for the two reviewed runs only.
# Paths relative to the original job root, never the producer's absolute path.
ENGINE_PINS = {
    "bitsync": "f05b320424f924325e93f9ffcf8f9f9cd30ebac9bc50a4b374fc540453024daf",
    "lean": "10e7caa286b0fbb2439ffded250d4f0ce14e51d4f54eb33ea5ffb93ed19c653d",
}


def engine_stream(folder, primary, replay, lean_job):
    """Compare every engine output line in order, not just a status substring."""
    key = folder.name
    cover = key == "reachable" if lean_job else key in COVERS
    fault = key in (tx.FAULTS if lean_job else FAULTS)
    z3 = cover or (lean_job and fault)
    marker = "] engine_0: "
    stream = [line.partition(marker)[2] for line in tx.read(folder / "logfile.txt").decode().splitlines()
              if marker in line]
    check(len(stream) >= 4 and stream[0] == ("smtbmc z3" if z3 else "abc pdr") and
          stream[1].startswith("starting process "), "engine process header")
    block = primary.decode().splitlines()
    check(stream[2:2+len(block)] == block, "standalone engine transcript")
    tail = stream[2+len(block):]
    status = "FAIL" if fault else ("pass" if cover else "PASS")
    rc = int(lean_job and fault)
    check(tail[:2] == [f"finished (returncode={rc})", "Status returned by engine: " + status],
          "engine termination")
    if z3:
        check(block[0].endswith("Solver: z3") and
              block[-1].endswith("Status: failed" if fault else "Status: passed"), "Z3 termination")
    elif fault:
        check("was asserted in frame " in block[-1], "ABC counterexample")
    else:
        check(len(block) >= 2 and block[-2].startswith("Property proved.") and
              block[-1] == "Counter-example is not available.", "ABC proof")
    if replay is None:
        check(len(tail) == 2, "unexpected engine tail")
        return
    # ABC's seven failed controls are replayed by Yices after witness conversion.
    second = replay.decode().splitlines()
    check(len(tail) == 9 + len(second) and tail[2].startswith("starting process ") and
          "yosys-witness aiw2yw " in tail[2] and tail[3].startswith("Converting AIGER") and
          tail[4].startswith("Using Yosys witness") and tail[5].startswith("Converted ") and
          tail[6] == "finished (returncode=0)" and tail[7].startswith("starting process ") and
          "yosys-smtbmc -s yices " in tail[7] and tail[8:-1] == second and
          tail[-1] == "finished (returncode=1)" and second[0].endswith("Solver: yices") and
          second[-1].endswith("Status: FAILED"), "standalone witness replay")


def engine_inventory(root, lane):
    lean_job = lane == "lean"
    jobs = ([root / name for names in tx.GROUPS.values() for name in names] if lean_job else
            [root / family / name for family, plan in PLAN.items()
             for names in plan.values() for name in names])
    # Also reject new job-level engine directories outside the required roster.
    for parent in {job.parent for job in jobs}:
        check(parent.resolve() == parent.absolute(), "linked family")
        for child in parent.iterdir():
            check(not child.is_symlink(), "linked job")
            if child.is_dir() and child not in jobs:
                check(not any(child.glob("engine_*")), "unexpected engine job")
    hashes = {}
    for folder in jobs:
        check(folder.resolve() == folder.absolute() and folder.is_dir(), "engine task directory")
        engine = folder / "engine_0"
        check(set(folder.glob("engine_*")) == {engine} and engine.is_dir() and not engine.is_symlink(),
              "engine directory")
        names = ["logfile.txt"]
        if not lean_job and folder.name in FAULTS:
            names.append("logfile2.txt")
        check({p.name for p in engine.glob("logfile*")} == set(names), "engine log inventory")
        blocks = []
        for name in names:
            path = engine / name
            raw = tx.read(path)
            check(raw.endswith(b"\n"), "engine log incomplete")
            hashes[path.relative_to(root).as_posix()] = tx.sha(raw)
            blocks.append(raw)
        engine_stream(folder, blocks[0], blocks[1] if len(blocks) == 2 else None, lean_job)
    check(tx.sha(tx.canonical(hashes)) == ENGINE_PINS[lane], "standalone engine inventory digest")
    return {"file_count": len(hashes), "path_hash_map_sha256": ENGINE_PINS[lane]}


def index(raw):
    entries = {}
    for line in raw.decode("ascii").splitlines():
        digest, _, name = line.partition("  ")
        check(re.fullmatch("[0-9a-f]{64}", digest) and name and name not in entries, "seal format")
        entries[name] = digest
    return entries


def verified(root, name, digests):
    check(name in digests, "missing seal entry")
    data = tx.read(root / name)
    check(tx.sha(data) == digests[name], "file digest")
    return data


def witness(folder, item):
    name = folder.name
    cover, fault = name in COVERS, name in FAULTS
    status, rc = ("FAIL", 2) if fault else ("PASS", 0)
    engine = "smtbmc z3" if cover else "abc pdr"
    raw = tx.read(folder.with_suffix(".log"))
    log = tx.read(folder / "logfile.txt")
    suffix = ""
    if fault:
        task = "check" if folder.parent.name == "merged" else "safety"
        suffix = r"SBY \d\d:\d\d:\d\d The following tasks failed: \['" + task + r"'\]\n"
    check(raw.startswith(log) and re.fullmatch(suffix, raw[len(log):].decode()), "console/log mismatch")
    prefix = re.compile(r"^SBY \d\d:\d\d:\d\d \[.*/" + folder.parent.name + "/" + name + r"\] ")
    lines = log.decode().splitlines()
    check(lines and all(prefix.match(line) for line in lines), "log identity")
    body = [prefix.sub("", line) for line in lines]
    text = "\n".join(body)
    check([line for line in body if line.startswith("DONE")] == [f"DONE ({status}, rc={rc})"]
          and body[-1].startswith("DONE") and "ERROR:" not in text, "terminal status")
    check([x.upper() for x in body if "Status returned by engine:" in x] ==
          ["ENGINE_0: STATUS RETURNED BY ENGINE: " + status], "engine status")
    check(text.count("engine_0: Property proved.") == int(not (cover or fault)), "PDR proof")
    markers = {s for s in ("PASS", "FAIL", "ERROR", "TIMEOUT", "UNKNOWN") if (folder / s).exists()}
    check(markers == {status}, "unexpected marker")
    marker = tx.read(folder / status).decode().splitlines()
    tx.check_status(marker, tx.read(folder / "status").decode(), status, rc)
    check(marker[2] == f"engine_0 ({engine}) returned " + ("pass" if cover else status), "engine identity")
    full = [s for s in marker if not s.endswith(".yw")]
    summary = [re.sub(r"trace: .*/" + name + r"/engine_0/", "trace: engine_0/", s[9:])
               for s in body if s.startswith("summary: ")]
    # SBY abbreviates this one six-goal console after five. Require the engine
    # and PASS file to give all six distinct goals, including the step-8 wave.
    if name == "qualified_cover":
        check(len(summary) == len(full) >= 5 and summary[:-2] == full[:-2] and summary[-2] == "and 1 further trace"
              and re.fullmatch(r"see .*/qualified_cover/PASS for a complete summary", summary[-1]),
              "abbreviated console")
    else:
        check(summary == full, "summary mismatch")
    goals = COVERS.get(name, FAULTS.get(name, []))
    actual = [(src, int(step)) for src, step in re.findall(
        r"^  (?:reached cover statement|failed assertion) .*? at ([\w.]+:\d+)\..*? step (\d+)$",
        "\n".join(marker), re.M)]
    check(actual == goals and
          sum("reached cover statement" in x for x in marker) == len(COVERS.get(name, [])) and
          sum("failed assertion" in x for x in marker) == len(FAULTS.get(name, [])),
          "incomplete marker goals")
    reaches = [(src, int(step)) for step, src in re.findall(
        r"Reached cover statement in step (\d+) at .*?: ([\w.]+:\d+)\.", text)]
    failures = re.findall(r"Assert failed in .*?: ([\w.]+:\d+)\.", text)
    check(reaches == COVERS.get(name, []) and text.count("Reached cover statement") == len(reaches),
          "missing engine cover")
    check(failures == [src for src, _ in FAULTS.get(name, [])] and
          text.count("Assert failed in ") == len(failures), "wrong negative control")
    paths = ["engine_0/trace.vcd"] if fault else [
        f"engine_0/trace{i}.vcd" for i in range(len(reaches))]
    check([s.split()[-1] for s in marker if s.endswith(".vcd")] == paths, "marker waves")
    check({p.relative_to(folder).as_posix() for p in folder.rglob("*.vcd")} == set(paths), "wave inventory")
    check(type(item) is dict, "result task")
    seconds = item.get("seconds")
    check(type(seconds) in (float, int) and 0 <= seconds <= 360, "duration")
    expected = dict(engine=engine, status=status, seconds=seconds, log_sha256=tx.sha(raw),
                    witnesses_sha256={p: tx.sha(tx.read(folder / p)) for p in paths},
                    cover_steps=[step for _, step in reaches[:5]])
    check(tx.canonical(item) == tx.canonical(expected), "task receipt")
    return {"id": name, "engine": engine, "observed": status, "goals": goals,
            "kind": "negative" if fault else "cover" if cover else "unbounded",
            "witnesses": len(paths), "console_cover_steps": expected["cover_steps"]}


def bitsync(root, seals):
    sources = verified(root, "inputs.sha256", seals)
    check(tx.sha(sources) == INPUTS, "formal source manifest")
    # File names are used only after verifying this exact trusted manifest.
    inputs = index(sources)
    for name in inputs:
        verified(root / "design", name, inputs)
    check(verified(root, "source_status", seals) == b"ALL_INPUTS_UNCHANGED\n", "source status")
    groups = {}
    for family, plan in PLAN.items():
        check(verified(root, family + ".exit", seals) == b"0\n", "driver exit")
        data = verified(root, family + "/result.json", seals)
        doc = json.loads(data.decode(), object_pairs_hook=tx.unique)
        check(type(doc) is dict and plan.keys() <= doc.keys(), "missing task group")
        meta = {k: v for k, v in doc.items() if k not in plan}
        encoded = json.dumps(meta, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        check(tx.sha(encoded) == CLAIMS[family], "static scope or provenance")
        cases = []
        for key, tasks in plan.items():
            items = {key: doc[key]} if key == "baseline_control" else doc[key]
            check(type(items) is dict and items.keys() == set(tasks), "case identities")
            for name in tasks:
                cases.append(witness(root / family / name, items[name]))
        groups[family] = {"scope": doc["scope"], "cases": cases, "receipt_sha256": tx.sha(data)}
        if family == "integration":
            groups[family]["premise"] = doc["merged_mode_premise"]
    return groups


def lean(root, seals):
    check(verified(root, "fresh.exit", seals) == b"0\n", "driver exit")
    name = "base/build/formal_lean_disabled_state/result.json"
    receipt = verified(root, name, seals)
    result = tx.review(root / "base", (root / name).parent, tx.sha(receipt))
    check(result["input_pin"] == PIN and result["lean_tx_receipt"] == "MATCH", "lean scope")
    return dict(result, scope=tx.META["scope"], parameters=tx.META["parameters"],
                proof_id="safety", cover_id="reachable", cover_sites={"service.sv:31": 2, "service.sv:32": 2},
                expected_failures=tx.FAULTS)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--commit", required=True)
    for lane in ("bitsync", "lean"):
        parser.add_argument("--" + lane, type=Path)
        parser.add_argument("--" + lane + "-seal")
    args = parser.parse_args()
    report = dict(profile="formal-evidence", expected_pin=PIN, tree=TREE, solvers_run=False,
                  coverage_credit=False, whole_chip=False, pin_matches=args.commit == PIN, lanes={})
    for lane, verify in (("bitsync", bitsync), ("lean", lean)):
        root = getattr(args, lane)
        digest = getattr(args, lane + "_seal")
        entry = report["lanes"][lane] = {"status": "not-run"}
        if root is not None or digest is not None:
            try:
                check(tx is not None, "missing or different local lean reviewer")
                check(args.commit == PIN, "source pin")
                check(root is not None and digest is not None and re.fullmatch("[0-9a-f]{64}", digest),
                      "bundle and external seal required")
                seals = index(verified(root, "seal.txt", {"seal.txt": digest}))
                provenance = verified(root, "provenance.log", seals).decode().splitlines()
                offset = 1 if lane == "lean" else 0
                check(provenance[offset:offset+2] == [PIN, TREE], "source provenance")
                evidence = verify(root, seals)
                job_root = root if lane == "bitsync" else root / "base/build/formal_lean_disabled_state"
                logs = engine_inventory(job_root, lane)
                entry.update(status="pass", seal_sha256=digest, evidence=evidence, engine_logs=logs)
            except (ValueError, OSError, RecursionError, RuntimeError) as exc:
                entry.update(status="blocked", reason=str(exc) if type(exc) is ValueError else type(exc).__name__)
        print(lane, entry["status"], entry.get("reason", ""), file=sys.stderr)
        if entry["status"] == "pass":
            print("  Standalone engine logs:", entry["engine_logs"]["file_count"], file=sys.stderr)
            if lane == "bitsync":
                print("  7 scoped PDR proofs; 12 cover goals; 7 expected failures. "
                      "Static interface premises apply. Step 8 checked beyond console summary.", file=sys.stderr)
            else:
                print("  1 PDR proof after reset (FULL=0); 2 covers; 3 expected failures.", file=sys.stderr)
    ok = all(v["status"] == "pass" for v in report["lanes"].values())
    report["status"] = "pass" if ok else "blocked"
    print("Formal evidence:", report["status"], "(archive review only, no solver run)", file=sys.stderr)
    print(json.dumps(report, sort_keys=True, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
