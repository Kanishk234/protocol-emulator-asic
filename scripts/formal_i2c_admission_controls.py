"""Check sensitivity of the TX and SRAM assertions at cold read admission."""
import argparse
import json
import os
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

FAULTS = {
    "tx": ("observed_frame==0 && observed_tx==30'h08700ff0",
           "observed_frame==0 && observed_tx==30'h08700fe0"),
    "entry": ("if(!entry_requested) assert(memory_addr==2);",
              "if(!entry_requested) assert(memory_addr==3);"),
}


def main(prepare_only):
    out = ROOT / "build/formal_i2c_admission_controls"
    out.mkdir(parents=True, exist_ok=True)
    result = out / "result.json"
    result.unlink(missing_ok=True)
    # Generate the native graph without touching positive proof checkpoints.
    from formal_i2c_read_admission import prepare
    from formal_i2c_native_inputs import check_direct_graph, context_inputs
    native = out / "native"
    image = prepare(native)
    parent = ROOT / "docs/reports/phase4_i2c_cold_interface.json"
    check_direct_graph(native, context_inputs(json.loads(parent.read_text())))
    controls = {}
    for name, (before, after) in FAULTS.items():
        scratch = out / (name + "-source")
        shutil.copytree(native, scratch, dirs_exist_ok=True)
        source = scratch / "service.sv"
        text = replace_once(source.read_text(), "(* anyconst *) reg [7:0] address;",
                            f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1] | 1};")
        text = replace_once(text, before, after)
        source.write_text(text)
        line = text[:text.index(after)].count("\n") + 1
        config = scratch / "proof.sby"
        bounded = replace_once(config.read_text(), "proof: mode prove\nproof: depth 32",
                               "proof: mode bmc\nproof: depth 260")
        config.write_text(replace_once(bounded, "proof: read -formal -sv -I.",
                                       "proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I."))
        if prepare_only:
            print(name, line)
            continue
        record = run_checkpoint("proof.sby", scratch, "safety", out/name, "FAIL",
                                "smtbmc z3", timeout_seconds=900)
        log = (out / (name + ".log")).read_text()
        failures = re.findall(r"Assert failed in [^:]+: service\.sv:(\d+)\.", log)
        if failures != [str(line)] or log.count("Assert failed in ") != 1:
            raise ValueError(f"{name} expected only service.sv:{line}, got {failures}")
        controls[name] = dict(record=record, line=line, source_sha256=sha(source))
    if not prepare_only:
        result.write_text(json.dumps(dict(
            revision=os.environ.get("GITHUB_SHA"), run=os.environ.get("GITHUB_RUN_ID"),
            native_sha256=sha(native/"service.sv"), controls=controls,
            scope="Fixed address, depth 260, deliberately wrong expectations only.",
            phase4_gate_complete=False), indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true")
    main(parser.parse_args().prepare_only)
