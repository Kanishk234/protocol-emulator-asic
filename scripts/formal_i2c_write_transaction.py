#!/usr/bin/env python3
"""Research complete native cold write: address, pointer07, A5, ACKs and STOP.

The real compiled lanes/fabric/pins drive a literal SRAM plus one mutable word.
This finite case is not generic I2C, repeated-START or recovery acceptance.
"""
import argparse
import json
import os
import re
import shutil
from formal_channels import ROOT, sha
from formal_i2c_native_controller import prepare as native_prefix, ENDPOINT
from formal_i2c_native_inputs import context_inputs, check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

PROPERTY = '''
    reg write_done=0,stored_valid=0;
    reg [15:0] stored=0;
    reg [5:0] write_phase=0;
    reg [6:0] write_age=0;
    reg [4:0] write_accesses=0;
    reg [2:0] write_commands=0,write_rx_bytes=0;
    reg [4:0] write_wire_samples=0;
    reg [15:0] write_wire_value=0;
    reg write_stop_rx=0,write_stop_lane=0,write_stop_memory=0,write_stop_guard=0;
    wire write_started=done && want && !is_read;
    wire [6:0] write_limit=write_phase==38 ? 7'd95 :
        (write_phase==15 || write_phase==33) ? 7'd12 : 7'd7;
    wire write_scl=write_phase>=37 || write_phase[0];
    wire [7:0] write_payload=write_phase<18 ? 8'h07 : 8'ha5;
    wire [5:0] byte_phase=write_phase<18 ? write_phase : write_phase-18;
    wire write_sda=write_phase>=36 ? write_phase==38 :
        byte_phase>=16 ? 1'b1 : write_payload[7-(byte_phase>>1)];
    always @(posedge clk) begin
        if(!active) begin
            write_phase<=0;write_age<=0;write_accesses<=0;write_done<=0;
            stored_valid<=0;stored<=0;write_commands<=0;write_rx_bytes<=0;
            write_wire_samples<=0;write_wire_value<=0;
            write_stop_rx<=0;write_stop_lane<=0;write_stop_memory<=0;write_stop_guard<=0;
        end else begin
            assert(write_accesses<=16 && write_commands<=3 && write_rx_bytes<=2);
            assert(write_wire_samples<=16);
            // Retain real prefix history across arbitrary pauses. Induction
            // may not invent completed writes before the pointer was sent.
            if(!write_started) begin
                assert(write_phase==0 && write_age==0 && write_accesses==0);
                assert(!stored_valid && stored==0 && write_rx_bytes==0);
                assert(write_commands=={2'd0,command_seen});
                assert(write_wire_samples==0 && write_wire_value==0);
                assert(!write_done && !write_stop_rx && !write_stop_lane && !write_stop_memory && !write_stop_guard);
            end
            if(write_phase<15) assert(write_rx_bytes==0 && write_accesses==0);
            if(write_phase<33) assert(write_rx_bytes<=1 && write_accesses<=4);
            if(write_phase>=18 && write_phase<33)
                assert(write_rx_bytes==1 && write_commands==2 && write_accesses==4);
            if(write_phase<38)
                assert(!write_stop_rx && !write_stop_lane && !write_stop_memory && !write_stop_guard);
            if(write_stop_lane) assert(write_stop_rx);
            if(write_stop_memory || write_stop_guard) assert(write_stop_lane);
            if(write_done) begin
                assert(write_phase==38 && write_age>=95 && write_accesses==16);
                assert(write_commands==3 && write_rx_bytes==2 && stored_valid && stored==16'ha5);
                assert(write_stop_rx && write_stop_lane && write_stop_memory && write_stop_guard);
                assert(lane_state==0 && memory_debug_state==0 && available==0);
            end
            if(stored_valid) assert(stored==16'ha5);
            if(running && command_take) begin
                assert(heads[89:72]=={`TRW_TAG_DATA,16'd0});
                write_commands<=write_commands+1'b1;
            end
            if(running && memory_en) begin
                assert(memory_we==(write_accesses==6));
                case(write_accesses)
                    0: assert(memory_addr==0);
                    1: assert(memory_addr==288);
                    2: assert(memory_addr==39);
                    3: assert(memory_addr==289);
                    4: assert(memory_addr==1);
                    5: assert(memory_addr==290);
                    6: begin
                        assert(memory_addr==39 && memory_wdata==16'ha5 && !stored_valid);
                        stored_valid<=1;stored<=memory_wdata;
                    end
                    7: assert(memory_addr==291);
                    8: assert(memory_addr==292);
                    9: assert(memory_addr==293);
                    10: assert(memory_addr==294);
                    11: assert(memory_addr==295);
                    12: assert(memory_addr==296);
                    13: assert(memory_addr==297);
                    14: assert(memory_addr==32);
                    15: assert(memory_addr==298);
                    default: assert(1'b0);
                endcase
                write_accesses<=write_accesses+1'b1;
            end
            if(write_started && !write_done) begin
                assert(write_phase<=38 && write_age<=write_limit);
                assert(!rx_late && !rx_overrun && !guard_late);
                if(write_age<write_limit) write_age<=write_age+1'b1;
                if(advance && write_age>=write_limit && write_phase<38) begin
                    write_age<=0;write_phase<=write_phase+1'b1;
                end
                if(write_phase<36 && write_scl && write_age==4) begin
                    if(byte_phase<16) begin
                        assert(raw_sda==write_payload[7-(byte_phase>>1)]);
                        write_wire_samples<=write_wire_samples+1'b1;
                        write_wire_value<={write_wire_value[14:0],raw_sda};
                    end else assert(!raw_sda && target_low && target_oe);
                end
                if(rx_load) begin
                    if(rx_tag==`TRW_TAG_DATA) begin
                        assert(write_rx_bytes<2);
                        assert(rx_data==(write_rx_bytes==0 ? 16'h07 : 16'ha5));
                        write_rx_bytes<=write_rx_bytes+1'b1;
                    end else begin
                        assert(rx_tag==`TRW_TAG_EVENT && rx_data[15] && write_phase==38 && !write_stop_rx);
                        write_stop_rx<=1;
                    end
                end
                if(lane_take[0] && heads[17:16]==`TRW_TAG_EVENT) begin
                    assert(write_stop_rx && heads[15] && !write_stop_lane);
                    write_stop_lane<=1;
                end
                if(memory_take[1] && heads[71:54]=={`TRW_TAG_CTRL,16'h3002}) begin
                    assert(write_stop_lane && !write_stop_memory);
                    write_stop_memory<=1;
                end
                if(guard_take) begin
                    assert(write_stop_lane && heads[107:90]=={`TRW_TAG_CTRL,16'h3002} && !write_stop_guard);
                    write_stop_guard<=1;
                end
                if(write_phase==38 && write_age>=94) begin
                    assert(write_accesses==16 && stored_valid && stored==16'ha5);
                    assert(write_commands==3 && write_rx_bytes==2);
                    assert(write_wire_samples==16 && write_wire_value==16'h07a5);
                    assert(write_stop_rx && write_stop_lane && write_stop_memory && write_stop_guard);
                    assert(lane_state==0 && memory_debug_state==0 && memory_debug_flags==0);
                    assert(memory_debug_regs==64'h00f8000000ff0000 && memory_debug_rpc==299 && !memory_debug_rir_valid);
                    assert(available==0 && !memory_en && !memory_we);
                    assert(raw_scl && raw_sda && !target_low && !target_oe && guard_level && guard_oe);
                    write_done<=1;
                end
            end
        end
        cover(write_done && stored_valid && stored==16'ha5 && write_accesses==16 &&
            write_wire_value==16'h07a5 && write_commands==3 && write_stop_memory && write_stop_guard);
    end
'''


