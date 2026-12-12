#!/usr/bin/env python3
"""Research: real compiled L1/SRAM behind the complete controller-wire prefix."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_controller_response import prepare as controller
from formal_i2c_first_ack import generate
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


ENDPOINT='''
    always @(posedge clk) if(active) begin
        assert(!memory_valid[1] && !memory_seq[1] && !memory_load[1]);
        // This compiled cold-read prefix has no flag writers or O1 output.
        // Retain that history over arbitrarily long read-wire pauses.
        assert(memory_debug_flags[2:0]==0 && memory_debug_pending==0);
        assert(!memory_pipeline[4]);
        // The initial address reply has executed once publication is seen;
        // its O0 reservation cannot persist until the controller response.
        if(first_reply_published && !controller_done) assert(!memory_pipeline[3]);
        // Once CTRL/direction have been consumed, their native I1 sequence
        // acknowledgement stays zero until the later controller response.
        // The earlier ACK checker stops before the long data-wire interval.
        assert(!available[2]);
        if(memory_stage==2 && !controller_done) begin
            assert(!port_last[3]);
            if(!done) assert(!available[3]);
        end
        assert(memory_debug_regs[31:16]==16'hff && memory_debug_regs[63:48]==0);
        assert(memory_debug_regs[47:32]==0 || memory_debug_regs[47:32]==16'hff);
        assert(memory_debug_regs[15:0]<=1 && !memory_debug_rir_valid);
        assert(memory_debug_rpc==0 || (memory_debug_rpc>=299 && memory_debug_rpc<=304));
        // The only CALL in this prefix reads entry2, whose literal value is299.
        // Preserve return provenance rather than allowing an invented entry
        // value to skip ADD/cache preparation across a long wire pause.
        if(memory_pipeline[1:0]==2) assert(memory_data==299);
        if(memory_debug_rpc>=302) begin
            assert(memory_debug_regs[15:0]==1 && memory_debug_regs[47:32]==16'hff);
        end
        if(memory_pipeline[6] && !memory_pipeline[5])
            assert(memory_operand==16'h0841 || memory_operand==16'h88ff ||
                   memory_operand==16'h1802 || memory_operand==16'hc420 || memory_operand==16'hf100);
        // Every routine EXEC belongs to its actual literal fetch position.
        // Without this relation induction can invent RET at an earlier RPC,
        // clear RB and retain an impossible halted history until the wire ends.
        if(memory_pipeline[6] && !memory_pipeline[5]) begin
            case(memory_operand)
                16'h0841: begin assert(memory_debug_rpc==300); assert(memory_debug_regs[15:0]==0); end
                16'h88ff: assert(memory_debug_rpc==301);
                16'h1802: assert(memory_debug_rpc==302);
                16'hc420: assert(memory_debug_rpc==303);
                16'hf100: assert(memory_debug_rpc==304);
            endcase
        end
        if(memory_pipeline[5]) assert(memory_operand==16'h00ff);
        if(memory_debug_state==7 && !memory_debug_flags[3] && !controller_done) begin
            assert(memory_debug_rpc==304 && memory_debug_regs==64'h000000ff00ff0001);
            assert(memory_pipeline[6:0]==0 && !memory_en && !memory_we);
        end
        if(memory_en)
            assert(memory_addr==9'd2 || (memory_addr>=299 && memory_addr<=303) || memory_addr==9'd33);
        if(memory_stage<2) begin
            assert(memory_debug_state=={2'd0,memory_stage});
            assert(memory_debug_regs==64'h0000000000ff0000);
            assert(memory_debug_flags==0 && memory_debug_pending==0 && memory_debug_rpc==0);
            assert(memory_pipeline[6:0]==0 && !memory_en && !memory_we);
        end
        if(memory_stage==2) begin
            assert(want);
            if(address[0] && !controller_done) begin
                assert(memory_debug_state==6 || memory_debug_state==7);
                if(memory_debug_state==6) begin
                    // Before the first CALL, ADVANCE cannot already contain
                    // an active routine. The address slot may still reserve
                    // O0 (pipeline bit3); CALL changes the state to WAIT.
                    assert(memory_debug_flags==0 && memory_debug_regs==64'h0000000000ff0000);
                    assert(memory_debug_rpc==0 && memory_pipeline[6:4]==0 && memory_pipeline[2:0]==0);
                end
            end
            if(!address[0]) begin
                // A write direction waits for its pointer; no CALL has run.
                // Preserve this across the completed non-read wire branch.
                assert(memory_debug_state==2 && memory_debug_flags==0);
                assert(memory_debug_regs==64'h0000000000ff0000 && memory_debug_rpc==0);
                assert(memory_pipeline[6:0]==0 && !memory_en && !memory_we);
            end
        end
        if(done && is_read) begin
            assert(memory_debug_regs==64'h000000ff00ff0001);
            assert(memory_debug_flags==0 && memory_debug_rpc==304 && !memory_debug_rir_valid);
            assert(!memory_en && !memory_we);
            if(!controller_done) assert(memory_debug_state==7);
            else begin
                assert(received_controller=={`TRW_TAG_DATA,15'd0,controller_bit});
                assert(memory_debug_state==(controller_bit ? 0 : 6));
            end
        end
    end
'''


def prepare(folder):
    image,report=controller(folder)
    template=folder.parent/'actual-l1-template';generate(template)
    text=(template/'service.sv').read_text()
    start=text.index('    function [15:0] initial_word;')
    stop=text.index('    reg prior_running=0;',start)
    actual=text[start:stop]
    actual=replace_once(actual,'.dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend(),.dbg_rpc(),.dbg_rir_valid(),.dbg_rir(),.dbg_rz(),',
        '.dbg_regs(memory_debug_regs),.dbg_state(memory_debug_state),.dbg_flags(memory_debug_flags),.dbg_pend(memory_debug_pending),.dbg_rpc(memory_debug_rpc),.dbg_rir_valid(memory_debug_rir_valid),.dbg_rir(),.dbg_rz(),')
    actual=replace_once(actual,'.formal_action(),.formal_pipeline(),.formal_operand(),.formal_tag()',
        '.formal_action(),.formal_pipeline(memory_pipeline),.formal_operand(memory_operand),.formal_tag()')
    p=folder/'service.sv';text=p.read_text()
    start=text.index('    // Cold native-L1 interface theorem:')
    stop=text.index('    reg prior_memory_release=0',start)
    text=text[:start]+'''    // Native compiled L1 and literal SRAM; no supplied output or take signal.
    reg [1:0] memory_stage=0;
    reg response_due=0,first_reply_published=0,first_cache_consumed=0;
    wire memory_free=!memory_valid[0] || released[6];
    wire first_reply=memory_load[0] && !first_reply_published;
    (* keep *) wire [63:0] memory_debug_regs;
    (* keep *) wire [3:0] memory_debug_state,memory_debug_flags;
    wire [2:0] memory_debug_pending;
    (* keep *) wire [8:0] memory_debug_rpc;
    wire memory_debug_rir_valid;
    wire [7:0] memory_pipeline;
    wire [15:0] memory_operand;
    reg [15:0] memory_data;
    (* keep *) wire memory_en,memory_we;
    (* keep *) wire [8:0] memory_addr;
    wire [15:0] memory_wdata;
'''+actual+text[stop:]
    # The outer graph already declared these ports. Retain the observation
    # declarations above once, so both SV frontends see the same nets.
    text=replace_once(text,'''    reg [15:0] memory_data;
    wire memory_en,memory_we;
    wire [8:0] memory_addr;
    wire [15:0] memory_wdata;
''','')
    # An immediate assert can own an else clause in SV. Make the intended
    # stage branch explicit instead of relying on frontend dangling-else rules.
    text=replace_once(text,
        'if(memory_stage==0) assert(heads[71:54]=={`TRW_TAG_CTRL,16\'h3009});\n                else begin',
        'if(memory_stage==0) begin\n                    assert(heads[71:54]=={`TRW_TAG_CTRL,16\'h3009});\n                end else begin')
    # The prior cut's no-later-reply premise ends at actual controller take.
    # Real L1 may execute the accepted ACK reply in the following clock. Keep
    # every earlier wire/data oracle and the20-clock actual-delivery obligation.
    text=replace_once(text,'if(active && first_reply_published) begin',
        'if(active && !controller_done && first_reply_published) begin')
    text=replace_once(text,'if(active && first_cache_consumed) begin',
        'if(active && !controller_done && first_cache_consumed) begin')
    text=replace_once(text,'endmodule',ENDPOINT+'\nendmodule')
    if 'memory_boundary(' in text or 'assign memory_take=' in text:
        raise ValueError('Reduced memory boundary remains in native integration')
    p.write_text(text)
    return image,report


def main(stage='all',prepare_only=False):
    out=ROOT/'build/formal_i2c_native_controller';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_controller_response.py','scripts/formal_i2c_first_ack.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/i2c-native-controller.yaml','docs/reports/phase4_i2c_cold_interface.json'}
    context = context_inputs(parent)
    names.update(context['bound_input_paths'])
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';image,_=prepare(native)
    check_direct_graph(native,context)
    provenance=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),source_context=context)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,stage=stage,accepted=False,**provenance),indent=2)+'\n')
    if prepare_only:
        print('Actual compiled L1/SRAM/controller-wire graph prepared; no acceptance')
        return
    fixed=out/'fixed-source';shutil.copytree(native,fixed,dirs_exist_ok=True)
    p=fixed/'service.sv';p.write_text(replace_once(p.read_text(),'(* anyconst *) reg [7:0] address;',
        f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))
    proofs={};controls={}
    if stage in ['all','witness']:
        proofs['reachable']=run_checkpoint('proof.sby',fixed,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    if stage in ['all','induction']:
        proofs['safety']=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=1800,require_induction=True)
    if stage=='diagnostic':
        p=fixed/'proof.sby';c=p.read_text()
        c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 250')
        c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(c)
        proofs['diagnostic']=run_checkpoint('proof.sby',fixed,'safety',out/'diagnostic','PASS','smtbmc z3',timeout_seconds=900)
    if stage in ['all','controls']:
        for name,old,new in [
            ('corrupt_native_return','memory_data<=initial_word(memory_addr);',"memory_data<=initial_word(memory_addr) ^ 16'd1;"),
            ('blocked_native_take','.in_avail(available[3:2])',".in_avail({available[3] && !done,available[2]})")]:
            fault=out/(name+'-source');shutil.copytree(fixed,fault,dirs_exist_ok=True)
            p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
            p=fault/'proof.sby';c=p.read_text()
            c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 280')
            c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
            p.write_text(c)
            controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed native-controller sources')
    (out/('result.json' if stage=='all' else 'stage-'+stage+'.json')).write_text(json.dumps(dict(
        source_sha256=before,stage=stage,proofs=proofs,mutation_controls=controls,**provenance,
        accepted=False,phase4_gate_complete=False,
        scope='Research actual native compiled L1/literal read-only SRAM, L0/full fabric/guard/owners/synchronized wire START/address/ACK/first FF/controller ACK or NACK. No reduced memory outputs or take. Exact accepted NACK->M_IDLE / ACK->M_ADVANCE endpoint; no second wire byte, writes, warm/repeated/recovery or whole L5b acceptance. Full safety, native covers/controls and independent review required.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--stage',choices=['all','witness','diagnostic','induction','controls'],default='all')
    a=p.parse_args();main(a.stage,a.prepare_only)
