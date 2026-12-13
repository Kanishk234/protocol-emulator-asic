#!/usr/bin/env python3
"""Strengthen complete native transaction induction with checked observer history.

Only assertions are added. The original graph, protocol oracles and assumptions
are preserved; this does not alter the parallel PDR experiment's graph.
"""
import argparse
import json
import os
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint
from ci.formal_progress import monitor

READ_HISTORY='''
    wire [3:0] history_native_samples=second_phase<2 ? 4'd0 :
        second_phase<=17 ? (second_phase>>1)-(!second_phase[0] && second_age<3 ? 1 : 0) : 4'd8;
    wire [22:0] history_native_frame=history_native_samples==0 ? 23'd0 :
        history_native_samples<8 ? (23'h400000 | ({19'd0,history_native_samples}<<16) |
            ((23'd1<<history_native_samples)-23'd1)) : 23'h200000;
    always @(posedge clk) if(active) begin
        // The first prefetch has seven requests. RPC advances on real fetches;
        // its count cannot be forgotten during an arbitrarily long wire pause.
        if(!is_read) assert(total_reads==0);
        else if(!controller_done) begin
            case(memory_debug_rpc)
                0: assert(total_reads<=1);
                299: assert(total_reads==1);
                300: assert(total_reads==2);
                301: assert(total_reads==3);
                302: assert(total_reads==4);
                303: assert(total_reads==5 || total_reads==6);
                304: assert(total_reads==7);
                default: assert(1'b0);
            endcase
        end else begin
            case(memory_debug_rpc)
                299: assert(total_reads==8);
                300: assert(total_reads==9);
                301: assert(total_reads==10);
                302: assert(total_reads==11);
                303: assert(total_reads==12 || total_reads==13);
                304: begin
                    if(memory_debug_regs[15:0]==1)
                        assert(total_reads==(memory_pipeline[1:0]==2 ? 8 : 7));
                    else assert(total_reads==14);
                end
                default: assert(1'b0);
            endcase
        end
        if(second_phase<18)
            assert(!second_nack_rx && !second_nack_lane && !second_nack_taken);
        if(second_nack_lane) assert(second_nack_rx);
        if(second_nack_taken) assert(second_nack_lane);
        if(second_phase<21)
            assert(!stop_rx_seen && !stop_lane_seen && !stop_memory_seen && !stop_guard_seen);
        if(second_command_done) begin
            // Two pad-sync clocks plus the receiving edge separate the raw
            // wire sample from retained native framing state. Echo taints the
            // eight read bits, then the controller ACK/NACK frame is clean.
            if(second_phase<=17) assert(observed_frame==history_native_frame);
            if(second_phase==18) assert(observed_frame==(second_age<3 ? 23'h200000 : 23'd0));
            if(second_phase==19) assert(observed_frame==0);
            // Samples happen once on each even data phase's first clock.
            if(second_phase<2) assert(second_samples==0);
            else if(second_phase<=17)
                assert(second_samples==((second_phase>>1)-(!second_phase[0] && second_age==0 ? 1 : 0)));
            else assert(second_samples==8);
            assert(second_value==(8'hff >> (8-second_samples)));
            if(second_phase>=8) begin
                assert(total_reads==14 && !memory_en && !memory_we);
                assert(memory_debug_rpc==304 && memory_debug_flags==0 && !memory_debug_rir_valid);
                assert(memory_debug_regs==64'h000000ff00ff0002);
            end
        end
    end
'''

