"""Fresh digital mapping replay only. No inputs except pinned files; see README."""
import argparse
from contextlib import contextmanager
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PIN = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
RECIPES = "dcfb839fe9fd33c0d3dc0540bd5566542382e0f0b8dd382abb4adc1bac15f5e2"
VERSION = "Yosys 0.66+179 (git sha1 e74db6dea, Release, Clang /usr/bin/clang++ 18.1.8)"
NOTICE = 'ABC: Warning: The network is combinational (run "fraig" or "fraig_sweep").'
QS = {"sync": 32, "n5": 26, "n6": 27, "n7": 28, "fabric": 241}
BUILD = ("synth", "miter", "watch")
SOLVED = {"same", "prefix", "universal", "base", "step"}
NEGATIVE = {"wrong", "suppress", "noreset"}
WITNESS = {"witness", "startup", "saturation"}
DEADLINE = 180


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path, digest):
    require(path.absolute() == path.resolve(strict=True) and path.is_file()
            and path.stat().st_size <= 32 << 20, f"not a regular bounded input: {path.name}")
    raw = path.read_bytes()
    require(sha(raw) == digest, f"pin mismatch: {path.name}")
    return raw


def roster(case):
    if case == "sync":
        return "synth miter universal same wrong startup".split()
    jobs = "synth miter prefix same wrong witness watch base step noreset".split()
    if case != "fabric":
        jobs.append("suppress")
    if case == "n5":
        jobs.append("saturation")
    return jobs


def preflight(suite, liberty):
    require(sys.platform == "linux" and os.uname().machine == "x86_64", "Linux x86-64 only")
    spec = json.loads(pinned(HERE / "recipes.json", RECIPES))
    require(list(spec["cases"]) == list(QS), "recipe order")
    for key, case in spec["cases"].items():
        jobs = roster(key)
        require(set(case["build"]) == set(jobs).intersection(BUILD)
                and set(case["sat"]) == set(jobs).difference(BUILD), "job set")
        files = {"compare.v"} if key == "sync" else {"compare.v", "watch.v"}
        require(set(case["files"]) == files | {job + ".ys" for job in jobs}, "script set")
    tools = {name: pinned(suite / name, h) for name, h in spec["suite"].items()}
    src = {name: pinned(ROOT / "src" / name, h) for name, h in spec["source"].items()}
    src["typ.lib"] = pinned(liberty, spec["liberty"])
    return spec, tools, src


def graph(directory, case, job):
    # In addition to byte equality of the entire reviewed graph and exact proof IL,
    # count actual Q pins, check the shared clock, independence, and exposure.
    fn = "mapped" if job == "synth" else job
    modules = json.loads((directory / (fn + ".json")).read_bytes())["modules"]
    require(len(modules) == 1, "unexpected extra modules")
    m = next(iter(modules.values()))
    require(not {"blackbox", "whitebox"}.intersection(m["attributes"]) and
            all("init" not in n["attributes"] for n in m["netnames"].values()), "opaque/init")
    ports = {k: p["bits"] for k, p in m["ports"].items()}
    used = set(b for p in m["ports"].values() if p["direction"] == "input" for b in p["bits"])
    if job != "synth":
        width = 16 if case == "sync" else 342 if case == "fabric" else 39
        require(len(ports["original"]) == len(ports["mapped"]) == width, "outputs")
    kinds = [("sg13cmos5l_dfrbpq_1", None)] if job == "synth" else [
        ("$dff", "origstate"), ("$_DFF_P_", "mapstate")]
    for kind, state in kinds:
        bits = []
        for cell in m["cells"].values():
            if cell["type"] != kind:
                continue
            c = cell["connections"]
            require(c.get("CLK", c.get("C")) == ports["clk"], "clock")
            if kind == "$dff":
                require(int(cell["parameters"]["CLK_POLARITY"], 2) == 1, "clock polarity")
            if job == "synth":
                require(c["RESET_B"] == ["1"], "physical reset pin")
            bits.extend(c["Q"])
        # The independent two-edge sync reference contributes another 32 bits.
        n = 64 if case == "sync" and kind == "$dff" else QS[case]
        require(len(bits) == len(set(bits)) == n and not used.intersection(bits), "Q count or alias")
        used.update(bits)
        if job == "watch":
            require(len(ports[state]) == n and set(ports[state]) == set(bits), "state exposure")


