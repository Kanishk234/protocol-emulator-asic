"""Rebuild cold admission sources and review the three completed SBY tasks."""
import json
from pathlib import Path
import sys
import tempfile

from phase4_i2c_next_read_command import (
    ROOT, frames, native_frames, mux_frames, reply_frames, validate, validate_native,
    validate_mux, validate_reply,
)
sys.path.insert(0, str(ROOT / "scripts"))
from formal_channels import sha
from formal_i2c_read_admission import prepare, replace_once
from formal_task_checkpoint import dump_config, recover


def review(folder, run):
    result = json.loads((folder/"result.json").read_text())
    if result["ci_run"] != run or not run.isdecimal():
        raise ValueError("Wrong admission run")
    for name, digest in result["source_sha256"].items():
        if sha(ROOT/name) != digest:
            raise ValueError("Changed admission source " + name)
    stages = {}
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as temp:
        graph = Path(temp)/"native"
        image = prepare(graph)
        source = graph/"service.sv"
        for task, label, key in [("safety", "safety", "safety"),
                                 ("reachable", "reachable", "cover"),
                                 ("safety", "diagnostic", "diagnostic")]:
            if label == "reachable":
                source.write_text(replace_once(
                    source.read_text(), "(* anyconst *) reg [7:0] address;",
                    f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1] | 1};"))
            if label == "diagnostic":
                config = graph/"proof.sby"
                bounded = replace_once(config.read_text(), "proof: mode prove\nproof: depth 32",
                                       "proof: mode bmc\nproof: depth 260")
                config.write_text(replace_once(bounded, "proof: read -formal -sv -I.",
                                               "proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I."))
            cfg = dump_config("proof.sby", graph, task)
            record = recover(cfg, graph, folder/label, "PASS", "smtbmc z3", label == "safety")
            fields = ["log_sha256", "status_sha256", "task_config_sha256",
                      "witnesses_sha256", "generated_inputs_sha256"]
            if any(record[k] != result[key][k] for k in fields):
                raise ValueError("Mismatched evidence for " + label)
            stages[label] = {k: record[k] for k in fields[:-1]}
            stages[label]["service_sha256"] = sha(source)
    witness, = stages["reachable"]["witnesses_sha256"]
    path = folder/"reachable"/witness
    wire = frames(path)
    return dict(run=run, revision=result["source_revision"], result_sha256=sha(folder/"result.json"),
                stages=stages, wire=validate(wire), native=validate_native(wire, native_frames(path)),
                mux=validate_mux(mux_frames(path)), reply=validate_reply(reply_frames(path)),
                scope="Cold second command admission only. Controls reviewed separately.",
                phase4_gate_complete=False)


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1]), sys.argv[2]), indent=2))
