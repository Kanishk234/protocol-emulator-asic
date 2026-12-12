#!/usr/bin/env python3
"""Research: real L1 ACK reply reaches native U0 TX for the next read byte."""
import argparse
import json
import os
import re
import shutil
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_native_controller import prepare as native_controller,ENDPOINT
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

PROPERTY='''
    reg [2:0] command_count=0;
    reg waiting_reply=0,saw_native_reply=0,saw_l0_reply=0;
    reg [3:0] reply_age=0;
    reg [17:0] native_reply_word=0,l0_reply_word=0,next_command_word=0;
    always @(posedge clk) begin
        if(!active) begin
            command_count<=0;waiting_reply<=0;reply_age<=0;
            second_command_done<=0;saw_native_reply<=0;saw_l0_reply<=0;
            native_reply_word<=0;l0_reply_word<=0;next_command_word<=0;
        end else begin
            assert(command_count<=3);
            if(!controller_done) assert(!waiting_reply && reply_age==0 && !saw_native_reply && !saw_l0_reply);
            if(!controller_done) assert(!second_command_done);
            if(second_command_done) begin
                assert(controller_done && waiting_reply && command_count==3 && saw_native_reply && saw_l0_reply);
                assert(next_command_word=={`TRW_TAG_DATA,16'h70ff});
            end
            if(!controller_done) assert(command_count==(second_command_seen ? 3'd2 : command_seen ? 3'd1 : 3'd0));
            if(controller_done && !second_command_done) assert(waiting_reply && reply_age>=1 && reply_age<=8);
            if(running && done && !controller_done && memory_take[1]) begin
                assert(heads[71:54]=={`TRW_TAG_DATA,16'd0});
                waiting_reply<=1;reply_age<=1;
            end else if(waiting_reply && !second_command_done && reply_age<15) reply_age<=reply_age+1'b1;
            if(running && controller_done) begin
                if(memory_valid[0] && !memory_seq[0]) begin
                    assert(memory_token[17:0]=={`TRW_TAG_DATA,16'hff});
                    saw_native_reply<=1;
                    native_reply_word<=memory_token[17:0];
                end
                if(lane_take[1]) begin
                    assert(memory_valid[0] && !memory_seq[0] && heads[35:18]=={`TRW_TAG_DATA,16'hff});
                    assert(!saw_l0_reply);saw_l0_reply<=1;
                    l0_reply_word<=heads[35:18];
                end
            end
            if(running && command_take) begin
                assert(command_count<3);
                assert(heads[89:72]=={`TRW_TAG_DATA,(command_count==0 ? 16'd0 : 16'h70ff)});
                command_count<=command_count+1'b1;
                if(command_count==2) begin
                    assert(controller_done && saw_native_reply && saw_l0_reply && waiting_reply && reply_age<=8);
                    second_command_done<=1;
                    next_command_word<=heads[89:72];
                end
            end
        end
        cover(second_command_done && command_count==3 && saw_native_reply && saw_l0_reply &&
            controller_done && received_controller=={`TRW_TAG_DATA,16'd0} &&
            native_reply_word=={`TRW_TAG_DATA,16'hff} && l0_reply_word=={`TRW_TAG_DATA,16'hff} &&
            next_command_word=={`TRW_TAG_DATA,16'h70ff} &&
            read_ok && read_value==255 && commands_ok && wire_ok && wire_count==9 && wire_address==address && !wire_ack);
    end
'''