def grade(directory, key, recipe, job, rc, raw):
    require(rc == 0, f"{key}/{job} exit {rc}")
    text = raw.decode("ascii")
    footer = text.partition("End of script.")[2].splitlines()
    require(text.count("End of script.") == 1 and text.endswith("\n")
            and len(footer) == 3 and footer[0].startswith(" Logfile hash: ")
            and footer[1] == VERSION and footer[2].startswith("Time spent:")
            and not re.search("ERROR:|TIMEOUT|unsupported", text), "incomplete or failed log")
    expected = [NOTICE] * (2 if job == "synth" and key != "sync" else 0)
    require([s for s in text.splitlines() if "Warning:" in s] == expected, "warning policy")
    if job in BUILD:
        for name, digest in recipe["build"][job].items():
            pinned(directory / name, digest)
        graph(directory, key, job)
        return "graph-match"
    if job in SOLVED:
        marker, verdict = "SAT proof finished - no model found: SUCCESS!", "proved"
    elif job in NEGATIVE:
        marker, verdict = "SAT proof finished - model found: FAIL!", "counterexample"
    else:
        require(job in WITNESS, "unknown query")
        marker, verdict = "SAT solving finished - model found:", "witness"
    # Bind all assumptions, steps, imported cells, proof equations, model rows
    # and counterexamples. Only the nondeterministic final runtime footer is omitted.
    body = raw.split(b"End of script.")[0]
    require(sha(body) == recipe["sat"][job], f"SAT transcript differs: {key}/{job}")
    require(text.count(marker) == text.count("No constraints for initial state found.") == 1,
            "unexpected SAT result")
    if job == "wrong":
        frames = [int(f) for f in re.findall(r"^ +(\d+) \\mismatch +1 +1 +1$", text, re.M)]
        expected = {"sync": [3], "n5": [5, 6], "n6": [9, 10], "n7": [9, 10], "fabric": [8, 9]}
        require(frames == expected[key], "fault effect")
    return verdict


def limits():
    for kind, value in [(resource.RLIMIT_AS, 2 << 30), (resource.RLIMIT_FSIZE, 32 << 20),
                        (resource.RLIMIT_CPU, 45), (resource.RLIMIT_CORE, 0)]:
        resource.setrlimit(kind, (value, value))


@contextmanager
def supervisor():
    """For the single-threaded Linux CLI only: own children, defer interruptions."""
    require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, "need default SIGCHLD")
    # Linux prctl.h: PR_GET_CHILD_SUBREAPER=37, PR_SET_CHILD_SUBREAPER=36.
    prctl = ctypes.CDLL(None).prctl
    previous = ctypes.c_int()
    require(prctl(37, ctypes.byref(previous), 0, 0, 0) == 0, "subreaper unavailable")
    require(prctl(36, 1, 0, 0, 0) == 0, "subreaper denied")
    handlers, cancelled = {}, []

    def cancel(number, frame):
        cancelled.append(number)

    try:
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP, signal.SIGQUIT):
            handlers[sig] = signal.signal(sig, cancel)
        yield cancelled
    finally:
        for sig, handler in handlers.items():
            signal.signal(sig, handler)
        require(prctl(36, previous.value, 0, 0, 0) == 0, "cannot restore subreaper")


def terminal(proc):
    # WNOWAIT keeps this child unreaped, so the PID/PGID cannot be recycled.
    # ChildProcessError must abort, never blindly signal a numeric group.
    return os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOWAIT | os.WNOHANG)


def drain(proc):
    deadline = time.monotonic() + 2
    terminal(proc)  # still our child, alive or retained as a zombie
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    # Never signal again after this point. Adopted grandchildren may outlive
    # their parents briefly, so reap the whole session's initial group to ECHILD.
    rc = proc.wait(timeout=max(0, deadline - time.monotonic()))
    helpers = 0
    while time.monotonic() < deadline:
        try:
            child, _ = os.waitpid(-proc.pid, os.WNOHANG)
        except ChildProcessError:
            return rc, helpers
        if child:
            helpers += 1
        else:
            time.sleep(0.005)
    raise RuntimeError("worker group did not drain within cleanup grace")