def prepare(folder):
    image, report = native_prefix(folder)
    p = folder/'service.sv'
    text = re.sub(r'\brunning\b', 'controller_prefix_running', p.read_text())
    text = replace_once(text, '    reg controller_done=0;',
        '    reg controller_done=0;\n    wire running=active && !write_done;')
    text = replace_once(text, '(* anyconst *) reg [7:0] address;',
        f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1] & 254};")
    text = text.replace('.live(controller_prefix_running)', '.live(running)').replace(
        '.run(controller_prefix_running)', '.run(running)')
    text = replace_once(text, ENDPOINT, ENDPOINT.replace('if(active) begin', 'if(active && !done) begin', 1))
    text = replace_once(text,
        'wire raw_scl=phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;',
        'wire raw_scl=write_started ? write_scl : phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;')
    text = replace_once(text, 'wire master_sda=phase>=8 ? controller_bit :',
        'wire master_sda=write_started ? write_sda : phase>=8 ? controller_bit :')
    start = text.index('    function [15:0] initial_word;')
    stop = text.index('    reg [`TRW_SLOT_BITS-1:0] memory_image', start)
    block = text[start:stop]
    block = replace_once(block, 'if(controller_prefix_running)', 'if(running)')
    block = replace_once(block, '            assert(!memory_we);',
        '            if(memory_we) assert(memory_addr==39 && memory_wdata==16\'ha5);')
    block = replace_once(block, 'memory_data<=initial_word(memory_addr);',
        'memory_data<=(stored_valid && memory_addr==39) ? stored : initial_word(memory_addr);')
    text = text[:start]+block+text[stop:]
    goals = [line for line in text.splitlines() if line.strip().startswith('cover(controller_done')]
    if len(goals) != 2:
        raise ValueError('Changed prefix cover inventory')
    text = '\n'.join(line for line in text.splitlines() if line not in goals)+'\n'
    text = replace_once(text, 'endmodule', PROPERTY+'\nendmodule')
    p.write_text(text)
    p = folder/'proof.sby'
    p.write_text(replace_once(p.read_text(), 'cover: depth 280', 'cover: depth 650'))
    return image, report