def prepare(folder):
    image,report=native_controller(folder)
    p=folder/'service.sv';original=p.read_text()
    text=re.sub(r'\brunning\b','first_controller_running',original)
    text=replace_once(text,'    reg controller_done=0;', '''    reg controller_done=0;
    reg second_command_done=0;
    wire running=active && !second_command_done && (!done || is_read);''')
    text=replace_once(text,'(* anyconst *) reg controller_bit;',"wire controller_bit=1'b0;")
    # Keep the earlier checks through their original controller endpoint,
    # while real native logic and one-clock memory service continue afterward.
    text=text.replace('.live(first_controller_running)','.live(running)').replace('.run(first_controller_running)','.run(running)')
    start=text.index('    function [15:0] initial_word;');stop=text.index('    reg [`TRW_SLOT_BITS-1:0] memory_image',start)
    block=text[start:stop]
    if block.count('if(first_controller_running)')!=1:raise ValueError('Changed SRAM service boundary')
    text=text[:start]+block.replace('if(first_controller_running)','if(running)')+text[stop:]
    text=replace_once(text,ENDPOINT,ENDPOINT.replace('if(active) begin','if(active && !controller_done) begin',1))
    goals=[line for line in text.splitlines() if line.strip().startswith('cover(controller_done')]
    if len(goals)!=2:raise ValueError('Changed original controller cover inventory')
    text='\n'.join(line for line in text.splitlines() if line not in goals)+'\n'
    text=replace_once(text,'endmodule',PROPERTY+'\nendmodule');p.write_text(text)
    if 'assign memory_take=' in text or 'memory_boundary(' in text:raise ValueError('Non-native memory cut remains')
    return image,report


def main(stage='all',prepare_only=False):
    out=ROOT/'build/formal_i2c_next_read_command';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_next_read_command.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_controller_response.py',
        'scripts/formal_i2c_first_ack.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/i2c-next-read-command.yaml','docs/reports/phase4_i2c_cold_interface.json'}
    context = context_inputs(parent)
    names.update(context['bound_input_paths'])
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';image,_=prepare(native)
    check_direct_graph(native,context)
    provenance=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),source_context=context)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,stage=stage,accepted=False,**provenance),indent=2)+'\n')
    if prepare_only:
        print('Actual ACK->L1 reply->fabric/L0->native second-read command prepared; no acceptance')
        return
    fixed=out/'fixed-source';shutil.copytree(native,fixed,dirs_exist_ok=True)
    p=fixed/'service.sv';p.write_text(replace_once(p.read_text(),'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))
    proofs={};controls={}
    if stage in ['all','witness']:proofs['reachable']=run_checkpoint('proof.sby',fixed,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    if stage in ['all','induction']:proofs['safety']=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=1800,require_induction=True)
    if stage=='diagnostic':
        p=fixed/'proof.sby';c=p.read_text();c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 250')
        c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.');p.write_text(c)
        proofs['diagnostic']=run_checkpoint('proof.sby',fixed,'safety',out/'diagnostic','PASS','smtbmc z3',timeout_seconds=900)
    if stage in ['all','controls']:
        for name,old,new in [
            ('block_l0_reply','.in_avail(available[1:0])',".in_avail({available[1] && !controller_done,available[0]})"),
            ('wrong_l0_reply','.in_head(heads[35:0])',".in_head(controller_done ? (heads[35:0] ^ (36'd1 << 18)) : heads[35:0])")]:
            fault=out/(name+'-source');shutil.copytree(fixed,fault,dirs_exist_ok=True)
            p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
            p=fault/'proof.sby';c=p.read_text();c=replace_once(c,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 280')
            c=replace_once(c,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.');p.write_text(c)
            controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed next-read sources')
    (out/('result.json' if stage=='all' else 'stage-'+stage+'.json')).write_text(json.dumps(dict(
        source_sha256=before,stage=stage,proofs=proofs,mutation_controls=controls,**provenance,
        accepted=False,phase4_gate_complete=False,
        scope='Actual native compiled L1/SRAM, controller ACK and next cached FF through full fabric/L0 to native U0 TX70FF command, at most8 observer clocks after actual L1 ACK take. Master pauses after first controller endpoint; no second byte wire clocks, arbitrary payloads/warm/writes/recovery or whole L5b acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--stage',choices=['all','witness','diagnostic','induction','controls'],default='all')
    a=p.parse_args();main(a.stage,a.prepare_only)
