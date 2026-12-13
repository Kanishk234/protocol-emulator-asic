#!/usr/bin/env python3
"""Bounded complete cold native write for every pointer/data byte pair."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_write_transaction import prepare as original
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

HEADER='''
    @PAYLOADS@
    wire [7:0] write_page_index=(write_pointer+8'd1)&8'd7;
    wire [7:0] write_next_pointer=(write_pointer&8'hf8)|write_page_index;
    wire [8:0] write_address=9'd32+{1'b0,write_pointer};
    wire [8:0] write_next_address=9'd32+{1'b0,write_next_pointer};
    wire [63:0] write_final_regs={16'h00f8,8'd0,write_page_index,16'h00ff,8'd0,write_next_pointer};
    // Fixed complete schedule must actually finish for every symbolic pair.
    always @(posedge clk) if(active && tnow==16'd640) assert(write_done);
'''


def prepare(folder,pointer=None,data=None):
    if (pointer is None)!=(data is None):raise ValueError('Supply both fixed payload bytes or neither')
    if pointer is not None and not (0<=pointer<=255 and 0<=data<=255):raise ValueError('Payload outside byte range')
    image,report=original(folder)
    if image['sram'][32:288]!=[255]*256:raise ValueError('Changed256-byte initial FF memory region')
    for p in range(256):
        n=(p&248)|((p+1)&7)
        if n==p or n//8!=p//8 or not 32<=32+n<288:raise ValueError('Invalid independent page-wrap oracle')
    p=folder/'service.sv';text=p.read_text()
    for old,new in [("16'h07a5",'{write_pointer,write_data}'),("16'ha5","{8'd0,write_data}"),
                    ("16'h07","{8'd0,write_pointer}"),("8'h07",'write_pointer'),("8'ha5",'write_data'),
                    ('memory_addr==39','memory_addr==write_address'),('memory_addr==32','memory_addr==write_next_address'),
                    ("64'h00f8000000ff0000",'write_final_regs')]:
        if old not in text:raise ValueError('Changed generic-write specialization anchor: '+old)
        text=text.replace(old,new)
    payloads='(* anyconst *) reg [7:0] write_pointer,write_data;' if pointer is None else f"wire [7:0] write_pointer=8'd{pointer},write_data=8'd{data};"
    text=replace_once(text,'    reg write_done=0,stored_valid=0;',HEADER.replace('@PAYLOADS@',payloads)+'\n    reg write_done=0,stored_valid=0;')
    text=replace_once(text,'(* anyseq *) reg advance;',"wire advance=1'b1;")
    p.write_text(text)
    p=folder/'proof.sby';p.write_text(replace_once(p.read_text(),'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 650'))
    return image,report


def main(task,prepare_only=False):
    out=ROOT/'build/formal_i2c_generic_write'/task;out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    paths=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_cold_interface.json','.github/workflows/i2c-generic-write.yaml'}
    before={n:sha(ROOT/n) for n in sorted(paths)}
    native=out/'native';image,report=prepare(native);check_direct_graph(native,context)
    # This graph deliberately fixes advance in both safety and witness: it is
    # bounded complete-schedule verification, not arbitrary-paused induction.
    inputs=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),
        source_sha256=before,source_context=context,task=task,accepted=False,
        schedule='fixed admissible phases; all65536 pointer/data pairs symbolic; completion required by tnow640',bound_clocks=650)
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    expect='PASS'
    if task=='wrong_store':
        p=native/'trw_lane.v';p.write_text(replace_once(p.read_text(),'assign mem_wdata = acc_wd;',"assign mem_wdata = acc_wd ^ 16'd1;"));expect='FAIL'
    result=run_checkpoint('proof.sby',native,'safety',out/'safety',expect,'smtbmc z3',timeout_seconds=7200)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Generic write inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,result=result,compiler_report=report,phase4_gate_complete=False,
        scope='Research650-clock complete cold native A0/pointer/data/ACK/page-wrap/STOP with all8-bit pointer/data values, actual lanes/fabric/owners/pins and literal one-clock SRAM plus one mutable EEPROM word. Explicit completion deadline. Fixed peer schedule/initial FF/static configuration. Not unbounded, warm/repeated/queued/multiwrite/read/recovery or full L5b.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--task',choices=['bounded','wrong_store'],required=True);p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();main(a.task,a.prepare_only)