WRITE_HISTORY='''
    always @(posedge clk) if(active) begin
        // Exact literal-ROM positions tie observer counts to native requests.
        // LD/ST return intervals allow both adjacent counts at the same RPC.
        case(memory_debug_rpc)
            0: assert(write_accesses<=1);
            288: assert(write_accesses==1);
            289: assert(write_accesses==2 || write_accesses==3);
            290: assert(write_accesses==4 || write_accesses==5);
            291: assert(write_accesses==6 || write_accesses==7);
            292: assert(write_accesses==8);
            293: assert(write_accesses==9);
            294: assert(write_accesses==10);
            295: assert(write_accesses==11);
            296: assert(write_accesses==12);
            297: assert(write_accesses==13);
            298: assert(write_accesses==14 || write_accesses==15);
            299: assert(write_accesses==16);
            default: assert(1'b0);
        endcase
        if(write_started && write_phase>=18 && write_phase<33) begin
            assert(write_accesses==4 && memory_debug_rpc==290 && memory_debug_flags==0);
            assert(memory_debug_regs==64'h0000000000ff0007 && !memory_debug_rir_valid);
        end
        if(write_started && write_phase==38 && write_age>=24) begin
            assert(write_accesses==16 && stored_valid && stored==16'ha5);
            assert(write_stop_rx && write_stop_lane && write_stop_memory && write_stop_guard);
            assert(memory_debug_rpc==299 && memory_debug_flags==0 && !memory_debug_rir_valid);
            assert(memory_debug_regs==64'h00f8000000ff0000 && memory_debug_state==0 && lane_state==0);
            assert(available==0 && !memory_en && !memory_we);
        end
    end
'''


def prepare(folder,transaction,solver="z3"):
    if solver not in ["z3","bitwuzla"]:raise ValueError("Unsupported history solver")
    if transaction=='read':
        from formal_i2c_second_read_wire import prepare as original
    elif transaction=='write':
        from formal_i2c_write_transaction import prepare as original
    else:raise ValueError('Unknown transaction')
    image,report=original(folder)
    if image['sram'][:3]!=[288,290,299] or image['sram'][299:304]!=[0x0841,0x88ff,0x1802,0xc420,0xf100]:
        raise ValueError('Review changed compiled routine layout before count history')
    p=folder/'service.sv';p.write_text(replace_once(p.read_text(),'endmodule',
        (READ_HISTORY if transaction=='read' else WRITE_HISTORY)+'\nendmodule'))
    p=folder/'proof.sby';config=replace_once(p.read_text(),'proof: depth 32','proof: depth 64')
    p.write_text(replace_once(config,'proof: smtbmc z3','proof: smtbmc '+solver))
    return image,report


def main(transaction,prepare_only=False,solver="z3"):
    out=ROOT/('build/formal_i2c_transaction_history_'+transaction+('' if solver=='z3' else '-'+solver))
    out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    names=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_transaction_history.py','scripts/formal_i2c_second_read_wire.py',
        'scripts/formal_i2c_write_transaction.py','scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_next_read_command.py','scripts/formal_i2c_controller_response.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py','scripts/ci/formal_progress.py',
        'scripts/ci/phase4_i2c_read_scope_smoke.py','.github/workflows/i2c-transaction-history.yaml',
        'docs/reports/phase4_i2c_cold_interface.json'}
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';prepare(native,transaction,solver);check_direct_graph(native,context)
    inputs=dict(source_sha256=before,source_context=context,transaction=transaction,solver=solver,timeout_seconds=7200,
        ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),
        change='Only additional asserted native/observer provenance and induction depth64. Original native implementation, protocol assertions and assumptions retained.',accepted=False)
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:
        print('Complete '+transaction+' native history assertions prepared; no proof acceptance');return
    with monitor(out):
        proof=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','smtbmc '+solver,timeout_seconds=7200,require_induction=True)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('History proof inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,proofs=dict(safety=proof),phase4_gate_complete=False,
        scope='Raw strengthened unbounded induction of the named complete cold transaction only; independent acceptance and broader program/timing/compiler composition remain required.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--transaction',choices=['read','write'],required=True)
    p.add_argument('--solver',choices=['z3','bitwuzla'],default='z3')
    p.add_argument('--prepare-only',action='store_true');a=p.parse_args();main(a.transaction,a.prepare_only,a.solver)