def main(stage='all', prepare_only=False):
    out = ROOT/'build/formal_i2c_write_transaction'
    out.mkdir(parents=True, exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent = json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    context = context_inputs(parent)
    names = set(parent['source_sha256']) | set(context['bound_input_paths']) | {
        'scripts/formal_i2c_write_transaction.py', 'scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_controller_response.py', 'scripts/formal_i2c_first_ack.py',
        'scripts/formal_task_checkpoint.py', 'scripts/formal_task_runtime.py',
        '.github/workflows/i2c-write-transaction.yaml', 'docs/reports/phase4_i2c_cold_interface.json'}
    before = {n: sha(ROOT/n) for n in sorted(names)}
    native = out/'native'
    image, _ = prepare(native)
    check_direct_graph(native, context)
    provenance = dict(ci_run=os.environ.get('GITHUB_RUN_ID'), source_revision=os.environ.get('GITHUB_SHA'), source_context=context)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before, stage=stage, accepted=False, **provenance), indent=2)+'\n')
    if prepare_only:
        print('Native pointer/data write, real SRAM store/page wrap, ACKs and STOP prepared; no acceptance')
        return
    fixed = out/'fixed-source'
    shutil.copytree(native, fixed, dirs_exist_ok=True)
    proofs, controls = {}, {}
    if stage in ['all', 'witness']:
        proofs['reachable'] = run_checkpoint('proof.sby', fixed, 'reachable', out/'reachable', 'PASS', 'smtbmc z3', timeout_seconds=1800)
    if stage in ['all', 'induction']:
        proofs['safety'] = run_checkpoint('proof.sby', native, 'safety', out/'safety', 'PASS', 'smtbmc z3', timeout_seconds=1800, require_induction=True)
    if stage == 'diagnostic':
        p = fixed/'proof.sby'
        config = replace_once(p.read_text(), 'proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 650')
        p.write_text(replace_once(config, 'proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'))
        proofs['diagnostic'] = run_checkpoint('proof.sby', fixed, 'safety', out/'diagnostic', 'PASS', 'smtbmc z3', timeout_seconds=1800)
    if stage in ['all', 'controls']:
        for name, filename, old, new in [
            ('wrong_native_write', 'trw_lane.v',
             'assign mem_wdata = acc_wd;', "assign mem_wdata = acc_wd ^ 16'd1;"),
            ('wrong_ack_command', 'service.sv',
             '.tx_data(heads[87:72])', ".tx_data(write_started ? (heads[87:72] ^ 16'd1) : heads[87:72])"),
            ('blocked_stop_delivery', 'service.sv',
             '.in_avail(available[3:2])',
             ".in_avail({available[3] && heads[71:54]!={`TRW_TAG_CTRL,16'h3002},available[2]})"),
        ]:
            fault = out/(name+'-source')
            shutil.copytree(fixed, fault, dirs_exist_ok=True)
            p = fault/filename
            p.write_text(replace_once(p.read_text(), old, new))
            p = fault/'proof.sby'
            config = replace_once(p.read_text(), 'proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 650')
            p.write_text(replace_once(config, 'proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'))
            controls[name] = run_checkpoint('proof.sby', fault, 'safety', out/name, 'FAIL', 'smtbmc z3', timeout_seconds=1800)
    if before != {n: sha(ROOT/n) for n in before}:
        raise ValueError('Changed write transaction inputs')
    (out/('result.json' if stage=='all' else 'stage-'+stage+'.json')).write_text(json.dumps(dict(
        source_sha256=before, stage=stage, proofs=proofs, mutation_controls=controls,
        **provenance, accepted=False, phase4_gate_complete=False,
        scope='Research cold native addressA0/pointer07/dataA5 with actual single-word SRAM store, eight-byte page wrap, ACKs and STOP. Fixed payload/configuration/initial FF; arbitrary admissible pauses in safety, fixed advance in witness/BMC. Not generic writes/reads, warm/repeated/recovery or whole L5b acceptance.'), indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare-only', action='store_true')
    p.add_argument('--stage', choices=['all', 'witness', 'diagnostic', 'induction', 'controls'], default='all')
    a = p.parse_args()
    main(a.stage, a.prepare_only)
