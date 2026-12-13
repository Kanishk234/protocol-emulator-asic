#!/usr/bin/env python3
"""Research: native second read byte, later prefetch and final controller NACK."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT, sha
from formal_i2c_native_inputs import context_inputs, check_direct_graph
from formal_i2c_next_read_command import prepare as next_command
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


PROPERTY = '''
    reg second_wire_done=0,transaction_done=0;
    reg stop_rx_seen=0,stop_lane_seen=0,stop_memory_seen=0,stop_guard_seen=0;
    reg [4:0] second_phase=0,second_age=0;
    reg [3:0] second_samples=0;
    reg [7:0] second_value=0;
    reg second_nack_rx=0,second_nack_lane=0,second_nack_taken=0;
    reg [5:0] second_nack_age=0;
    reg [4:0] total_reads=0;
    // Continue the first ACK high through command delivery, then four more
    // clocks. Its following fall must precede the first second-byte sample.
    wire [4:0] second_limit=second_phase==0 ? 5'd3 : second_phase==21 ? 5'd31 : 5'd7;
    wire second_scl=second_phase>=20 || !second_phase[0];
    always @(posedge clk) begin
        if(!active) begin
            second_phase<=0;second_age<=0;second_samples<=0;second_value<=0;
            second_nack_rx<=0;second_nack_lane<=0;second_nack_taken<=0;
            second_nack_age<=0;second_wire_done<=0;total_reads<=0;
            transaction_done<=0;stop_rx_seen<=0;stop_lane_seen<=0;
            stop_memory_seen<=0;stop_guard_seen<=0;
        end else begin
            assert(total_reads<=14 && !memory_we);
            // Tie the observer to real native request order. An unconstrained
            // induction state must not invent fourteen earlier reads before
            // the first controller response. These are assertions, not cuts.
            if(memory_stage<2) assert(total_reads==0);
            if(!controller_done) assert(total_reads<=7);
            // Native M_WAIT/RPC304 is reachable only after the seven actual
            // SRAM reads that populate the initial byte. Assert the link at
            // the state boundary so the induction hypothesis carries this
            // history across the long wire interval; this is never assumed.
            if(memory_debug_state==7 && !memory_debug_flags[3] && !controller_done)
                assert(total_reads==7);
            if(done && is_read && !controller_done) assert(total_reads==7);
            if(running && memory_en) begin
                case(total_reads)
                    0,7: assert(memory_addr==2);
                    1,8: assert(memory_addr==299);
                    2,9: assert(memory_addr==300);
                    3,10: assert(memory_addr==301);
                    4,11: assert(memory_addr==302);
                    5: assert(memory_addr==33);
                    12: assert(memory_addr==34);
                    6,13: assert(memory_addr==303);
                    default: assert(1'b0);
                endcase
                total_reads<=total_reads+1'b1;
            end
            if(!second_command_done) begin
                assert(second_phase==0 && second_age==0 && second_samples==0 && second_value==0);
                assert(!second_nack_rx && !second_nack_lane && !second_nack_taken && !second_wire_done);
                assert(second_nack_age==0);
            end
            if(second_phase<18) assert(second_nack_age==0);
            // Completion controls native RUN, so its retained history must
            // exclude an invented terminal flag halting the initial prefix.
            if(!second_wire_done)
                assert(!transaction_done && !stop_rx_seen && !stop_lane_seen && !stop_memory_seen && !stop_guard_seen);
            if(stop_lane_seen) assert(stop_rx_seen);
            if(stop_memory_seen || stop_guard_seen) assert(stop_lane_seen);
            if(transaction_done) begin
                assert(second_wire_done && second_command_done && second_phase==21 && second_age>=25);
                assert(stop_rx_seen && stop_lane_seen && stop_memory_seen && stop_guard_seen);
                assert(lane_state==0 && memory_debug_state==0 && memory_debug_regs==64'h000000ff00ff0002);
                assert(memory_debug_flags==0 && memory_debug_rpc==304 && !memory_debug_rir_valid);
                assert(available==0 && total_reads==14 && command_count==3);
            end
            if(second_command_done && !transaction_done) begin
                assert(second_phase<=21 && second_age<=second_limit);
                if(second_age<second_limit) second_age<=second_age+1'b1;
                if(advance && second_age>=second_limit && second_phase<21) begin
                    second_age<=0;second_phase<=second_phase+1'b1;
                end
            end
            if(second_command_done && !second_wire_done) begin
                assert(second_phase<=19 && second_age<=second_limit);
                assert(controller_done && command_count==3 && !command_take);
                if(second_phase>=2 && second_phase<=16 && !second_phase[0])
                    assert(raw_sda && !target_oe && !target_low);
                if(second_phase>=2 && second_phase<=16 && sample) begin
                    assert(second_samples<8 && raw_sda);
                    second_samples<=second_samples+1'b1;
                    second_value<={second_value[6:0],raw_sda};
                end
                if(second_phase==18 && sample) begin
                    assert(second_samples==8 && second_value==255 && raw_sda);
                    second_nack_age<=1;
                end else if(second_nack_age!=0 && !second_nack_taken) begin
                    assert(second_nack_age<=20);
                    second_nack_age<=second_nack_age+1'b1;
                end
                assert(!rx_late && !rx_overrun && !guard_late);
                if(rx_load) begin
                    assert(second_phase>=18 && !second_nack_rx);
                    assert(rx_tag==`TRW_TAG_DATA && rx_data==1);
                    second_nack_rx<=1;
                end
                if(lane_take[0]) begin
                    assert(second_nack_rx && !second_nack_lane);
                    assert(heads[17:0]=={`TRW_TAG_DATA,16'd1});
                    second_nack_lane<=1;
                end
                if(memory_take[1]) begin
                    assert(second_nack_lane && !second_nack_taken && second_nack_age>0 && second_nack_age<=20);
                    assert(heads[71:54]=={`TRW_TAG_DATA,16'd1});
                    assert(memory_debug_state==7 && memory_debug_flags==0);
                    second_nack_taken<=1;
                end
                if(second_nack_taken) begin
                    assert(memory_debug_state==0 && memory_debug_flags==0);
                    assert(memory_debug_regs==64'h000000ff00ff0002 && memory_debug_rpc==304);
                    assert(!memory_debug_rir_valid && !memory_en && !memory_we && total_reads==14);
                    if(second_phase==19 && second_age>=3) second_wire_done<=1;
                end
            end
            if(second_wire_done) begin
                assert(second_samples==8 && second_value==255 && second_nack_taken);
                assert(second_nack_rx && second_nack_lane && total_reads==14);
            end
            if(second_wire_done && !transaction_done) begin
                assert(!memory_we && !memory_en && !rx_late && !rx_overrun && !guard_late);
                if(rx_load) begin
                    assert(second_phase==21 && rx_tag==`TRW_TAG_EVENT && rx_data[15] && !stop_rx_seen);
                    stop_rx_seen<=1;
                end
                if(lane_take[0]) begin
                    assert(stop_rx_seen && !stop_lane_seen);
                    assert(heads[17:16]==`TRW_TAG_EVENT && heads[15]);
                    stop_lane_seen<=1;
                end
                if(memory_take[1]) begin
                    assert(stop_lane_seen && !stop_memory_seen);
                    assert(heads[71:54]=={`TRW_TAG_CTRL,16'h3002});
                    stop_memory_seen<=1;
                end
                if(guard_take) begin
                    assert(stop_lane_seen && !stop_guard_seen);
                    assert(heads[107:90]=={`TRW_TAG_CTRL,16'h3002});
                    stop_guard_seen<=1;
                end
                if(second_phase==21 && second_age>=24) begin
                    assert(stop_rx_seen && stop_lane_seen && stop_memory_seen && stop_guard_seen);
                    assert(raw_scl && raw_sda && !target_low && !target_oe);
                    assert(lane_state==0 && memory_debug_state==0 && !memory_debug_flags[3]);
                    assert(available==0 && !lane_take && !memory_take && !guard_take);
                    assert(guard_level && guard_oe && total_reads==14 && command_count==3);
                    transaction_done<=1;
                end
            end
        end
        cover(transaction_done && stop_rx_seen && stop_lane_seen && stop_memory_seen && stop_guard_seen &&
            second_wire_done && second_samples==8 && second_value==255 && total_reads==14 &&
            second_nack_rx && second_nack_lane && second_nack_taken &&
            memory_debug_state==0 && memory_debug_regs==64'h000000ff00ff0002 &&
            next_command_word=={`TRW_TAG_DATA,16'h70ff} && received_controller==0 &&
            read_ok && read_value==255 && commands_ok && wire_ok && wire_count==9 && wire_address==address && !wire_ack);
    end
'''


def prepare(folder):
    image, report = next_command(folder)
    p = folder/'service.sv'
    text = p.read_text()
    text = replace_once(text, 'wire running=active && !second_command_done && (!done || is_read);',
                        'wire running=active && !transaction_done && (!done || is_read);')
    text = replace_once(text,
        'wire raw_scl=phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;',
        'wire raw_scl=second_command_done ? second_scl : phase!=2 && phase!=4 && phase!=6 && phase!=8 && phase!=10;')
    text = replace_once(text, "wire [5:0] limit=phase==1 ? 6'd39 :",
                        "wire [5:0] limit=phase==9 ? 6'd12 : phase==1 ? 6'd39 :")
    text = replace_once(text, 'else if(first_controller_running) begin\n            if(age<limit)',
                        'else if(active && !second_command_done) begin\n            if(age<limit)')
    text = replace_once(text, 'wire master_sda=phase>=8 ? controller_bit :',
                        "wire master_sda=second_command_done ? (second_phase==0 || (second_phase==1 && second_age<3) || (second_phase==19 && second_age>=3) || second_phase==20 ? 1'b0 : 1'b1) : phase>=8 ? controller_bit :")
    goals = [line for line in text.splitlines() if line.strip().startswith('cover(second_command_done')]
    # The previous cover spans several lines; remove exactly that statement.
    if len(goals) != 1:
        raise ValueError('Changed next-command cover inventory')
    start = text.index(goals[0])
    end = text.index(';', start)+1
    text = text[:start]+text[end:]
    text = replace_once(text, 'endmodule', PROPERTY+'\nendmodule')
    p.write_text(text)
    p = folder/'proof.sby'
    p.write_text(replace_once(p.read_text(), 'cover: depth 280', 'cover: depth 450'))
    return image, report


def main(stage='all', prepare_only=False):
    out = ROOT/'build/formal_i2c_second_read_wire'
    out.mkdir(parents=True, exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent = json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    names = set(parent['source_sha256']) | {
        'scripts/formal_i2c_second_read_wire.py', 'scripts/ci/phase4_i2c_read_scope_smoke.py', 'scripts/formal_i2c_next_read_command.py',
        'scripts/formal_i2c_native_controller.py', 'scripts/formal_i2c_controller_response.py',
        'scripts/formal_i2c_first_ack.py', 'scripts/formal_task_checkpoint.py',
        'scripts/formal_task_runtime.py', '.github/workflows/i2c-second-read-wire.yaml',
        'docs/reports/phase4_i2c_cold_interface.json'}
    context = context_inputs(parent)
    names.update(context['bound_input_paths'])
    before = {n: sha(ROOT/n) for n in sorted(names)}
    native = out/'native'
    image, _ = prepare(native)
    check_direct_graph(native, context)
    provenance = dict(ci_run=os.environ.get('GITHUB_RUN_ID'), source_revision=os.environ.get('GITHUB_SHA'), source_context=context)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before, stage=stage,
        accepted=False, **provenance), indent=2)+'\n')
    if prepare_only:
        print('Native two-byte read/NACK/STOP/idle transaction prepared; no solver acceptance')
        return
    fixed = out/'fixed-source'
    shutil.copytree(native, fixed, dirs_exist_ok=True)
    p = fixed/'service.sv'
    p.write_text(replace_once(p.read_text(), '(* anyconst *) reg [7:0] address;',
        f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))
    proofs, controls = {}, {}
    if stage in ['all', 'witness']:
        proofs['reachable'] = run_checkpoint('proof.sby', fixed, 'reachable', out/'reachable', 'PASS', 'smtbmc z3', timeout_seconds=1200)
    if stage in ['all', 'induction']:
        proofs['safety'] = run_checkpoint('proof.sby', native, 'safety', out/'safety', 'PASS', 'smtbmc z3', timeout_seconds=1800, require_induction=True)
    if stage == 'diagnostic':
        p = fixed/'proof.sby'
        config = replace_once(p.read_text(), 'proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 450')
        p.write_text(replace_once(config, 'proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'))
        proofs['diagnostic'] = run_checkpoint('proof.sby', fixed, 'safety', out/'diagnostic', 'PASS', 'smtbmc z3', timeout_seconds=1200)
    if stage in ['all', 'controls']:
        for name, old, new in [
            ('wrong_second_tx_bit', '.tx_data(heads[87:72])', ".tx_data(heads[87:72] ^ (controller_done ? 16'd1 : 16'd0))"),
            ('corrupt_later_cache', 'memory_data<=initial_word(memory_addr);', "memory_data<=initial_word(memory_addr) ^ (memory_addr==34 ? 16'd1 : 16'd0);"),
            ('blocked_second_nack', '.in_avail(available[3:2])', '.in_avail({available[3] && !second_command_done,available[2]})'),
            ('blocked_stop_delivery', '.in_avail(available[3:2])', '.in_avail({available[3] && !second_wire_done,available[2]})')]:
            fault = out/(name+'-source')
            shutil.copytree(fixed, fault, dirs_exist_ok=True)
            p = fault/'service.sv'
            p.write_text(replace_once(p.read_text(), old, new))
            p = fault/'proof.sby'
            config = replace_once(p.read_text(), 'proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 450')
            p.write_text(replace_once(config, 'proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.'))
            controls[name] = run_checkpoint('proof.sby', fault, 'safety', out/name, 'FAIL', 'smtbmc z3', timeout_seconds=1200)
    if before != {n: sha(ROOT/n) for n in before}:
        raise ValueError('Changed second-wire sources during run')
    (out/('result.json' if stage == 'all' else 'stage-'+stage+'.json')).write_text(json.dumps(dict(
        source_sha256=before, stage=stage, proofs=proofs, mutation_controls=controls, **provenance,
        accepted=False, phase4_gate_complete=False,
        scope='Research native cold START/address/ACK/two FF read bytes/controller ACK then NACK/STOP and idle, fourteen real read-only SRAM requests, native STOP multicast to L1 and guard, actual final M_IDLE and drained inputs. First controller ACK stays high through command delivery plus four clocks; second data/NACK phases at least eight clocks, SDA release three clocks after the first fall. STOP setup/high phases eight clocks and idle deadline24 clocks. Arbitrary pauses in safety. Fixed two-byte transaction only; no warm/repeated/write/error recovery, arbitrary SRAM contents or whole L5b acceptance.'), indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prepare-only', action='store_true')
    p.add_argument('--stage', choices=['all', 'witness', 'diagnostic', 'induction', 'controls'], default='all')
    args = p.parse_args()
    main(args.stage, args.prepare_only)
