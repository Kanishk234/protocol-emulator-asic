"""Explicit dual-simulator experiment. Not discovered by the normal unit suite."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

from fixture import derive
from grade import validate
import oracle as O
from oracle import require as must

HERE = Path(__file__).resolve().parent
ORACLE = "4d5d4c3fbdecbd9f950654f49506a83b21e0dabcadb90d38c30bbd7342c7c9b0"
HARNESS = "2e5c9389fb94defa98e314195a008705527f6c5b48ee8ee07395ffba747f2a8f"
RTL = "pin_cfg pin_io pin_tx pin_rx pin_bs pin_unit chan_prod chan_port".split()
TOOLS = {"icarus": ("iverilog", "vvp"), "verilator": ("verilator",)}
FILES = ["exit", "command.json", "tools.json", "run.log", "results.xml", "tb_pin.fst",
         *(f"case_{name}.json" for name in O.CASES)]


def digest(path):
    must(path.is_file() and path.absolute() == path.resolve(), "missing or linked file")
    must(0 < path.stat().st_size <= 64 * 1024 * 1024, "artifact size")
    return sha256(path.read_bytes()).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def plain(path):
    must(re.fullmatch(r"[a-zA-Z0-9_+./-]+", str(path)), "use simple paths without whitespace")
    return str(path)


def inputs(repo):
    def git(*argv):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-C", str(repo), *argv],
            env={"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull},
            text=True, timeout=20).strip()

    must(git("rev-parse", "HEAD", "HEAD^{tree}").splitlines() == [O.PIN, O.TREE], "revision")
    must(git("rev-parse", "--show-toplevel") == str(repo), "source root")
    must(not git("status", "--porcelain", "--ignored", "--untracked-files=all"),
         "use a clean checkout (including ignored files)")
    scripts = {name: digest(HERE / name)
               for name in ["oracle.py", "observe.py", "fixture.py", "grade.py", "run.py"]}
    must(scripts["oracle.py"] == ORACLE, "frozen oracle")
    files = [f"src/trw_{name}.v" for name in RTL] + [
        "src/trw_defs.vh", "src/trw_assert.vh", "test_internal/pin/Makefile",
        "test_internal/pin/pinlib.py", "test_internal/pin/tb_pin.v",
        "tools/protomodels/uart.py", "tools/tripwire_spec.py", "scripts/ci/promoted_rtl.vlt"]
    actual = {name: digest(repo / name) for name in files}
    hashes = git("hash-object", "--no-filters", *files).splitlines()
    must(hashes == git("rev-parse", *("HEAD:" + name for name in files)).splitlines(), "source drift")
    return dict(revision=O.PIN, tree=O.TREE, kit=scripts, design=actual, harness=HARNESS,
                profile="uart_recovery.v1", seed=O.SEED, parameters={"FULL": 1, "FRAC": 8})


def acquire(repo, out, sim, bindir):
    folder = out / sim
    folder.mkdir()
    pin = repo / "test_internal/pin"
    venv = Path(sys.executable).parent
    if not bindir:
        tool = shutil.which(TOOLS[sim][0])
        must(tool, f"missing {TOOLS[sim][0]}")
        bindir = Path(tool).parent
    bindir = bindir.resolve()
    env = dict(PATH=os.pathsep.join([plain(venv), plain(bindir), os.defpath]),
               PYTHONPATH=os.pathsep.join(map(str, [HERE, pin, repo / "tools"])),
               PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", LANG="C.UTF-8",
               HOME=str(out / "home"), TMPDIR=str(out / "tmp"), COCOTB_RANDOM_SEED=str(O.SEED))
    env[sim.upper() + "_BIN_DIR"] = str(bindir)
    tools = {name: bindir / name for name in TOOLS[sim]}
    tools.update(python=Path(sys.executable), config=venv / "cocotb-config",
                 make=Path(shutil.which("make", path=env["PATH"])))
    versions = {name: digest(path.resolve()) for name, path in tools.items()}
    got = subprocess.check_output([str(tools["config"]), "--version"], env=env,
                                  cwd=folder, timeout=10, text=True).strip()
    must(got == "2.0.1", "cocotb-config mismatch")
    (folder / "tools.json").write_bytes(encode(versions))
    sources = [repo / f"src/trw_{n}.v" for n in RTL] + [out / "tb_pin.v"]
    cmd = ["make", "-j1", "-f", str(pin / "Makefile"), f"SRC_DIR={repo / 'src'}",
           f"CURDIR={pin}", "FULL=1", "FRAC=8", f"SIM={sim}",
           "VERILOG_SOURCES=" + " ".join(map(str, sources)), f"SIM_BUILD={folder / 'build'}",
           f"COCOTB_RESULTS_FILE={folder / 'results.xml'}", "COCOTB_TEST_MODULES=observe"]
    if sim == "verilator":
        cmd += ["EXTRA_ARGS=--timing -Wno-fatal", "VERILATOR_TRACE=1"]
    (folder / "command.json").write_bytes(encode(cmd))
    print(f"{sim}: acquiring four UART cases", flush=True)
    with (folder / "run.log").open("xb") as log:
        result = subprocess.run(["timeout", "--kill-after=5s", "130s", *cmd],
                                cwd=folder, env=env, stdout=log, stderr=subprocess.STDOUT)
    (folder / "exit").write_text(f"{result.returncode}\n")
    must(not result.returncode, f"{sim} exited {result.returncode}; see private run.log")


def audit(repo, out, plan):
    must(digest(out / "tb_pin.v") == HARNESS, "fixture")
    must((out / "plan.json").read_bytes() == encode(plan), "plan")
    hashes = {f"{sim}/{f}": digest(out / sim / f) for sim in TOOLS for f in FILES}
    result = validate(out)
    must(inputs(repo) == plan, "source changed")
    return encode(dict(plan=plan, artifacts=hashes, results=result))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--icarus-bin", type=Path)
    parser.add_argument("--verilator-bin", type=Path)
    parser.add_argument("--replay-sha256", help="Re-grade privately retained results only")
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    must(not sys.flags.optimize and sys.platform == "linux", "require Linux and enabled assertions")
    for path in (repo, out, HERE):
        plain(path)
    must(not out.is_relative_to(repo) and not out.is_relative_to(HERE.parents[2]),
         "output must be outside both checkouts")
    plan = inputs(repo)
    receipt = out / "receipt.json"
    if args.replay_sha256 is not None:
        must(digest(receipt) == args.replay_sha256, "receipt pin")
        must(audit(repo, out, plan) == receipt.read_bytes(), "replay differs")
    else:
        must(platform.python_version() == "3.11.18", "require Python 3.11.18 for acquisition")
        os.umask(0o077)
        out.mkdir(exist_ok=False)
        (out / "home").mkdir()
        (out / "tmp").mkdir()
        (out / "tb_pin.v").write_bytes(derive(repo / "test_internal/pin/tb_pin.v"))
        must(digest(out / "tb_pin.v") == HARNESS, "derived testbench")
        (out / "plan.json").write_bytes(encode(plan))
        for sim in TOOLS:
            acquire(repo, out, sim, getattr(args, sim + "_bin"))
            must(inputs(repo) == plan, "source changed")
        receipt.write_bytes(audit(repo, out, plan))
    print("UART component check: 4 cases per backend; 9600 paired samples; 12 controls rejected")
    print("receipt SHA-256:", digest(receipt))


if __name__ == "__main__":
    main()
