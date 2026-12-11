#!/usr/bin/env python3
"""Native read return persists while waiting, and a free reply admits ACK."""
import argparse
import json
import shutil
from formal_channels import ROOT,sha
from formal_i2c_read_followup import prepare as followup
from formal_i2c_cold_interface import NATIVE
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

PROPERTY='''
    reg first_returned=0,saw_idle_ready=0,saw_ready_take=0;
    wire native_return=reads==7 && debug_regs==64'h000000ff00ff0001 &&
        debug_state==7 && debug_flags==0 && debug_rpc==304 && !debug_rir_valid;
    always @(posedge clk) begin
        if(!active) begin first_returned<=0;saw_idle_ready<=0;saw_ready_take<=0;end
        else begin
            if(stage==2 && native_return) first_returned<=1;
            if(stage==2 && first_returned) begin
                assert(native_return);
                assert(!memory_en && !memory_we);
                if(release_mask[0]) begin
                    if(!pending) saw_idle_ready<=1;
                    else begin
                        assert(memory_take[1]);
                        if(saw_idle_ready) saw_ready_take<=1;
                    end
                end
            end
        end
    end
'''


def prepare(folder):
    image=followup(folder)
    p=folder/'service.sv';original=p.read_text()
    text=replace_once(original,".in_head({token,18'd0})",
        ".in_head({(pending ? token : unavailable_heads[35:18]),unavailable_heads[17:0]})")
    text=replace_once(text,'endmodule',NATIVE+PROPERTY+'\nendmodule')
    for released in ['!release_mask[0]','release_mask[0]']:
        text=replace_once(text,'endmodule',f'''    always @(posedge clk) begin
    cover(complete && saw_idle_ready && saw_ready_take && saw_unused_head &&
        expected_replies==2 && memory_valid==1 && memory_seq==0 &&
        memory_token[17:0]=={{`TRW_TAG_DATA,16'hff}} &&
        debug_regs==64'h000000ff00ff0002 && debug_flags==0 && debug_rpc==304 && !debug_rir_valid && {released});
    end
endmodule''')
    p.write_text(text)
    return image


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_read_ready';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    p=ROOT/'docs/reports/phase4_i2c_read_followup.json';r=ROOT/'docs/reports/phase4_i2c_read_followup_review.json'
    proof=json.loads(p.read_text());review=json.loads(r.read_text())
    if review.get('native_l1_read_followup_accepted') is not True or review['proof_receipt_sha256']!=sha(p):raise ValueError('Unaccepted native read prerequisite')
    names={'scripts/formal_i2c_read_ready.py','scripts/formal_i2c_cold_interface.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',str(p.relative_to(ROOT)),str(r.relative_to(ROOT))}
    for n,h in dict(proof['source_sha256'],**review['decoder_source_sha256']).items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native readiness prerequisite: '+n)
        names.add(n)
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';prepare(native)
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False),indent=2)+'\n')
    if prepare_only:
        print('Native first-return persistence and late-ACK admission prepared; no acceptance')
        return
    proofs={t:run_checkpoint('proof.sby',native,t,out/t,'PASS',e,timeout_seconds=900)
        for t,e in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name in ['corrupt_return','blocked_ready_take']:
        fault=out/(name+'-source');shutil.copytree(native,fault,dirs_exist_ok=True)
        p=fault/'service.sv';s=p.read_text()
        if name=='corrupt_return':s=replace_once(s,'memory_data<=initial_word(memory_addr);',"memory_data<=initial_word(memory_addr) ^ 16'd1;")
        else:
            s=replace_once(s,'.in_take(memory_take)', '.in_take(unmasked_take)')
            s=replace_once(s,'endmodule', '''    wire [1:0] unmasked_take;
    assign memory_take=(stage==2 && first_returned) ? {1'b0,unmasked_take[0]} : unmasked_take;
endmodule''')
        p.write_text(s)
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 128').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed native readiness inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,mutation_controls=controls,
        independent_review_pending=True,phase4_gate_complete=False,
        scope='Actual compiled cold L1 CTRL/read/ACK/NACK under read-only initial SRAM, one-clock returns/four-clock grants and monotone release, now with arbitrary unavailable heads. First-cache return persists with no memory activity until ACK consumption; after return with free reply output a supplied ACK is taken immediately. Original busy-queued covers retained, plus both late-ACK release alternatives after an actual idle-ready wait. No wire/controller timing composition, repeated/warm initial states, writes/recovery or whole L5b.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
