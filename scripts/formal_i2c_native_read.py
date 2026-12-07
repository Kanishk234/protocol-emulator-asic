#!/usr/bin/env python3
"""Research: replace cold L1 reduction with actual compiled lane and SRAM reads.

No acceptance until complete safety, native covers and semantic controls exist.
"""
import json
from formal_channels import ROOT,sha
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_first_ack import generate
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def prepare(folder):
    image,report=owners(folder)
    original=folder.parent/'actual-l1-template';generate(original)
    native=(original/'service.sv').read_text()
    a=native.index('    function [15:0] initial_word;');b=native.index('    reg prior_running=0;',a)
    actual=native[a:b]
    actual=replace_once(actual,'.dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend(),.dbg_rpc(),.dbg_rir_valid(),.dbg_rir(),.dbg_rz(),',
        '.dbg_regs(memory_debug_regs),.dbg_state(memory_debug_state),.dbg_flags(memory_debug_flags),.dbg_pend(memory_debug_pending),.dbg_rpc(memory_debug_rpc),.dbg_rir_valid(memory_debug_rir_valid),.dbg_rir(),.dbg_rz(),')
    actual=replace_once(actual,'.formal_action(),.formal_pipeline(),.formal_operand(),.formal_tag()',
        '.formal_action(),.formal_pipeline(memory_pipeline),.formal_operand(memory_operand),.formal_tag()')
    text=(folder/'service.sv').read_text()
    a=text.index('    // Cold native-L1 interface theorem:');b=text.index('    reg prior_memory_release=0',a)
    text=text[:a]+'''    // Actual native L1 and one-clock compiled SRAM reads. These ghosts track
    // its prefix history without supplying any command or response output.
    reg [1:0] memory_stage=0;
    reg response_due=0,first_reply_published=0,first_cache_consumed=0;
    wire memory_free=!memory_valid[0] || released[6];
    wire first_reply=memory_load[0] && !first_reply_published;
    wire [63:0] memory_debug_regs;
    wire [3:0] memory_debug_state,memory_debug_flags;
    wire [2:0] memory_debug_pending;
    wire [8:0] memory_debug_rpc;
    wire memory_debug_rir_valid;
    wire [7:0] memory_pipeline;
    wire [15:0] memory_operand;
    always @(posedge clk) if(active) begin
        assert(!memory_valid[1] && !memory_seq[1] && !memory_load[1]);
        assert(memory_debug_regs[31:16]==16'hff);
        assert(memory_debug_regs[63:48]==0);
        assert(memory_debug_regs[47:32]==0 || memory_debug_regs[47:32]==16'hff);
        assert(memory_debug_regs[15:0]<=1);
        assert(memory_debug_rpc==0 || (memory_debug_rpc>=299 && memory_debug_rpc<=304));
        assert(!memory_debug_rir_valid);
        if(memory_pipeline[6] && !memory_pipeline[5])
            assert(memory_operand==16'h0841 || memory_operand==16'h88ff ||
                   memory_operand==16'h1802 || memory_operand==16'hc420 || memory_operand==16'hf100);
        if(memory_pipeline[5]) assert(memory_operand==16'h00ff);
        if(memory_stage==2) begin
            if(address[0]) assert(memory_debug_state==6 || memory_debug_state==7);
            else begin
                assert(memory_debug_state==2 && memory_debug_flags==0);
                assert(memory_debug_regs==64'h0000000000ff0000);
                assert(memory_pipeline[6:0]==0);
            end
        end
    end
    always @(posedge clk) if(active && memory_stage<2) begin
        // Before the first direction there is no CALL or data operation.
        // These constrain induction history by proved native assertions,
        // never by assumptions or by supplying boundary outputs.
        assert(memory_debug_state=={2'd0,memory_stage});
        assert(memory_debug_regs==64'h0000000000ff0000);
        assert(memory_debug_flags==0 && memory_debug_pending==0);
        assert(memory_debug_rpc==0 && !memory_debug_rir_valid);
        assert(memory_pipeline[6:0]==0);
        assert(!memory_en && !memory_we);
    end
'''+actual+text[b:]
    (folder/'service.sv').write_text(text)
    return image,report


def main():
    out=ROOT/'build/formal_i2c_native_read';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_read_pad_owners.json').read_text())
    for name,digest in parent['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed accepted owner dependency')
    inputs=set(parent['source_sha256'])|{'scripts/formal_i2c_native_read.py','docs/reports/phase4_i2c_read_pad_owners.json'}
    stamp={name:sha(ROOT/name) for name in sorted(inputs)}
    folder=out/'native';prepare(folder)
    safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    if stamp!={name:sha(ROOT/name) for name in stamp}:raise ValueError('Changed native read inputs')
    (out/'safety_diagnostic.json').write_text(json.dumps(dict(source_sha256=stamp,safety=safety,accepted=False,
        scope='Actual L1 and compiled read-only SRAM through initial FF-byte endpoint; pending covers/controls and independent acceptance.'),indent=2)+'\n')


if __name__=='__main__':main()
