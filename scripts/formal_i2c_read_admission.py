#!/usr/bin/env python3
"""Check the native second-read handoff with the continuation waveform."""
import argparse
import json
import os
import shutil

from formal_channels import ROOT, sha
from formal_i2c_native_inputs import check_direct_graph, context_inputs
from formal_i2c_next_read_command import prepare as next_command
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

BOUNDARY = """
    reg admission_checked=0;
    reg entry_requested=0;
    always @(posedge clk) begin
        admission_checked <= second_command_done;
        // The marker trails a sticky command acceptance. An invented marker
        // before acceptance can suppress one native SRAM service clock.
        if(admission_checked) assert(second_command_done);
        if(!active || !controller_done) entry_requested <= 0;
        else if(running && memory_en) begin
            assert(!memory_we);
            if(!entry_requested) assert(memory_addr==2);
            entry_requested <= 1;
        end
        if(active && second_command_done && !admission_checked) begin
            assert(raw_scl && !raw_sda && !target_low && !target_oe);
            assert(guard_level && guard_oe && !guard_take);
            assert(native_oe && observed_frame==0 && observed_tx==30'h08700ff0);
            assert(lane_state==6 && available==0);
            assert(memory_debug_regs==64'h000000ff00ff0001);
            // SRAM rotation and TX admission are separate. Record whether
            // the entry read has occurred instead of fixing their order.
            assert(running && !memory_we);
            assert(memory_debug_state==7 && memory_debug_flags==8);
            // L1 owns slot 1. The entry read can be issuing, returning,
            // or already pointing at the compiled routine's first opcode.
            assert(memory_en==(tnow[1:0]==1));
            assert(entry_requested==(tnow[1:0]!=1));
            case(tnow[1:0])
                1: assert(memory_debug_rpc==304 && memory_pipeline==4 && memory_addr==2);
                2: assert(memory_debug_rpc==304 && memory_pipeline==2 && memory_data==299);
                3, 0: assert(memory_debug_rpc==299 && memory_pipeline==0);
            endcase
        end
    end
"""


def prepare(folder):
    image, _ = next_command(folder)
    source = folder / "service.sv"
    text = source.read_text()
    text = replace_once(
        text, "wire running=active && !second_command_done && (!done || is_read);",
        "wire running=active && !admission_checked && (!done || is_read);",
    )
    text = replace_once(
        text, "wire raw_scl=phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;",
        "wire raw_scl=second_command_done || (phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10);",
    )
    text = replace_once(
        text, "wire [5:0] limit=phase==1 ? 6'd39 :",
        "wire [5:0] limit=phase==9 ? 6'd12 : phase==1 ? 6'd39 :",
    )
    text = replace_once(
        text, "else if(first_controller_running) begin\n            if(age<limit)",
        "else if(active && !second_command_done) begin\n            if(age<limit)",
    )
    source.write_text(replace_once(text, "endmodule", BOUNDARY + "\nendmodule"))
    return image


def main(prepare_only=False):
    out = ROOT / "build/formal_i2c_read_admission"
    out.mkdir(parents=True, exist_ok=True)
    result = out / "result.json"
    result.unlink(missing_ok=True)
    parent_path = "docs/reports/phase4_i2c_cold_interface.json"
    parent = json.loads((ROOT / parent_path).read_text())
    context = context_inputs(parent)
    paths = set(parent["source_sha256"]) | set(context["bound_input_paths"]) | {
        parent_path, ".github/workflows/i2c-read-admission.yaml",
        "scripts/formal_i2c_read_admission.py", "scripts/formal_i2c_next_read_command.py",
        "scripts/formal_i2c_native_controller.py", "scripts/formal_i2c_controller_response.py",
        "scripts/formal_i2c_first_ack.py", "scripts/formal_task_checkpoint.py",
        "scripts/formal_task_runtime.py",
    }
    hashes = {path: sha(ROOT / path) for path in sorted(paths)}
    native = out / "native"
    image = prepare(native)
    check_direct_graph(native, context)
    inputs = dict(
        ci_run=os.environ.get("GITHUB_RUN_ID"), source_revision=os.environ.get("GITHUB_SHA"),
        source_sha256=hashes, source_context=context, accepted=False,
    )
    (out / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n")
    if prepare_only:
        print("Prepared native second-read admission graph without running a solver")
        return
    fixed = out / "fixed"
    shutil.copytree(native, fixed, dirs_exist_ok=True)
    source = fixed / "service.sv"
    source.write_text(replace_once(
        source.read_text(), "(* anyconst *) reg [7:0] address;",
        f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1] | 1};",
    ))
    cover = run_checkpoint(
        "proof.sby", fixed, "reachable", out / "reachable", "PASS", "smtbmc z3",
        timeout_seconds=900,
    )
    diagnostic_source = out / "diagnostic-source"
    shutil.copytree(fixed, diagnostic_source, dirs_exist_ok=True)
    config = diagnostic_source / "proof.sby"
    bounded = replace_once(config.read_text(), "proof: mode prove\nproof: depth 32",
                           "proof: mode bmc\nproof: depth 260")
    config.write_text(replace_once(bounded, "proof: read -formal -sv -I.",
                                   "proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I."))
    diagnostic = run_checkpoint(
        "proof.sby", diagnostic_source, "safety", out / "diagnostic", "PASS", "smtbmc z3",
        timeout_seconds=900,
    )
    safety = run_checkpoint(
        "proof.sby", native, "safety", out / "safety", "PASS", "smtbmc z3",
        timeout_seconds=1800, require_induction=True,
    )
    if hashes != {path: sha(ROOT / path) for path in hashes}:
        raise ValueError("Read admission inputs changed")
    result.write_text(json.dumps(dict(
        **inputs, cover=cover, diagnostic=diagnostic, safety=safety, phase4_gate_complete=False,
        scope="Cold second-read entry state only. Independent acceptance is required.",
    ), indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true")
    main(parser.parse_args().prepare_only)
