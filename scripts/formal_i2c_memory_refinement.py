#!/usr/bin/env python3
"""Check native L1 against the actual cold wire proof's memory boundary.

Cold first-read interface refinement only; not whole I2C acceptance.
"""
import argparse
import json
import re
import shutil
from formal_channels import ROOT,sha
from formal_i2c_advance_read import prepare as advance
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def boundary_text(wire):
    start=wire.index('    // Cold native-L1 interface theorem:')
    end=wire.index('    reg prior_memory_release=0',start)
    text=wire[start:end]
    text=replace_once(text,'(* anyseq *) reg more_response;',"wire more_response=1'b0;")
    text=replace_once(text,'(* anyseq *) reg [17:0] more_word;',"wire [17:0] more_word=18'd0;")
    text=replace_once(text,'running && available[3]','running && pending')
    text=replace_once(text,'released[6]','release_mask[0]')
    names=['memory_stage','response_due','first_reply_published','first_cache_consumed',
        'more_response','more_word','memory_free','first_reply','memory_request',
        'memory_take','memory_valid','memory_seq','memory_load','memory_token','memory_boundary']
    return re.sub(r'\b('+ '|'.join(names)+r')\b',lambda m:'boundary_'+m[0],text)


PROPERTY='''
    reg bridge_wait=0,bridge_returned=0;
    reg [5:0] bridge_age=0;
    always @(posedge clk) begin
        if(!active) begin
            boundary_memory_stage<=0;boundary_response_due<=0;
            boundary_first_reply_published<=0;
            bridge_wait<=0;bridge_returned<=0;bridge_age<=0;
        end else begin
            boundary_response_due<=0;
            if(pending) begin
                boundary_memory_stage<=boundary_memory_stage+1'b1;
                if(boundary_memory_stage==1) boundary_response_due<=1;
            end
            if(boundary_first_reply) begin
                assert(boundary_memory_free);
                boundary_first_reply_published<=1;
            end
            assert(boundary_memory_stage==stage);
            assert(memory_take==boundary_memory_take);
            assert(memory_valid==boundary_memory_valid);
            assert(memory_seq==boundary_memory_seq);
            assert(memory_load==boundary_memory_load);
            if(memory_valid[0]) assert(memory_token[17:0]==boundary_memory_token[17:0]);
            if(bridge_wait) assert(bridge_age<=40);
            if(pending && memory_take[1] && stage==1) begin
                bridge_wait<=1;bridge_age<=1;
            end else if(bridge_wait && complete) begin
                bridge_wait<=0;bridge_returned<=1;
            end else if(bridge_wait && bridge_age<63) bridge_age<=bridge_age+1'b1;
        end
    end
'''


def prepare(folder):
    image=advance(folder)
    template=folder.parent/'wire-boundary-template';owners(template)
    block=boundary_text((template/'service.sv').read_text())
    extension='''
    wire [1:0] boundary_memory_take,boundary_memory_valid,boundary_memory_seq,boundary_memory_load;
    wire [35:0] boundary_memory_token;
'''+block+PROPERTY
    p=folder/'service.sv';original=p.read_text()
    text=replace_once(original,'endmodule',extension+'\nendmodule')
    goal="complete && bridge_returned && debug_regs==64'h000000ff00ff0001 && debug_rpc==304 && !debug_rir_valid && "
    if text.count('cover(complete && ')!=2:raise ValueError('Changed native advance cover inventory')
    text=text.replace('cover(complete && ','cover('+goal)
    restored=text.replace('cover('+goal,'cover(complete && ')
    if replace_once(restored,extension+'\n','')!=original:raise ValueError('Changed native advance graph/oracle')
    p.write_text(text)
    shutil.copyfile(ROOT/'src/trw_chan_prod.v',folder/'trw_chan_prod.v')
    p=folder/'proof.sby';s=p.read_text()
    s=replace_once(s,' trw_alu.v ',' trw_alu.v trw_chan_prod.v ')
    s=replace_once(s,'[files]\n','[files]\ntrw_chan_prod.v\n')
    p.write_text(s)
    return image


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_memory_refinement';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    names={'scripts/formal_i2c_memory_refinement.py','scripts/formal_task_checkpoint.py',
        'scripts/formal_task_runtime.py','src/trw_chan_prod.v'}
    for filename in ['phase4_i2c_advance_read.json','phase4_i2c_wire_memory_window.json']:
        p=ROOT/'docs/reports'/filename;parent=json.loads(p.read_text());names.add(str(p.relative_to(ROOT)))
        for n,h in parent['source_sha256'].items():
            if sha(ROOT/n)!=h:raise ValueError('Changed refinement prerequisite: '+n)
            names.add(n)
    review_path=ROOT/'docs/reports/phase4_i2c_wire_memory_window_review.json'
    review=json.loads(review_path.read_text())
    if review.get('wire_memory_service_window_accepted') is not True or review['proof_receipt_sha256']!=sha(ROOT/'docs/reports/phase4_i2c_wire_memory_window.json'):
        raise ValueError('Unaccepted wire interface prerequisite')
    names.add(str(review_path.relative_to(ROOT)))
    for n,h in review['decoder_source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed wire interface reviewer: '+n)
        names.add(n)
    before={n:sha(ROOT/n) for n in sorted(names)}
    folder=out/'native';prepare(folder)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Native L1 versus exact wire-boundary behavior prepared; no refinement accepted')
        return
    proofs={t:run_checkpoint('proof.sby',folder,t,out/t,'PASS',e,timeout_seconds=900)
        for t,e in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [
        ('wrong_boundary_word',"{`TRW_TAG_DATA,16'h00ff}","{`TRW_TAG_DATA,16'h00fe}"),
        ('blocked_boundary_take','boundary_memory_take={running && pending,',"boundary_memory_take={1'b0,")]:
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        p=fault/'service.sv';p.write_text(replace_once(p.read_text(),old,new))
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 96').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed refinement proof inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,
        mutation_controls=controls,independent_review_pending=True,phase4_gate_complete=False,
        scope='Actual cold compiled L1 and one-clock read-only SRAM/four-clock grants versus the exact cold wire proof boundary, choosing admissible no-later-response behavior. Same CTRL3009/read-direction token gaps and monotone release: input takes, output valid/sequence/load and active O0 payload agree forever, with actual first-cache advance returning within40 clocks. No additional input, warm/repeated transactions, controller ACK/NACK delivery, writes/recovery or whole L5b composition.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
