#!/usr/bin/env python3
"""Opt-in directed I²C first-response simulation only. Emit JSON on success."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit("Run with python -IB, without -O")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fixture import IMAGE, MANIFEST_SHA, PIN, SERVICE, generate
from monitor import check

FILES = """trw_pins.v trw_sync.v trw_pin_io.v trw_pin_unit.v trw_pin_tx.v trw_pin_rx.v
trw_pin_bs.v trw_chan_prod.v trw_defs.vh trw_assert.vh trw_lane.v trw_alu.v
trw_fabric.v trw_chan_port.v service.sv bench.sv""".split()


def launch(cmd, folder, limit):
    result = subprocess.run(
        cmd,
        cwd=folder,
        env={**os.environ, "TMPDIR": str(folder)},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=limit,
        text=True,
    )
    if result.returncode:
        raise RuntimeError(
            f"{Path(cmd[0]).name} exit {result.returncode}: {result.stdout[-600:]}"
        )
    return result.stdout


def simulate(args, root):
    run, rom = generate(args.repo.resolve(), root)
    ivl = shutil.which("iverilog")
    vvp = shutil.which("vvp")
    if not ivl or not vvp:
        raise RuntimeError("Icarus 12.0 required")
    cc = [str(Path(ivl).resolve())]
    vm = [str(Path(vvp).resolve())]
    if args.ivl_dir:
        cc += ["-B" + str(args.ivl_dir.resolve())]
        vm += ["-M" + str(args.ivl_dir.resolve())]
    versions = [launch(cmd + ["-V"], run, 5).splitlines()[0] for cmd in [cc, vm]]
    if not all("version 12.0 " in v for v in versions):
        raise RuntimeError(f"unqualified simulator: {versions}")
    records = []
    base = {}
    for mode, label in enumerate(["clean", "bit", "lost_take"]):
        warnings = launch(
            cc
            + [
                "-g2012",
                "-DFORMAL",
                "-DTRW_FIRST_ADDRESS_WITNESS",
                "-s",
                "bench",
                f"-Pbench.F={mode}",
                "-o",
                "sim",
                *FILES,
            ],
            run,
            15,
        )
        for row in warnings.splitlines():
            if not row.startswith(("service.sv:232:", "service.sv:596:")) or not (
                "Port 23 (host_sel) of trw_lane expects 3 bits, got 4." in row
                or "Pruning 1 high bits of the expression." in row
            ):
                raise RuntimeError(f"unexpected compile diagnostic: {row}")
        for i in range(4):
            text = launch(vm + ["./sim", f"+case={i}"], run, 5)
            try:
                rows, errors = check(text, i, mode, rom, base.get(i))
            except (AssertionError, IndexError, TypeError, ValueError) as exc:
                raise RuntimeError(
                    f"unexpected result: case={i}, input={label}"
                ) from exc
            if not mode:
                base[i] = rows
            records.append(
                dict(
                    fixture=label,
                    nack=bool(i & 1),
                    high=4 + (i >> 1),
                    observations=len(rows),
                    rejected_by=errors,
                    trace_sha256=hashlib.sha256(text.encode()).hexdigest(),
                )
            )
    # Catch even otherwise ungraded byte drift across the fixed directed matrix.
    replay = hashlib.sha256(
        "".join(x["trace_sha256"] for x in records).encode()
    ).hexdigest()
    if replay != "9cea282dc19919a05c08acf013ae4bfa6819ff66e7d2d30607731fb900f20bb1":
        raise ValueError("directed traces differ from reviewed replay")
    return dict(
        replay_sha256=replay,
        scope="directed-only native first I1 take through +12",
        source_pin=PIN,
        manifest_sha256=MANIFEST_SHA,
        image_sha256=IMAGE,
        harness_sha256=SERVICE,
        tools=versions,
        clean_passes=sum(not row["rejected_by"] for row in records),
        expected_rejections=sum(bool(row["rejected_by"]) for row in records),
        records=records,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument(
        "--ivl-dir",
        type=Path,
        help="Trusted Icarus backend directory for relocatable installs",
    )
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="i2c-l1-") as temp:
        result = simulate(args, Path(temp))
    print(json.dumps(result, indent=2, sort_keys=True))
