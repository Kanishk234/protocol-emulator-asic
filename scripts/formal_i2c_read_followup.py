#!/usr/bin/env python3
"""Native memory lane: queued ACK, second cached reply/advance, then NACK.

Supplied token/release and one-clock read-only SRAM component, not wire proof.
"""
import argparse
import json
from formal_channels import ROOT,sha
from formal_i2c_advance_read import prepare as first_read
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

READS=[2,299,300,301,302,33,303,2,299,300,301,302,34,303]


def prepare(folder):
    image=first_read(folder)
    path=folder/'service.sv';text=path.read_text()
    text=replace_once(text,'reg [1:0] stage=0;','reg [2:0] stage=0;')
    text=replace_once(text,'reg due=0,expected_reply=0;',
        'reg due=0;\n    reg [1:0] expected_reply=0;')
    if text.count('expected_reply')!=6:raise ValueError('Changed reply observer inventory')
    text=text.replace('expected_reply','expected_replies')
    text=replace_once(text,'wire finished=direction ? expected_replies : stage==2;',
        'wire finished=complete;')
    text=replace_once(text,"{`TRW_TAG_DATA,15'd0,direction}",
        "{`TRW_TAG_DATA,15'd0,(stage==1 || stage==3)}")
    text=replace_once(text,'due<=running && pending && stage==1 && direction;',
        'due<=running && pending && memory_take[1] && (stage==1 || stage==2);')
    text=replace_once(text,'if(due) expected_replies<=1;',
        "if(due) expected_replies<=expected_replies+1'b1;")
    text=replace_once(text,'if(!pending && stage<2 && publish) pending<=1;',
        'if(!pending && stage<4 && publish) pending<=1;')
    text=replace_once(text,'if(pending) begin\n                    assert(memory_take[1]);',
        'if(pending && stage<2) assert(memory_take[1]);\n                if(pending && memory_take[1]) begin')
    text=replace_once(text,"assert(memory_valid=={1'b0,expected_replies});",
        "assert(memory_valid=={1'b0,(expected_replies!=0)});\n            assert(expected_replies<=2);")
    text=replace_once(text,"assert(memory_seq=={1'b0,expected_replies});",
        "assert(memory_seq=={1'b0,expected_replies[0]});")
    for condition in ['!release_mask[0]','release_mask[0]']:
        text=replace_once(text,f'cover(complete && {condition});',
            f"cover(complete && queued_ack && expected_replies==2 && memory_valid==1 && memory_seq==0 && memory_token[17:0]=={{`TRW_TAG_DATA,16'hff}} && {condition});")
    text=replace_once(text,'reg [3:0] reads=0;', '''reg [3:0] reads=0;
    reg queued_ack=0;
    always @(posedge clk) if(!active) queued_ack<=0;
        else if(pending && stage==2 && !memory_take[1] && debug_flags[3]) queued_ack<=1;''')
    text=replace_once(text,'wire complete=stage==2 && reads==7 && debug_state==7 && !debug_flags[3];',
        'wire complete=stage==4 && reads==14 && debug_state==0 && !debug_flags[3];')
    text=replace_once(text,'assert(reads<=7);','assert(reads<=14);')
    text=replace_once(text,'assert(debug_regs[15:0]<=1);','assert(debug_regs[15:0]<=2);')
    start=text.index('                case(reads)');end=text.index('                endcase',start)+len('                endcase')
    cases='                case(reads)\n'+''.join(f'                    {i}: assert(memory_addr=={a});\n' for i,a in enumerate(READS))+'                    default: assert(0);\n                endcase'
    text=text[:start]+cases+text[end:]
    text=replace_once(text,"assert(debug_regs==64'h000000ff00ff0001);",
        "assert(debug_regs==64'h000000ff00ff0002);")
    text=replace_once(text,'assert(debug_flags==0 && debug_rpc==304 && !debug_rir_valid);',
        'assert(debug_flags==0 && debug_rpc==304 && !debug_rir_valid);\n                assert(expected_replies==2);')
    path.write_text(text)
    config=folder/'proof.sby';config.write_text(replace_once(config.read_text(),'cover: depth 80','cover: depth 128'))
    return image


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_read_followup';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    p=ROOT/'docs/reports/phase4_i2c_advance_read.json';parent=json.loads(p.read_text())
    for n,h in parent['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed first-advance prerequisite: '+n)
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_read_followup.py',str(p.relative_to(ROOT))}
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';prepare(folder)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Actual compiled L1: CTRL, read direction, queued ACK, then NACK prepared; no solver result')
        return
    proofs={t:run_checkpoint('proof.sby',folder,t,out/t,'PASS',e,timeout_seconds=900)
        for t,e in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [
        ('bad_return','memory_data<=initial_word(memory_addr);',"memory_data<=initial_word(memory_addr) ^ 16'd1;"),
        ('bad_increment',"9'd299: initial_word=16'h0841;","9'd299: initial_word=16'h0842;")]:
        fault=out/(name+'-source');prepare(fault)
        p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 128').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed native followup inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,
        mutation_controls=controls,independent_review_pending=True,phase4_gate_complete=False,
        scope='Cold native compiled L1 with supplied CTRL/read/ACK/NACK tokens, arbitrary publication gaps and monotone output release. ACK may queue while busy/blocked. Two FF replies, fourteen one-clock SRAM accesses, pointer/cache advance twice and NACK return to M_IDLE. Fixed four-clock grant cadence/read-only initial image. No actual wire/fabric ACK delivery, writes, repeated transactions, arbitrary memory payloads, recovery or whole L5b.'),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare-only',action='store_true')
    main(parser.parse_args().prepare_only)