def execute(directory, tool, job, end):
    start = time.monotonic()
    cap = min(end - start, 45 if job == "synth" else 30)
    require(cap > 0, "suite timeout")
    env = {"LC_ALL": "C", "PATH": "/usr/bin:/bin", "HOME": str(directory), "TMPDIR": "tmp"}
    path = directory / (job + ".log")
    with path.open("xb") as log, supervisor() as cancelled:
        proc = subprocess.Popen([str(tool), "-Q", "-s", job + ".ys"], cwd=directory,
                                env=env, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=limits)
        try:
            while not cancelled and terminal(proc) is None:
                if time.monotonic() - start >= cap:
                    raise subprocess.TimeoutExpired(proc.args, cap)
                time.sleep(0.005)
        finally:
            rc, helpers = drain(proc)
            (directory / (job + ".exit")).write_text(str(rc) + "\n")
            (directory / (job + ".adopted")).write_text(str(helpers) + "\n")
    elapsed = time.monotonic() - start
    require(not cancelled, "interrupted")
    require(rc or helpers == 0, "leader returned success with uncollected helper")
    require(elapsed <= cap, "job timeout")
    return rc, path.read_bytes(), elapsed


def replay(parent, spec, tools, src):
    require(parent.is_absolute() and parent.resolve(strict=True) == parent and parent.is_dir()
            and not parent.is_relative_to(ROOT) and re.fullmatch(r"/[a-zA-Z0-9_./-]+", str(parent)),
            "use an absolute, unlinked scratch parent outside the checkout (letters/digits/._-/)")
    for path in (parent, *parent.parents):
        stat = path.stat()
        require(stat.st_uid in {0, os.getuid()} and
                (not stat.st_mode & 0o022 or stat.st_mode & 0o1000), "untrusted scratch ancestor")
    end = time.monotonic() + DEADLINE
    root = Path(tempfile.mkdtemp(prefix="fresh-lec-", dir=parent))
    print("Scratch:", root, flush=True)
    report = {"source_files_at": PIN, "recipes": RECIPES, "wall_cap_s": DEADLINE,
              "runner_sha256": sha(Path(__file__).read_bytes()), "runs": {}}
    # Never run in-place from a caller's bin/, lib/ or PATH. Stage just verified
    # files under fixed names; even the launchers, loader and techmap are pinned.
    with tempfile.TemporaryDirectory(dir=root) as staging:
        suite = Path(staging)
        for name, raw in tools.items():
            p = suite / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
            p.chmod(0o500)
        # Yosys looks next to the loader, not the launcher, for its ABC helper.
        (suite / "lib/yosys-abc").symlink_to("../bin/yosys-abc")
        for key, recipe in spec["cases"].items():
            directory = root / key
            (directory / "tmp").mkdir(parents=True)
            for name, raw in src.items():
                (directory / name).write_bytes(raw)
            for name, lines in recipe["files"].items():
                (directory / name).write_text("\n".join(lines) + "\n")
            records = report["runs"][key] = {}
            for job in roster(key):
                rc, raw, elapsed = execute(directory, suite / "bin/yosys", job, end)
                verdict = grade(directory, key, recipe, job, rc, raw)
                records[job] = {"exit": rc, "seconds": elapsed, "log_sha256": sha(raw),
                                "verdict": verdict}
                print(key, job, verdict, flush=True)
    require(time.monotonic() < end, "suite timeout")
    (root / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print("PASS: frozen local digital replay only")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--suite", type=Path, required=True)
    parser.add_argument("--liberty", type=Path, required=True)
    parser.add_argument("--run-in", type=Path, help="opt in to replay; existing scratch parent")
    args = parser.parse_args()
    spec, tools, src = preflight(args.suite, args.liberty)
    if args.run_in is None:
        print("Input pins match; no tool started and no proof result.")
    else:
        replay(args.run_in, spec, tools, src)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"BLOCKED: {exc}")
