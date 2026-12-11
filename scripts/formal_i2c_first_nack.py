#!/usr/bin/env python3
"""Research: actual cold L1 accepts first-byte NACK without a second reply."""
import argparse
import json
import os
import shutil
from formal_channels import ROOT,sha
from formal_i2c_advance_read import prepare as advance
from formal_i2c_cold_interface import NATIVE
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint

PROPERTY='''
    reg first_returned=0,queued_nack=0,saw_idle_ready=0,saw_ready_take=0;
    wire native_return=reads==7 && debug_regs==64'h000000ff00ff0001 &&
        debug_state==7 && debug_flags==0 && debug_rpc==304 && !debug_rir_valid;
    always @(posedge clk) begin
        if(!active) begin first_returned<=0;queued_nack<=0;saw_idle_ready<=0;saw_ready_take<=0;end
        else begin
            if(stage==2 && pending && !memory_take[1] && debug_flags[3]) queued_nack<=1;
            if(stage==2 && native_return) first_returned<=1;
            if(stage==2 && first_returned) begin
                assert(native_return && !memory_en && !memory_we);
                if(!pending) saw_idle_ready<=1;
                else begin
                    // NACK has no reply destination, so output backpressure
                    // must not delay admission once the routine has returned.
                    assert(memory_take[1]);
                    if(saw_idle_ready) saw_ready_take<=1;
                end
            end
            if(stage==3) begin
                assert(reads==7 && debug_regs==64'h000000ff00ff0001);
                assert(debug_state==0 && debug_flags==0 && debug_rpc==304 && !debug_rir_valid);
                assert(!memory_en && !memory_we && !memory_load);
                assert(memory_valid==1 && memory_seq==1 && expected_reply==1);
            end
        end
    end
'''


def prepare(folder):
    image=advance(folder)
    p=folder/'service.sv';s=p.read_text()
    s=replace_once(s,'reg [1:0] stage=0;','reg [2:0] stage=0;')
    s=replace_once(s,'if(!pending && stage<2 && publish) pending<=1;',
        'if(!pending && stage<3 && publish) pending<=1;')
    s=replace_once(s,'if(pending) begin\n                    assert(memory_take[1]);',
        'if(pending && stage<2) assert(memory_take[1]);\n                if(pending && memory_take[1]) begin')
    s=replace_once(s,".in_head({token,18'd0})",
        ".in_head({(pending ? token : unavailable_heads[35:18]),unavailable_heads[17:0]})")
    s=replace_once(s,'wire complete=stage==2 && reads==7 && debug_state==7 && !debug_flags[3];',
        'wire complete=stage==3 && reads==7 && debug_state==0 && !debug_flags[3];')
    # Covers must retain the native reply/load observations for independent
    # decoding, even when assertions are removed by cover-mode optimization.
    s=replace_once(s,'reg due=0,expected_reply=0;', '(* keep *) reg due=0,expected_reply=0;')
    s=replace_once(s,'wire [1:0] memory_take,memory_valid,memory_seq,memory_load;',
        '(* keep *) wire [1:0] memory_take,memory_valid,memory_seq,memory_load;')
    s=replace_once(s,'wire [35:0] memory_token;', '(* keep *) wire [35:0] memory_token;')
    s=replace_once(s,'endmodule',NATIVE+PROPERTY+'\nendmodule')
    for released in ['!release_mask[0]','release_mask[0]']:
        s=replace_once(s,f'cover(complete && {released});',
            f'cover(complete && queued_nack && {released});')
        s=replace_once(s,'endmodule',f'''    always @(posedge clk) begin
        cover(complete && saw_idle_ready && saw_ready_take && saw_unused_head && {released});
    end
endmodule''')
    p.write_text(s)
    p=folder/'proof.sby';p.write_text(replace_once(p.read_text(),'cover: depth 80','cover: depth 112'))
    return image


def main(prepare_only=False):
    out=ROOT/'build/formal_i2c_first_nack';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    receipt=ROOT/'docs/reports/phase4_i2c_advance_read.json'
    parent=json.loads(receipt.read_text())
    for n,h in parent['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native first-read prerequisite: '+n)
    names=set(parent['source_sha256'])|{'scripts/formal_i2c_first_nack.py',
        'scripts/formal_i2c_cold_interface.py','scripts/formal_task_checkpoint.py',
        'scripts/formal_task_runtime.py','.github/workflows/i2c-first-nack.yaml',str(receipt.relative_to(ROOT))}
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';prepare(native)
    provenance=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'))
    (out/'inputs.json').write_text(json.dumps(dict(source_sha256=before,accepted=False,**provenance),indent=2)+'\n')
    if prepare_only:
        print('Native first-byte NACK, no later SRAM/reply and ready admission prepared; no acceptance')
        return
    proofs={t:run_checkpoint('proof.sby',native,t,out/t,'PASS',e,timeout_seconds=900)
        for t,e in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name in ['corrupt_return','blocked_nack_take']:
        fault=out/(name+'-source');shutil.copytree(native,fault,dirs_exist_ok=True)
        p=fault/'service.sv';s=p.read_text()
        if name=='corrupt_return':
            s=replace_once(s,'memory_data<=initial_word(memory_addr);',"memory_data<=initial_word(memory_addr) ^ 16'd1;")
        else:
            s=replace_once(s,'.in_take(memory_take)','.in_take(unmasked_take)')
            s=replace_once(s,'endmodule', '''    wire [1:0] unmasked_take;
    assign memory_take=(stage==2 && first_returned) ? {1'b0,unmasked_take[0]} : unmasked_take;
endmodule''')
        p.write_text(s)
        p=fault/'proof.sby';s=p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 112').replace('proof: abc pdr','proof: smtbmc z3');p.write_text(s)
        controls[name]=run_checkpoint('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Changed first-NACK sources')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,proofs=proofs,
        mutation_controls=controls,**provenance,independent_review_pending=True,phase4_gate_complete=False,
        scope='Cold compiled native L1: supplied CTRL/read/first NACK with arbitrary gaps/unavailable heads, read-only initial SRAM/one-clock returns/four-clock grants/monotone release. Seven reads and one FF reply only; NACK returns M_IDLE without another access/reply. Once first return is ready, supplied NACK is taken independently of output release. No actual wire/fabric delivery, subsequent/warm/write/recovery or whole L5b.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prepare-only',action='store_true')
    main(p.parse_args().prepare_only)
