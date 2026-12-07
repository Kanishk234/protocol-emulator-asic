#!/usr/bin/env python3
"""Prove the exact first-address driver's pause-aware observer relationship."""
import hashlib
import json
from formal_channels import ROOT,run,sha
from formal_i2c_prefix_composition import configuration,replace_once


def driver_text():
    text=(ROOT/'formal/props/i2c_first_address.sv').read_text()
    return text[text.index('    reg [1:0] phase=0;'):text.index('    wire [1:0] synced;')]


def prepare(folder,old_helper=False):
    folder.mkdir(parents=True,exist_ok=True)
    driver=driver_text()
    assertion='assert(age==(response_age<3 ? response_age : 3));'
    if old_helper:assertion='assert(response_age==age);'
    text='''module i2c_driver_monitor(input wire clk);
    reg [3:0] boot=0;
    always @(posedge clk) if(boot!=15) boot<=boot+1'b1;
    wire active=boot>=10;
    wire running=active;
    wire done=0;
    (* anyseq *) reg advance;
    (* anyconst *) reg [7:0] address;
@DRIVER@
    reg previous_scl=1;
    wire complete=raw_scl && !previous_scl && bit_index==7;
    reg [3:0] response_age=0;
    always @(posedge clk) begin
        previous_scl<=raw_scl;
        if(!active) response_age<=0;
        else if(complete) response_age<=1;
        else if(response_age!=0 && response_age<15) response_age<=response_age+1'b1;
        if(active) begin
            if(phase==3 && bit_index==7 && !byte_finished) @ASSERT@
            if(byte_finished) assert(response_age>=4);
            if(phase!=3 || bit_index!=7) assert(response_age==0);
            cover(response_age>=6 && !byte_finished && age==3);
            cover(response_age>=6 && byte_finished && age==3);
        end
    end
endmodule
'''.replace('@DRIVER@',driver).replace('@ASSERT@',assertion)
    (folder/'service.sv').write_text(text)
    config=configuration('i2c_driver_monitor',[],[],144)
    if old_helper:
        config=config.replace('proof: mode prove','proof: mode bmc\nproof: depth 144').replace('proof: abc pdr','proof: smtbmc z3')
    (folder/'proof.sby').write_text(config)
    return driver


def main():
    out=ROOT/'build/formal_i2c_driver_monitor';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    inputs=['scripts/formal_i2c_driver_monitor.py','scripts/formal_channels.py',
            'scripts/formal_i2c_prefix_composition.py']
    before={p:sha(ROOT/p) for p in inputs}
    folder=out/'native';driver=prepare(folder)
    proofs={task:run('proof.sby',folder,task,out/task,'PASS',engine)
            for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    fault=out/'old-equality-source';prepare(fault,True)
    control=run('proof.sby',fault,'safety',out/'old-equality','FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs} or driver!=driver_text():raise ValueError('Driver proof sources changed')
    result=dict(source_sha256=before,driver_sha256=hashlib.sha256(driver.encode()).hexdigest(),
        harness_provenance_sha256=sha(ROOT/'formal/props/i2c_first_address.sv'),proofs=proofs,
        old_helper_counterexample=control,
        scope='Monitor-only proof of the exact raw driver fragment, arbitrary advance/pauses. Before byte_finished, phase age saturates3 while response_age continues, so age=min(response_age,3). The old equality fails on an allowed final-bit pause. Does not prove any chip behavior or weaken its ACK deadline.',
        phase4_gate_complete=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
