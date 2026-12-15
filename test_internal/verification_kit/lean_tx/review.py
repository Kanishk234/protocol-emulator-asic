"""Read-only check of the native lean-TX proof bundle, not a coverage overlay."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys


PIN = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
SOURCES = {
    "src/trw_pin_tx.v": "938429829daa928f6f0a518bcce20011ed12a2d6a05a9916fe765a5ec125e560",
    "src/trw_defs.vh": "8291ac85fed90fbfa9d314436ae5c60e6944347e4115b3668431ed3044c60848",
    "scripts/formal_lean_disabled_state.py": "ad0601f72384a03ebdfe7b96b12008afcaa359d8d1da34731a389d6c2f9aa9cc",
    "scripts/formal_channels.py": "971c011e17e2eaa72c8a5b39d780e79bd3d2374cd17d66e5bbe22b23b295fb2b",
    "scripts/formal_i2c_prefix_composition.py": "448d466187257037530bb85f8c86e327e054369835ad0e6f36fcc1e58be93252",
}
STAGING = "55a1f9ee29ffb4a9eab566f243c8f60c3cf082367bc834f3f5f6de2aa343ba3e"
MARKERS = "ac16b6d94169e97e57e1207c918734a514de81088c7208291bfbbca0ad296560"
WAVES = "b25d9d0f4a420557fbf1f7d9a2e4fadd1b34d67ab5e8fb650f981a0d869d6275"
META = {
    "source_sha256": SOURCES,
    "parameters": dict(FULL=0, USE_LEVEL_CACHE=1, FRAC=8),
    "proved_zero_state_widths": dict(ct=25, cph=1, pt=12, ps=8, pl_ph=1),
    "native_functional_text_unchanged": True,
    "phase4_gate_complete": False,
    "scope": ("After the first synchronous reset, native lean TX carrier/PULSE state remains zero "
              "for arbitrary configuration, restarts, tokens, live and pins. No invariant for shared "
              "timers, FULL=1 or whole-chip/per-instance coverage."),
}
FAULTS = {"bad_reset": 2, "enable_carrier": 4, "enable_pulse": 4}
GROUPS = {"proofs": ("safety", "reachable"), "mutation_controls": tuple(FAULTS)}
COMMON = ("service.sv", "trw_pin_tx.v", "trw_defs.vh")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs), "duplicate JSON field")
    return dict(pairs)


def read(path):
    require(path.absolute() == path.resolve() and path.is_file(), "missing or linked file")
    with path.open("rb") as stream:
        data = stream.read(1024 * 1024 + 1)
    require(0 < len(data) <= 1024 * 1024, "invalid file size")
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return json.dumps(data, sort_keys=True, allow_nan=False).encode()


def check_status(summary, status_line, status, rc):
    # SBY writes process (CPU) seconds, not elapsed wall time, to task/status.
    require(len(summary) >= 3, "elapsed summary")
    for line, kind in zip(summary, ("clock", "process")):
        prefix = f"Elapsed {kind} time [H:MM:SS (secs)]: "
        match = re.fullmatch(re.escape(prefix) + r"(\d+):([0-5]\d):([0-5]\d) \((\d+)\)", line)
        require(match, "elapsed " + kind)
        hours, minutes, seconds, total = map(int, match.groups())
        require(total == hours * 3600 + minutes * 60 + seconds
                and line == f"{prefix}{hours}:{minutes:02}:{seconds:02} ({total})", "elapsed " + kind)
        if kind == "process":
            require(status_line == f"{status} {rc} {total}\n", "status file")


def check_log(folder, raw, engine, status):
    name = folder.name
    log = read(folder / "logfile.txt")
    suffix = rb"SBY \d\d:\d\d:\d\d The following tasks failed: \['safety'\]\n" if name in FAULTS else b""
    require(raw.startswith(log) and re.fullmatch(suffix, raw[len(log):]), "log pair")
    lines = log.decode().splitlines()
    rc = 2 if name in FAULTS else 0
    prefix = re.compile(r"^SBY \d\d:\d\d:\d\d \[.*/" + name + r"\] ")
    require(lines and all(prefix.match(line) for line in lines), "task identity")
    body = [prefix.sub("", line) for line in lines]
    require([x for x in body if x.startswith("DONE")] == [f"DONE ({status}, rc={rc})"]
            and body[-1].startswith("DONE"), "terminal status")
    require([x.upper() for x in body if "Status returned by engine:" in x] ==
            [f"ENGINE_0: STATUS RETURNED BY ENGINE: {status}"], "engine status")
    require(not any("ERROR:" in x for x in body), "engine error")
    require([x for x in body if x.startswith("summary: engine_0 (")] ==
            [f"summary: engine_0 ({engine}) returned " + ("pass" if name == "reachable" else status)],
            "engine result")
    markers = {s for s in ("PASS", "FAIL", "ERROR", "UNKNOWN", "TIMEOUT") if (folder / s).exists()}
    require(markers == {status}, "contradictory status")
    summary = read(folder / status).decode().splitlines()
    # SBY's console includes absolute VCD paths but omits the YW sidecars.
    console = [re.sub(r"trace: .*/" + name + r"/engine_0/", "trace: engine_0/", x[9:])
               for x in body if x.startswith("summary: ")]
    require([x for x in summary if not x.endswith(".yw")] == console, "summary")
    check_status(console, read(folder / "status").decode(), status, rc)
    text = "\n".join(body)
    require(text.count("Assert failed in ") == int(name in FAULTS), "assertion count")
    require(text.count("Reached cover statement") == (2 if name == "reachable" else 0), "cover count")
    if name == "safety":
        require(text.count("engine_0: Property proved.") == 1, "unbounded PDR")
    elif name == "reachable":
        goals = re.findall(r"Reached cover statement in step (\d+) at lean_disabled_state: service.sv:(\d+)\.", text)
        require(sorted(goals) == [("2", "31"), ("2", "32")], "SHIFT/CLKGEN covers")
    else:
        require(text.count("Assert failed in lean_disabled_state: service.sv:30.") == 1
                and summary[-1].endswith(f"service.sv:30.9-30.34 step {FAULTS[name]}"), "fault witness")
    return summary[2:]


def review(source, run, receipt_sha256):
    raw = read(run / "result.json")
    require(sha(raw) == receipt_sha256, "receipt digest")
    doc = json.loads(raw.decode(), object_pairs_hook=unique)
    require(type(doc) is dict and set(doc) == META.keys() | GROUPS.keys(), "receipt schema")
    for field, value in META.items():
        require(canonical(doc[field]) == canonical(value), field)
    for name, digest in SOURCES.items():
        require(sha(read(source / name)) == digest, "source " + name)
    staged, waves, markers = {}, {}, {}
    for group, cases in GROUPS.items():
        require(type(doc[group]) is dict and doc[group].keys() == set(cases), group)
        for name in cases:
            folder = run / name
            scratch = name + "-source" if name in FAULTS else "native"
            for directory, files in ((name, ("config.sby",)), (name + "/src", COMMON),
                                     (scratch, COMMON + ("proof.sby",))):
                for file in files:
                    key = directory + "/" + file
                    staged[key] = sha(read(run / key))
            status = "FAIL" if name in FAULTS else "PASS"
            engine = "abc pdr" if name == "safety" else "smtbmc z3"
            log = read(run / (name + ".log"))
            paths = [] if name == "safety" else ["engine_0/trace.vcd"]
            if name == "reachable":
                paths = ["engine_0/trace0.vcd", "engine_0/trace1.vcd"]
            require({p.relative_to(folder).as_posix() for p in folder.rglob("*.vcd")} == set(paths), "wave inventory")
            witnesses = {p: sha(read(folder / p)) for p in paths}
            waves.update({name + "/" + p: h for p, h in witnesses.items()})
            item = doc[group][name]
            require(type(item) is dict, name)
            sec = item.get("seconds")
            require(type(sec) in (float, int) and 0 <= sec <= 180 and math.isfinite(sec), "duration")
            expected = dict(status=status, seconds=sec, engine=engine, log_sha256=sha(log),
                            cover_steps=[2, 2] if name == "reachable" else [], witnesses_sha256=witnesses)
            require(canonical(item) == canonical(expected), name + " record")
            markers[name] = check_log(folder, log, engine, status)
    require(sha(canonical(markers)) == MARKERS, "terminal markers")
    require(sha(canonical(staged)) == STAGING, "staged inputs")
    require(sha(canonical(waves)) == WAVES, "witness bytes")
    return dict(input_pin=PIN, receipt_sha256=receipt_sha256, lean_tx_receipt="MATCH",
                unbounded_proofs=1, covers=2, rejected_mutations=3, coverage_credit=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path, required=True)
    cli.add_argument("--run", type=Path, required=True)
    cli.add_argument("--receipt-sha256", required=True)
    args = cli.parse_args()
    try:
        print(json.dumps(review(args.source, args.run, args.receipt_sha256), sort_keys=True))
    except (ValueError, OSError, RecursionError, RuntimeError) as error:
        print("REJECT: " + (str(error) if type(error) is ValueError else type(error).__name__), file=sys.stderr)
        sys.exit(1)
