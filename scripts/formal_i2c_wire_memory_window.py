#!/usr/bin/env python3
"""Prove actual cold wire/fabric input discipline and a memory service window.

Retains the accepted cold-L1 reduction; this discharges interface premises,
not the whole native-memory/wire composition.
"""
import argparse
import json
import shutil
from formal_channels import ROOT,sha
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

WINDOW=48
PROPERTY='''
    reg [1:0] delivered_inputs=0;
    reg ctrl_seen=0,direction_seen=0;
    reg [6:0] direction_age=0;
    reg window_previous_release=0,window_previous_seq=0;
    // These are asserted relations, not assumptions. They preserve the
    // existing interface observer's history across the ACK/read boundary.
    wire [6:0] wire_phase_age=age>=3 ? 7'd3 : {1'b0,age};
    wire [6:0] read_wire_progress={1'b0,read_index,3'b000}+
        (phase==6 ? wire_phase_age : phase==7 ? 7'd4+wire_phase_age : 7'd8);
    always @(posedge clk) begin
        window_previous_release<=released[6];window_previous_seq<=memory_seq[0];
        if(!active) begin
            delivered_inputs<=0;ctrl_seen<=0;direction_seen<=0;direction_age<=0;
        end else if(is_read) begin
            assert(delivered_inputs==memory_stage);
            assert(ctrl_seen==(delivered_inputs>=1));
            assert(direction_seen==(delivered_inputs==2));
            if(phase>=6) begin
                assert(ctrl_seen && direction_seen && delivered_inputs==2);
                assert(direction_age>=read_wire_progress);
            end
            if(running && memory_take[1]) begin
                assert(delivered_inputs<2);
                if(delivered_inputs==0) begin
                    assert(heads[71:54]=={`TRW_TAG_CTRL,16'h3009});
                    ctrl_seen<=heads[71:54]=={`TRW_TAG_CTRL,16'h3009};
                end else begin
                    assert(heads[71:54]=={`TRW_TAG_DATA,16'd1});
                    direction_seen<=heads[71:54]=={`TRW_TAG_DATA,16'd1};
                    direction_age<=0;
                end
                delivered_inputs<=delivered_inputs+1'b1;
            end else if(direction_seen && direction_age<127) direction_age<=direction_age+1'b1;
            // Check actual fabric outputs, including the post-ACK/read interval.
            if(direction_seen && running) begin
                assert(!available[3]);
                if(memory_seq[0]==window_previous_seq)
                    assert(!window_previous_release || released[6]);
            end
            if(done) begin
                assert(ctrl_seen && direction_seen && delivered_inputs==2);
                assert(direction_age>=@WINDOW@);
            end
        end
    end
'''.replace('@WINDOW@',str(WINDOW))


def prepare(folder):
    image,report=owners(folder)
    path=folder/'service.sv';original=path.read_text()
    text=replace_once(original,'endmodule',PROPERTY+'\nendmodule')
    if replace_once(text,PROPERTY+'\n','')!=original:raise ValueError('Changed existing wire graph/oracle')
    path.write_text(text)
    return image,report


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_wire_memory_window';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    p=ROOT/'docs/reports/phase4_i2c_read_pad_owners.json';parent=json.loads(p.read_text())
    for n,h in parent['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed wire prerequisite: '+n)
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_wire_memory_window.py',str(p.relative_to(ROOT))}
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';image,_=prepare(folder)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Actual wire/fabric service-window premises prepared; no composition acceptance')
        return
    safety=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    cover=out/'cover-source';shutil.copytree(folder,cover,dirs_exist_ok=True)
    p=cover/'service.sv';text=p.read_text()
    address=image['lanes']['L0']['k'][1]|1
    text=replace_once(text,'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{address};")
    goals=[line for line in text.splitlines() if line.strip().startswith('cover(done')]
    if len(goals)!=3:raise ValueError('Changed cold wire cover inventory')
    text='\n'.join(line for line in text.splitlines() if line not in goals or line.strip().startswith('cover(done && is_read'))+'\n'
    text=replace_once(text,'cover(done && is_read',f'cover(ctrl_seen && direction_seen && direction_age>={WINDOW} && done && is_read')
    p.write_text(text)
    reachable=run_checkpoint('proof.sby',cover,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    controls={}
    for name,source,old,new in [
        ('erase_window','service.sv',"direction_age<=direction_age+1'b1;","direction_age<=0;"),
        ('publish_own_read','trw_pin_rx.v','wire emit  = done && (!taint || rx_echo);','wire emit  = done;')]:
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        p=fault/source;p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 230')
        s=replace_once(s,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed service-window inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,
        proofs=dict(safety=safety,reachable=reachable),mutation_controls=controls,
        minimum_observer_service_window_clocks=WINDOW,independent_review_pending=True,
        scope='Conditional native RX/TX/compiled L0/fabric/guard/four-unit owners with the previously proved cold-L1 interface reduction. Matching read delivers exactly CTRL3009 then DATA1, no later memory input before first-byte completion, monotone actual release while sequence unchanged, and >=48 observer clocks from direction take to wire end. Original static/timing/cold premises retained. Does not itself replace the L1 reduction or close wire/memory/L5b composition.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare-only',action='store_true')
    main(parser.parse_args().prepare_only)
