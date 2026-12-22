#!/usr/bin/env python3
"""Check the compound v1 word-bus decoder and negative controls with Yosys SAT.

The SPI word-address and request nets are cutpoints. Padding to absent
units, status, SRAM requests/data, grants and read-only behavior are
proved at this interface for arbitrary inputs, two sequential cycles.
The serial observation timing is separately checked by native SPI tests.
"""
import argparse
from hashlib import sha256
from pathlib import Path
import json
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=False)
    host = root / "src/trw_host.v"
    props = root / "formal/props/host_compound.vh"
    text = host.read_text()
    assert text.count("endmodule") == 1
    original = text.replace("endmodule", props.read_text() + "endmodule")
    inputs = [host, props, root/"src/trw_spi.v", root/"src/trw_defs.vh"]
    for path in inputs[2:]:
        shutil.copy2(path, output/path.name)
    controls = [
        ("native4", original, 4, True),
        ("native6", original, 6, True),
        ("wrong_ready", original.replace("= hin_free;\n    end", "= !hin_free;\n    end"), 4, False),
        ("footer_memory", original.replace("comp_hit && !comp_footer", "comp_hit"), 4, False),
    ]
    summary = {"scope": "SPI word-bus cutpoints, 2-cycle SAT", "inputs": {
        str(path.relative_to(root).as_posix()): sha256(path.read_bytes()).hexdigest() for path in inputs},
        "runs": []}
    for name, source, units, good in controls:
        if not good:
            assert source != original
        path = output/f"{name}.v"
        path.write_bytes(source.encode())
        command = (
            f"read_verilog -formal -sv -I. trw_spi.v {name}.v; "
            f"chparam -set NU {units} trw_host; prep -top trw_host -flatten; "
            "cutpoint w:ra w:wa w:wr w:rd_req w:rd_ack w:rd_done; "
            "opt_clean; async2sync; chformal -lower; "
            "sat -seq 2 -set-def-inputs -set-def-formal -set-init-def -prove-asserts -show-public"
        )
        result = subprocess.run(["yosys", "-QT", "-p", command], cwd=output,
                                capture_output=True, text=True, check=False)
        log = output/f"{name}.log"
        log.write_bytes((result.stdout + result.stderr).encode())
        expected = "no model found: SUCCESS!" if good else "model found: FAIL!"
        if result.returncode != 0 or expected not in result.stdout:
            raise RuntimeError(f"{name}: expected {expected}; see {log}")
        summary["runs"].append({"name": name, "units": units, "expected": expected,
                                "sha256": sha256(log.read_bytes()).hexdigest()})
        print(f"{name}: {expected}")
    (output/"summary.json").write_bytes((json.dumps(summary, indent=2)+"\n").encode())


if __name__ == "__main__":
    main()
