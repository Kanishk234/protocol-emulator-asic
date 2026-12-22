"""Run phase-two cocotb rows in separate directories/process environments."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
CAD = ROOT.parent / "cad"
DRIVER = ROOT / "test_internal/chip/windows/native.py"


def run(args, name):
    out = ROOT / "runs/phase2" / args.label / name
    out.mkdir(parents=True)
    env = dict(os.environ, LATENCY2=name, TRIPWIRE_ROOT=str(ROOT),
               TRIPWIRE_CAD=str(CAD), TRIPWIRE_BUILD="obj_phase2")
    files = sorted((ROOT/"src").glob("*.v")) + sorted((ROOT/"src").glob("*.vh"))
    files += sorted((ROOT/"tools/host").glob("*.py"))
    files += sorted((ROOT/"macro/RM_IHPSG13_1P_512x16_c2_bm_bist").glob("*.v"))
    files += [ROOT/"test_internal/chip"/f for f in
              ("test_latency_phase2.py", "latency_phase2_score.py", "latency_active.py",
               "phase2_batch.py", "test_uart_ring_service.py", "chiplib.py", "tb_chip.v",
               "Makefile", "windows/native.py", "windows/entry.cpp")]
    files += [ROOT/f for f in ("tools/tripwire_spec.py", "spec/tripwire.yaml",
               "programs/uart_rolling_capture.trw", "tools/protomodels/uart.py")]
    def source_hashes():
        return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in files}
    meta = {"run": name, "sim": args.sim, "seed": 4194304,
            "source_sha256": source_hashes()}
    (out/"meta.json").write_text(json.dumps(meta,indent=2))
    with (out/"run.log").open("w") as log:
        result = subprocess.run([sys.executable, str(DRIVER), args.sim,
                                 "test_latency_phase2"], cwd=out, env=env,
                                stdout=log, stderr=subprocess.STDOUT)
    meta["source_sha256_after"] = source_hashes()
    meta["source_unchanged_during_run"] = (meta["source_sha256"] == meta["source_sha256_after"])
    (out/"meta.json").write_text(json.dumps(meta,indent=2))
    if not meta["source_unchanged_during_run"]:
        raise RuntimeError(f"run inputs changed: {name}")
    target = out if args.sim == "verilator" else out/"sim_chip"
    ledger = target/"ledger.json"
    print(f"{name} rc={result.returncode} ledger={ledger.is_file()}", flush=True)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sim", choices=("icarus", "verilator"))
    parser.add_argument("label")
    parser.add_argument("workers", type=int)
    parser.add_argument("names", nargs="+")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = list(pool.map(lambda name: run(args, name), args.names))
    return int(any(results))


if __name__ == "__main__":
    sys.exit(main())
