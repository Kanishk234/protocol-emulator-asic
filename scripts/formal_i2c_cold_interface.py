#!/usr/bin/env python3
"""Discharge unused-head/clock and actual wire input-spacing cut premises."""
import argparse
import json
import shutil
from formal_channels import ROOT,sha
from formal_i2c_memory_refinement import prepare as native_prepare
from formal_i2c_wire_memory_window import prepare as wire_prepare
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

NATIVE='''
    // The full fabric may expose arbitrary heads on unavailable input ports.
    (* anyseq *) reg [35:0] unavailable_heads;
    reg saw_unused_head=0;
    reg [15:0] actual_wire_time=0;
    always @(posedge clk) begin
        if(!rst_n) actual_wire_time<=0;
        else actual_wire_time<=actual_wire_time+1'b1;
        if(!active) saw_unused_head<=0;
        else begin
            assert(actual_wire_time[1:0]==rotation);
            if(!pending && unavailable_heads!=0) saw_unused_head<=1;
        end
    end
'''

WIRE='''
    reg [1:0] input_gap=0;
    always @(posedge clk) begin
        if(!active) input_gap<=0;
        else if(is_read) begin
            assert(!available[2]);
            // Retain the proved START-history relation during induction.
            assert(input_gap==(start_age<6 ? 0 : start_age<8 ? start_age-5 : 3));
            if(running && memory_take[1] && delivered_inputs==0) input_gap<=1;
            else if(input_gap!=0 && input_gap<3) input_gap<=input_gap+1'b1;
            if(running && memory_take[1] && delivered_inputs==1) assert(input_gap>=2);
        end
    end
'''


def prepare_native(folder):
    image=native_prepare(folder)
    p=folder/'service.sv';s=p.read_text()
    s=replace_once(s,'.in_head({token,18\'d0})',
        ".in_head({(pending ? token : unavailable_heads[35:18]),unavailable_heads[17:0]})")
    s=replace_once(s,'endmodule',NATIVE+'\nendmodule')
    if s.count('cover(complete && bridge_returned && ')!=2:raise ValueError('Changed native refinement covers')
    s=s.replace('cover(complete && bridge_returned && ','cover(complete && bridge_returned && saw_unused_head && ')
    p.write_text(s)
    return image


def prepare_wire(folder):
    image,report=wire_prepare(folder)
    p=folder/'service.sv';original=p.read_text()
    s=replace_once(original,'endmodule',WIRE+'\nendmodule')
    if replace_once(s,WIRE+'\n','')!=original:raise ValueError('Changed existing wire graph/oracle')
    p.write_text(s)
    return image,report


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_cold_interface';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    names={'scripts/formal_i2c_cold_interface.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py'}
    for filename,flag in [('phase4_i2c_memory_refinement','native_l1_cold_interface_refinement_accepted'),
                          ('phase4_i2c_wire_memory_window','wire_memory_service_window_accepted')]:
        p=ROOT/'docs/reports'/(filename+'.json');r=ROOT/'docs/reports'/(filename+'_review.json')
        proof=json.loads(p.read_text());review=json.loads(r.read_text())
        if review.get(flag) is not True or review['proof_receipt_sha256']!=sha(p):raise ValueError('Unaccepted cold interface prerequisite')
        for n,h in dict(proof['source_sha256'],**review['decoder_source_sha256']).items():
            if sha(ROOT/n)!=h:raise ValueError('Changed cold interface prerequisite: '+n)
            names.add(n)
        names.update([str(p.relative_to(ROOT)),str(r.relative_to(ROOT))])
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';prepare_native(native)
    wire=out/'wire';image,_=prepare_wire(wire)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Arbitrary unavailable heads/clock phase and actual wire gap premises prepared; no composition accepted')
        return
    proofs={}
    proofs['native_safety']=run_checkpoint('proof.sby',native,'safety',out/'native_safety','PASS','abc pdr',timeout_seconds=900)
    proofs['native_reachable']=run_checkpoint('proof.sby',native,'reachable',out/'native_reachable','PASS','smtbmc z3',timeout_seconds=900)
    proofs['wire_safety']=run_checkpoint('proof.sby',wire,'safety',out/'wire_safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    cover=out/'wire-cover-source';shutil.copytree(wire,cover,dirs_exist_ok=True)
    p=cover/'service.sv';s=p.read_text()
    s=replace_once(s,'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};")
    goals=[line for line in s.splitlines() if line.strip().startswith('cover(done')]
    if len(goals)!=3:raise ValueError('Changed wire cover inventory')
    s='\n'.join(line for line in s.splitlines() if line not in goals or line.strip().startswith('cover(done && is_read'))+'\n'
    s=replace_once(s,'cover(done && is_read','cover(input_gap>=2 && ctrl_seen && direction_seen && direction_age>=48 && done && is_read')
    p.write_text(s)
    proofs['wire_reachable']=run_checkpoint('proof.sby',cover,'reachable',out/'wire_reachable','PASS','smtbmc z3',timeout_seconds=900)
    controls={}
    for name,source,old,new,depth in [
        ('wrong_native_boundary',native,"{`TRW_TAG_DATA,16'h00ff}","{`TRW_TAG_DATA,16'h00fe}",96),
        ('erase_input_gap',wire,"input_gap<=input_gap+1'b1;","input_gap<=0;",230)]:
        fault=out/(name+'-source');shutil.copytree(source,fault,dirs_exist_ok=True)
        p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text()
        if source==native:s=s.replace('proof: mode prove',f'proof: mode bmc\nproof: depth {depth}').replace('proof: abc pdr','proof: smtbmc z3')
        else:
            s=replace_once(s,'proof: mode prove\nproof: depth 32',f'proof: mode bmc\nproof: depth {depth}')
            s=replace_once(s,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed cold interface inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,mutation_controls=controls,
        independent_review_pending=True,phase4_gate_complete=False,
        scope='Cold read cut premises: native L1 refinement with arbitrary heads on unavailable ports and same four-clock grant phase as the actual reset/time counter; wire graph asserts no L1.I0 input and >=2 clocks between CTRL/read consumption. Existing first-read return/boundary/wire assertions retained. Needs independent review and checked cut mapping before any composed first-byte claim. No whole I2C, later controller transactions, writes/recovery or L5b acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
