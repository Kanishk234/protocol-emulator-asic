#!/usr/bin/env python3
"""Prove a native read/cache-return service deadline after actual token take."""
import argparse
import json
from formal_channels import ROOT,sha
from formal_i2c_read_followup import prepare as followup
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

DEADLINE=40
PROPERTY='''
    reg [1:0] requested_returns=0,completed_returns=0;
    reg return_pending=0;
    reg [5:0] service_age=0;
    wire read_request=pending && memory_take[1] && (stage==1 || stage==2);
    wire native_return=(requested_returns==1 || requested_returns==2) &&
        reads==(requested_returns==1 ? 7 : 14) &&
        debug_regs==(requested_returns==1 ? 64'h000000ff00ff0001 : 64'h000000ff00ff0002) &&
        (debug_state==7 || debug_state==0) && debug_flags==0 && debug_rpc==304 && !debug_rir_valid;
    always @(posedge clk) begin
        if(!active) begin
            requested_returns<=0;completed_returns<=0;return_pending<=0;service_age<=0;
        end else begin
            assert(requested_returns<=2 && completed_returns<=requested_returns);
            if(read_request && return_pending) assert(native_return);
            if(return_pending) assert(service_age<=@BOUND@);
            if(return_pending && native_return) completed_returns<=completed_returns+1'b1;
            if(read_request) begin
                requested_returns<=requested_returns+1'b1;
                return_pending<=1;
                service_age<=1;
            end else if(return_pending && native_return) begin
                return_pending<=0;
            end else if(return_pending && service_age<63) service_age<=service_age+1'b1;
        end
    end
'''.replace('@BOUND@',str(DEADLINE))


def prepare(folder):
    image=followup(folder)
    p=folder/'service.sv';original=p.read_text()
    text=replace_once(original,'endmodule',PROPERTY+'\nendmodule')
    if text.count('cover(complete && queued_ack')!=2:raise ValueError('Changed native followup covers')
    text=text.replace('cover(complete && queued_ack','cover(complete && completed_returns==2 && queued_ack')
    # Preserve every existing native assertion/assumption and add a deadline.
    restored=text.replace('cover(complete && completed_returns==2 && queued_ack','cover(complete && queued_ack')
    if replace_once(restored,PROPERTY+'\n','')!=original:raise ValueError('Changed underlying followup oracle')
    p.write_text(text)
    return image


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_cache_deadline';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    receipt=ROOT/'docs/reports/phase4_i2c_read_followup.json'
    parent=json.loads(receipt.read_text())
    review_path=ROOT/'docs/reports/phase4_i2c_read_followup_review.json'
    review=json.loads(review_path.read_text())
    if review.get('native_l1_read_followup_accepted') is not True or review.get('proof_receipt_sha256')!=sha(receipt):
        raise ValueError('Unreviewed native followup prerequisite')
    for n,h in review['decoder_source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native followup decoder: '+n)
    for n,h in parent['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native followup prerequisite: '+n)
    names=set(parent['source_sha256'])|set(review['decoder_source_sha256'])|{
        'scripts/formal_i2c_cache_deadline.py',str(receipt.relative_to(ROOT)),str(review_path.relative_to(ROOT))}
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';prepare(folder)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Native return deadline prepared; no timing theorem accepted')
        return
    proofs={t:run_checkpoint('proof.sby',folder,t,out/t,'PASS',e,timeout_seconds=900)
        for t,e in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [
        ('too_short',f'assert(service_age<={DEADLINE});','assert(service_age<=1);'),
        ('starved_grants','.my_slot(rotation==1)',".my_slot(1'b0)")]:
        fault=out/(name+'-source');prepare(fault)
        p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 128').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed cache deadline inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,
        mutation_controls=controls,return_deadline_clocks=DEADLINE,independent_review_pending=True,
        scope='Native cold compiled L1, first read and queued read ACK: actual pointer/cache/routine return within forty observed clocks of each accepted read token. Original supplied-token/output-release, read-only one-clock SRAM and four-clock grant premises. Excludes waiting for input delivery/output credit before token acceptance. No wire/fabric timing composition, writes, arbitrary memory, recovery or complete L5b.',phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare-only',action='store_true')
    main(parser.parse_args().prepare_only)
