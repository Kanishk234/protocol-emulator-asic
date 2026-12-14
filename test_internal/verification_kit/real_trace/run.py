"""Run the channel-only fabric workload in fresh isolated directories."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from importlib.metadata import version

from fabric_workload import HERE, grade, simulate

PIN = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
GOLDEN = "3b8d69201efd437e4d4cf78f4f50ab2dc8fd85f1f6eaeb9c49e3e596cad7b346"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def invoke(repo, out):
    if out.is_relative_to(repo):
        raise ValueError("run outputs must be outside the TRIPWIRE checkout")
    if sys.flags.optimize or os.environ.get("PYTHONOPTIMIZE") or version("cocotb") != "2.0.1":
        raise ValueError("require cocotb 2.0.1 with Python assertions enabled")
    out.mkdir(parents=True, exist_ok=False)
    src = repo / "src"
    ch = repo / "test_internal/chan"
    sources = [src / name for name in ["trw_chan_prod.v", "trw_chan_port.v", "trw_fabric.v"]] + [ch / "tb_chan.v"]
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()

    def inputs():
        if git("rev-parse", "HEAD") != PIN or git("status", "--porcelain"):
            raise ValueError("checkout is not clean pinned team main")
        if sha(HERE / "oracle.json") != GOLDEN:
            raise ValueError("frozen event ledger differs")
        return {str(p.relative_to(HERE.parent)): sha(p) for p in
                [HERE / name for name in ("run.py", "oracle.json", "fabric_workload.py", "observe_native.py")]
                + [HERE.parent / "metrics/trace_metrics.py"]}

    checks = inputs()
    sys.path.insert(0, str(repo / "tools"))
    expected = simulate()
    receipt = dict(revision=PIN, tree=git("rev-parse", "HEAD^{tree}"), inputs=checks,
                   python=platform.python_version(), cocotb=version("cocotb"),
                   scope="Isolated HOST_IN producer, two subscribers, six 10-cycle directed cases. Not full-chip coverage.",
                   tools={}, lanes={})
    for backend in ["tripsim", "icarus", "verilator"]:
        folder = out / backend
        folder.mkdir()
        if backend == "tripsim":
            (folder / "samples.json").write_text(json.dumps(expected, indent=2)+"\n")
        else:
            env = os.environ.copy()
            for name in ["COCOTB_TEST_FILTER","COCOTB_TESTCASE","TESTCASE","MODULE","VERILATOR_ROOT"]:
                env.pop(name,None)
            env.update(PATH=str(Path(sys.executable).parent)+os.pathsep+env["PATH"],
                       PYTHONPATH=os.pathsep.join(map(str,[HERE, ch, repo / "tools"])),
                       PYTHONDONTWRITEBYTECODE="1", COCOTB_RANDOM_SEED="4194304")
            tool = ["iverilog", "-V"] if backend == "icarus" else ["verilator", "--version"]
            bindir = env.get("ICARUS_BIN_DIR" if backend == "icarus" else "VERILATOR_BIN_DIR")
            tool[0] = str(Path(bindir)/tool[0]) if bindir else shutil.which(tool[0],path=env["PATH"])
            receipt["tools"][backend] = subprocess.check_output(tool, env=env, text=True, stderr=subprocess.STDOUT).splitlines()[0]
            args = ["make", "-f", str(ch / "Makefile"), "SIM="+backend, "SRC_DIR="+str(src),
                    "VERILOG_SOURCES="+" ".join(map(str,sources)), "COCOTB_TEST_MODULES=observe_native",
                    "COCOTB_RESULTS_FILE="+str(folder/"results.xml"), "SIM_BUILD="+str(folder/"build")]
            with (folder / "run.log").open("w") as log:
                rc = subprocess.run(["timeout","--kill-after=10s","300s",*args],cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT).returncode
            (folder/"exit").write_text(f"{rc}\n")
            if rc:
                raise RuntimeError(f"{backend} failed with {rc}; see run.log")
            items = list(ET.parse(folder/"results.xml").getroot().iter("testcase"))
            if len(items)!=1 or items[0].get("name")!="observe_drained_routes" or any(items[0].find(k) is not None for k in ("error","failure","skipped")):
                raise ValueError("invalid JUnit case")
            runtime = json.loads((folder / "runtime.json").read_text())
            if runtime["cocotb"] != receipt["cocotb"] or not runtime["python"].startswith("3.11."):
                raise ValueError(f"unexpected runtime {runtime}")
            if backend not in runtime["simulator"].lower() or not float(items[0].get("sim_time_ns", 0)) > 0:
                raise ValueError(f"wrong simulator or empty run {runtime}")
            receipt["lanes"][backend] = dict(command=args, runtime=runtime)
        rows = json.loads((folder / "samples.json").read_text())
        graded = grade(rows)
        if rows != expected:
            raise ValueError(f"{backend} differs from tripsim at sampled edge(s)")
        if checks != inputs():
            raise ValueError("observer inputs changed")
        (folder / "graded.json").write_text(json.dumps(graded,indent=2)+"\n")
        h = {f.name: sha(f) for f in folder.iterdir() if f.is_file() and f.suffix in (".json",".xml",".log")}
        receipt["lanes"].setdefault(backend,{}).update(cases=len(graded), hashes=h)
        print(f"{backend}: {len(graded)} cases matched fixed ledger, edge observations matched model",flush=True)
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    invoke(args.repo.resolve(), args.out.resolve())
