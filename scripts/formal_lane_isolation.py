#!/usr/bin/env python3
"""D-199 native lane-state boundary proof and shared-path counterexamples."""
import json
from pathlib import Path
import shutil
import re
import sys
from formal_channels import ROOT,run,sha
sys.path.insert(0,str(ROOT/'tools'))
import tripwire_spec as S


def main():
    out=ROOT/'build/formal_lane_isolation';out.mkdir(parents=True,exist_ok=True)
    files=['src/trw_lane.v','src/trw_alu.v','src/trw_defs.vh','src/trw_assert.vh',
           'formal/props/lane_isolation_boundary.sv','scripts/formal_lane_isolation.py',
           'scripts/formal_channels.py','tools/tripwire_spec.py','spec/tripwire.yaml']
    before={p:sha(ROOT/p) for p in files}
    results={}
    for name,define in [('native',''),('input','ISO_DIFFERENT_INPUT'),
                         ('backpressure','ISO_DIFFERENT_RELEASE'),('memory','ISO_DIFFERENT_MEMORY')]:
        folder=out/name;folder.mkdir(exist_ok=True)
        for p in files[:5]:shutil.copyfile(ROOT/p,folder/Path(p).name)
        # Expose, without changing, every nonblocking-assigned native register.
        # The unbounded induction task proves this full-state invariant before
        # the 16-step task can use it as an acceleration lemma.
        source=(ROOT/'src/trw_lane.v').read_text()
        registers=sorted(set(re.findall(r'\b(\w+)\s*(?:\[[^;\n]*?\])?\s*<=',source)))
        anchor='    output wire                         dbg_rz\n'
        if source.count(anchor)!=1:raise ValueError('Changed lane tap anchor')
        source=source.replace(anchor,anchor.rstrip()+',\n    output wire [511:0] verification_state\n')
        concat='{'+','.join(registers)+'}'
        source=source.replace('endmodule',f'assign verification_state={concat};\n'
            f'initial assert($bits({concat}) <= 512);\n'+'''
always @(posedge clk) if (rst_n) begin
    // Strengthen induction with native pipeline/reservation invariants.
    // These are assertions, not assumptions about reachable state.
    assert(!(ex_slot && ex_rt));
    assert(!ex_ld || ex_rt);
    assert(resv == ((ex_d_out ? (2'b01 << ex_dst[0]) : 2'b00)
                  | (rt_out ? (2'b01 << rt_port) : 2'b00)));
end
endmodule''')
        (folder/'trw_lane.v').write_text(source)
        call_values=dict(V=1,SE=1,SV=0,OP=S.OPS['CALL'],DST=S.DST['none'],
                         ASRC=S.ASRC['zero'],BSEL=S.BSEL['imm'],IMM=0,NSE=1,NS=1)
        call=sum(v << S.SLOT_FIELDS[k][0] for k,v in call_values.items())
        ld_code,ld_fields=S.ROUTINE_CTRL['LD']
        ld=(1 << 15)|(ld_code << S.ROUTINE_CTRL_SUB[1])|(1 << ld_fields['ra'][1])
        (folder/'memory_fixture.vh').write_text(f"`define ISO_MEMORY_PROGRAM {12*S.SLOT_BITS}'h{call:x}\n"
                                               f"`define ISO_MEMORY_LD 16'h{ld:04x}\n")
        config='''[tasks]
safety proof
bounded bmc
reachable cover
[options]
proof: mode prove
proof: depth 2
bmc: mode bmc
bmc: depth 16
cover: mode cover
cover: depth 16
[engines]
proof: smtbmc z3
bmc: smtbmc z3
cover: smtbmc z3
[script]
'''+('bmc: read -formal -sv -I. -DISO_USE_PROVED_INVARIANT ' if name=='native' else 'bmc: read -formal -sv -I. -D'+define+' ')+'''trw_lane.v trw_alu.v lane_isolation_boundary.sv
'''+('proof: read -formal -sv -I. ' if name=='native' else 'proof: read -formal -sv -I. -D'+define+' ')+'''trw_lane.v trw_alu.v lane_isolation_boundary.sv
'''+('cover: read -formal -sv -I. ' if name=='native' else 'cover: read -formal -sv -I. -D'+define+' ')+'''trw_lane.v trw_alu.v lane_isolation_boundary.sv
prep -top lane_isolation_boundary -flatten
techmap
opt -fast
setundef -anyseq
[files]
trw_lane.v
trw_alu.v
trw_defs.vh
trw_assert.vh
lane_isolation_boundary.sv
memory_fixture.vh
'''
        (folder/'proof.sby').write_text(config)
        if name=='native':
            # F-ISO-1 explicitly permits a bounded result. Keep the full
            # arbitrary-program boundary instead of narrowing it to help PDR.
            for task,engine in [('safety','smtbmc z3'),('bounded','smtbmc z3'),('reachable','smtbmc z3')]:
                results[task]=run('proof.sby',folder,task,out/task,'PASS',engine)
        else:results[name]=run('proof.sby',folder,'bounded',out/(name+'-control'),'FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in files}:raise ValueError('Isolation sources changed')
    (out/'result.json').write_text(json.dumps(dict(scope='Native lane-state conditional isolation '
        'under identical own programs, channel inputs, output release, memory responses, '
        'time and host controls. Arbitrary peer traces are abstracted at these '
        'explicit boundaries; this does not prohibit shared-memory interference.',
        source_sha256=before,depth=16,results=results,phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
