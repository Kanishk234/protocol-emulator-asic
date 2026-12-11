#!/usr/bin/env python3
"""Prove cold memory-service cut premises on the extended controller schedule."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_controller_response import prepare as controller
from formal_i2c_wire_memory_window import PROPERTY
from formal_i2c_cold_interface import WIRE
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


EXTRA='''
    always @(posedge clk) if(active && is_read) begin
        // START history remains true after the earlier prefix checker ends.
        if(phase>=2) assert(start_age==31);
        if(running && done && memory_take[1]) begin
            assert(delivered_inputs==2 && ctrl_seen && direction_seen);
            assert(direction_age>=48 && input_gap>=2 && released[6]);
            assert(!available[2] && heads[71:54]=={`TRW_TAG_DATA,15'd0,controller_bit});
        end
    end
'''


def prepare(folder):
    image,report=controller(folder)
    # Track only the original CTRL/direction prefix, then retain its proved
    # history while the real controller response is delivered. No output,
    # memory-lane readiness or counter value is supplied as an assumption.
    prefix=PROPERTY.replace('running','prefix_running')+WIRE.replace('running','prefix_running')
    p=folder/'service.sv';text=p.read_text()
    text=replace_once(text,'endmodule',prefix+EXTRA+'\nendmodule')
    text=replace_once(text,'cover(controller_done && !controller_bit',
        'cover(direction_age>=48 && input_gap>=2 && controller_done && !controller_bit')
    text=replace_once(text,'cover(controller_done && controller_bit',
        'cover(direction_age>=48 && input_gap>=2 && controller_done && controller_bit')
    p.write_text(text)
    return image,report


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_controller_window';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    p=ROOT/'docs/reports/phase4_i2c_controller_response.json'
    r=ROOT/'docs/reports/phase4_i2c_controller_response_review.json'
    parent=json.loads(p.read_text());review=json.loads(r.read_text())
    if review.get('controller_wire_delivery_accepted') is not True or review['proof_receipt_sha256']!=sha(p):
        raise ValueError('Unaccepted controller-wire prerequisite')
    names=set(parent['source_sha256'])|set(review['decoder_source_sha256'])|{
        'scripts/formal_i2c_controller_window.py','scripts/formal_i2c_wire_memory_window.py',
        'scripts/formal_i2c_cold_interface.py','.github/workflows/i2c-controller-window.yaml',
        str(p.relative_to(ROOT)),str(r.relative_to(ROOT))}
    for n,h in dict(parent['source_sha256'],**review['decoder_source_sha256']).items():
        if sha(ROOT/n)!=h:raise ValueError('Changed controller-window prerequisite: '+n)
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';image,_=prepare(native)
    provenance=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'))
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False,**provenance),indent=2)+'\n')
    if prepare_only:
        print('Extended controller-wire48-clock window and native-ready input premises prepared; no acceptance')
        return
    safety=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=1800,require_induction=True)
    cover=out/'cover-source';shutil.copytree(native,cover,dirs_exist_ok=True)
    p=cover/'service.sv';p.write_text(replace_once(p.read_text(),'(* anyconst *) reg [7:0] address;',
        f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))
    reachable=run_checkpoint('proof.sby',cover,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    fault=out/'erase_direction_age-source';shutil.copytree(cover,fault,dirs_exist_ok=True)
    p=fault/'service.sv';p.write_text(replace_once(p.read_text(),
        "direction_age<=direction_age+1'b1;","direction_age<=0;"))
    p=fault/'proof.sby';text=p.read_text()
    text=replace_once(text,'proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 280')
    text=replace_once(text,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
    p.write_text(text)
    control=run_checkpoint('proof.sby',fault,'safety',out/'erase_direction_age','FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed controller-window sources')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,
        proofs=dict(safety=safety,reachable=reachable),mutation_controls=dict(erase_direction_age=control),
        **provenance,accepted=False,phase4_gate_complete=False,
        scope='Extended actual controller-wire schedule with reduced cold L1 boundary: asserted CTRL/read spacing, absent intervening inputs, at least48 service clocks and actual release before controller ACK/NACK take. Preserves accepted wire/data/delivery oracles. No standalone whole-I2C acceptance: native cut mapping and witness review still required.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
