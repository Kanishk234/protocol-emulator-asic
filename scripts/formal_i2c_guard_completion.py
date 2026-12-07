#!/usr/bin/env python3
"""Prove the compiled native I2C select guard completes its nine-cycle train."""
import json
import shutil
import sys

from formal_channels import ROOT, run, sha
from formal_i2c_prefix_composition import configuration, replace_once
from formal_i2c_ack_hold import HARNESS as ACK
sys.path.insert(0,str(ROOT/'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash

RTL=['trw_pin_tx.v','trw_defs.vh','trw_assert.vh']
HARNESS = r'''`include "trw_defs.vh"
module i2c_guard_completion(input wire clk);
    reg [1:0] boot=0;
    always @(posedge clk) if(boot!=3) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    wire running=boot>=2;
    (* anyseq *) reg offer;
    reg sent=0;
    wire command_available=running && offer && !sent;
    wire take,level,oe,late;
    wire [39:0] observed;
    reg [4:0] age=0;
    reg [3:0] low_samples=0;
    reg [3:0] waited=0;
    localparam [`TRW_PC_BITS-1:0] CFG=@CFG@;
@GUARD@
    always @(posedge clk) begin
        if(!running) begin sent<=0; age<=0; low_samples<=0; waited<=0; end
        else begin
            if(!sent && waited!=15) waited<=waited+1'b1;
            if(take) begin assert(!sent); sent<=1; age<=1; end
            else if(age!=0 && age<20) age<=age+1'b1;
            assert(!late && oe);
            assert(observed[39:15]==0 && observed[2:0]==0);
            if(age==0) assert(!observed[5] && observed[14:6]==0 && level);
            else if(age<20) begin
                assert(observed[5]);
                assert(observed[14:6]==((6'd20-age)>>1));
                assert(observed[4]==!age[0]);
                assert(observed[3]==(age==1));
                assert(level==(age<=2 || !age[0]));
            end else begin
                assert(!observed[5] && observed[14:6]==0 && level);
                assert(low_samples==9);
            end
            if(!level && low_samples!=15) low_samples<=low_samples+1'b1;
            if(age==20) assert(!take);
            cover(age==20 && waited<3);
            cover(age==20 && waited==15);
        end
    end
endmodule
'''


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=True)
    image,_=compile_file(ROOT/'programs/i2c_target_eeprom_guard.trw')
    if image['pins']['U1']!={'pin_a':15,'txmode':'clkgen','idle':1,'period':2}:
        raise ValueError('Changed guard configuration')
    for name in RTL:shutil.copyfile(ROOT/'src'/name,folder/name)
    path=folder/'trw_pin_tx.v'; original=path.read_text()
    old='    output wire        late_set\n'
    new='    output wire        late_set,\n    output wire [39:0] formal_guard\n'
    export='    assign formal_guard = {bt,cn,p_act,ph,p_first,pend_v,p_sw,w_v};\n'
    observed=replace_once(original,old,new)
    observed=replace_once(observed,'    wire m_shift =',export+'    wire m_shift =')
    restored=replace_once(replace_once(observed,export,''),new,old)
    if restored!=original:raise ValueError('Guard export changed functional RTL')
    path.write_text(observed)
    first=ACK.index('    trw_pin_tx #(')
    guard=ACK[first:ACK.index('    );',first)+len('    );')]
    for old,new in [('FULL(1)','FULL(0)'),
                    ('.b_rise(rise), .b_fall(fall)',".b_rise(1'b0), .b_fall(1'b0)"),
                    ('.tx_tag(`TRW_TAG_DATA)','.tx_tag(`TRW_TAG_CTRL)'),
                    (".tx_data({15'd0,!ack})", ".tx_data(16'h3009)"),
                    ('.late_set(late)', '.late_set(late), .formal_guard(observed)')]:
        guard=replace_once(guard,old,new)
    cfg=sum(int(word,16)<<(16*i) for i,word in enumerate(image['pin_regs']['U1']))
    text=HARNESS.replace('@CFG@',f"352'h{cfg:088x}").replace('@GUARD@',guard)
    (folder/'service.sv').write_text(text)
    (folder/'proof.sby').write_text(configuration('i2c_guard_completion',RTL,[],48))
    return image


def main():
    out=ROOT/'build/formal_i2c_guard_completion';out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    inputs=['src/'+p for p in RTL]+['scripts/formal_i2c_guard_completion.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_i2c_ack_hold.py','programs/i2c_target_eeprom_guard.trw',
        'tools/tripwire_spec.py','spec/tripwire.yaml']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    folder=out/'native';image=prepare(folder)
    proofs={task:run('proof.sby',folder,task,out/task,'PASS',engine)
            for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [('wrong_count',".tx_data(16'h3009)",".tx_data(16'h3008)"),
                         ('never_deselect','.lvl(level)', '.lvl(native_level)')]:
        fault=out/(name+'-source');prepare(fault)
        path=fault/'service.sv';text=replace_once(path.read_text(),old,new)
        if name=='never_deselect':
            text=replace_once(text,'    wire take,level,oe,late;',
                "    wire take,level,oe,late,native_level;\n    assign level=1'b1;")
        path.write_text(text)
        path=fault/'proof.sby'
        path.write_text(path.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 48')
                        .replace('proof: abc pdr','proof: smtbmc z3'))
        controls[name]=run('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('Guard lemma sources changed')
    result=dict(source_sha256=before,compiled_image_sha256=compiled_image_hash(image),
        proofs=proofs,mutation_controls=controls,completion_observer_clocks=20,low_pulses=9,
        native_functional_text_unchanged=True,
        scope='Native lean guard TX, compiled static period2/presc0 CLKGEN image, one CTRL3009 command after arbitrary idle. Exact nine one-clock low pulses and return idle by observer age20; read-only state refinements asserted. No host/lane/fabric delivery, pad ownership or full I2C ACK composition.',
        phase4_gate_complete=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
