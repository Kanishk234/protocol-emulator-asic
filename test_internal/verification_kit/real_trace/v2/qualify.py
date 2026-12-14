"""Re-run v1 unchanged, then qualify three raw traces with stricter v2 acceptance."""
import argparse
from pathlib import Path
import json
import os
import subprocess
import sys

from strict_grade import ROOT, load, grade
from run import PIN, sha

V2 = Path(__file__).resolve().parent


def verify(out, inputs):
    prior = load(out/"replay/receipt.json")
    if prior["revision"] != PIN or set(prior["lanes"]) != {"tripsim", "icarus", "verilator"}:
        raise ValueError("missing backend or wrong revision")
    if prior["python"] != "3.11.18" or prior["cocotb"] != "2.0.1":
        raise ValueError("driver runtime differs from qualified baseline")
    for name, digest in prior["inputs"].items():
        if sha(ROOT.parent/name) != digest:
            raise ValueError(f"upstream input drift: {name}")
    hashes = set()
    for name, lane in prior["lanes"].items():
        folder = out/"replay"/name
        if name != "tripsim":
            runtime = load(folder/"runtime.json")
            if (runtime != lane["runtime"] or runtime["python"] != prior["python"]
                    or runtime["cocotb"] != prior["cocotb"]
                    or runtime["simulator_version"] != {"icarus": "12.0 (stable)", "verilator": "5.049 devel"}[name]):
                raise ValueError(f"embedded runtime mismatch: {name}")
        for file, digest in lane["hashes"].items():
            if sha(folder/file) != digest:
                raise ValueError(f"changed evidence: {name}/{file}")
        judged = grade(load(folder/"samples.json"))
        rendered = (json.dumps(judged, indent=2)+"\n").encode()
        if lane["cases"] != len(judged) or (folder/"graded.json").read_bytes() != rendered:
            raise ValueError(f"grade disagreement: {name}")
        hashes.add((sha(folder/"samples.json"), sha(folder/"graded.json")))
    if len(hashes) != 1:
        raise ValueError("backends differ")
    if inputs != tool_hashes():
        raise ValueError("v2 observer changed during run")
    samples, graded = hashes.pop()
    return dict(schema="tripwire.fabric.strict-replay.v2", revision=PIN, tree=prior["tree"],
                strict_inputs=inputs, replay_sha256=sha(out/"replay/receipt.json"),
                checked=sorted(prior["lanes"]), cases_per_backend=6,
                common_samples_sha256=samples, common_grade_sha256=graded, scope=prior["scope"])


def tool_hashes():
    return {n: sha(V2/n) for n in ("qualify.py", "strict_grade.py")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    d, repo = a.out.resolve(), a.repo.resolve()
    if d.is_relative_to(repo):
        raise ValueError("output must be separate from source")
    d.mkdir(parents=True, exist_ok=False)
    before = tool_hashes()
    subprocess.run([sys.executable, "-B", str(ROOT/"run.py"), "--repo", str(repo), "--out", str(d/"replay")],
                   check=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    receipt = verify(d, before)
    (d/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print("Strict v2 qualified all three lanes.")
