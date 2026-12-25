#!/usr/bin/env python3
"""Native conditional immediate pin reaction: 16-step BMC plus induction."""
import json
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT, run, sha

sys.path.insert(0,str(ROOT/'tools'))
import tripwire_spec as S


def pack(fields, values):
    return sum(value << fields[name][0] for name,value in values.items())


def main():
    out=ROOT/'build/formal_pin_reaction';out.mkdir(parents=True,exist_ok=True)
    rtl=['trw_sync.v','trw_fabric.v','trw_chan_port.v','trw_chan_prod.v','trw_lane.v',
         'trw_alu.v','trw_pin_io.v','trw_pin_unit.v','trw_pin_rx.v','trw_pin_tx.v',
         'trw_pin_bs.v','trw_pins.v','trw_defs.vh','trw_assert.vh']
    inputs=['src/'+name for name in rtl]+['formal/props/pin_reaction.sv',
        'scripts/formal_pin_reaction.py','scripts/formal_channels.py','tools/tripwire_spec.py','spec/tripwire.yaml']
    before={p:sha(ROOT/p) for p in inputs}
    for name in rtl:shutil.copyfile(ROOT/'src'/name,out/name)
    shutil.copyfile(ROOT/'formal/props/pin_reaction.sv',out/'pin_reaction.sv')
    config='''[tasks]
bounded bmc
inductive prove
reachable cover
[options]
bmc: mode bmc
bmc: depth 16
prove: mode prove
prove: depth 16
cover: mode cover
cover: depth 16
[engines]
bmc: smtbmc z3
prove: abc pdr
cover: smtbmc z3
[script]
read -formal -sv -I. '''+' '.join(name for name in rtl if name.endswith('.v'))+''' pin_reaction.sv
prep -top pin_reaction -flatten
techmap
opt -fast
setundef -anyseq
[files]
'''+'\n'.join(rtl)+ '\npin_reaction.sv\nreaction_fixture.vh\nslots.hex\npins.hex\nk.hex\n'
    results={}
    for label,target in [('rising',1),('falling',0)]:
        folder=out/label;folder.mkdir(exist_ok=True)
        for name in rtl+['pin_reaction.sv']:shutil.copyfile(out/name,folder/name)
        (folder/'reaction_fixture.vh').write_text(
            f"`define REACTION_INITIAL_LEVEL 1'b{1-target}\n`define REACTION_RESPONSE_LEVEL 1'b{target}\n")
        slot=pack(S.SLOT_FIELDS,dict(V=1,U=1,SE=1,SV=0,TE=1,TAG=S.TAGS['EVENT'],
            HE=1,HV=target,OP=S.OPS['MOVB'],DST=S.DST['O0'],ASRC=S.ASRC['I0'],DQ=1,
            BSEL=S.BSEL['k'],IMM=0,NSE=1,NS=1,OT=S.TAGS['CTRL']))
        (folder/'slots.hex').write_text(f'{slot:014x}\n'+'0\n'*11)
        pins=[]
        for pin,edge in [(0,1 if target else 2),(8,0)]:
            pins.append(pack(S.PIN_CFG_FIELDS,dict(pin_a=pin,pin_b=31,pin_c=31,
                pin_s=31,pin_n=31,period=256,idle=1-target,ev_edge=edge,ev_qual=2)))
        (folder/'pins.hex').write_text(''.join(f'{v:088x}\n' for v in pins))
        level=0x1800 if target else 0x1000
        (folder/'k.hex').write_text(f'{level:04x}\n')
        (folder/'proof.sby').write_text(config)
        results[label]={}
        for task in ['bounded','inductive','reachable']:
            engine='abc pdr' if task=='inductive' else 'smtbmc z3'
            results[label][task]=run('proof.sby',folder,task,out/(label+'-'+task),'PASS',engine)
        delayed=out/(label+'-scheduled-delay');delayed.mkdir(exist_ok=True)
        for name in rtl+['pin_reaction.sv','reaction_fixture.vh','slots.hex','pins.hex','proof.sby']:
            shutil.copyfile(folder/name,delayed/name)
        (delayed/'k.hex').write_text(f'{level|100:04x}\n')
        results[label]['scheduled_delay']=run('proof.sby',delayed,'bounded',out/(label+'-delay-control'),'FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:raise ValueError('Reaction proof inputs changed')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,results=results,
        scope='Both edge polarities, all 12 highest-priority EVENT reflex positions, immediate LEVEL command, '
              'idle selected TX, native full fabric/units/owner mux; no universal program claim',
        phase4_gate_complete=False),indent=2)+'\n')
    print('Pin reaction checks PASS; receipt:',out/'result.json')


if __name__=='__main__':main()
