"""Locate the unsupported PERIOD50 firmware stall without modifying firmware."""
import json
import hashlib
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'test_internal/chip'))
from phase4_coverage import ROOT,sha
from tripc.compiler import compile_file
from tripc.load import load
from tripsim import Chip
from tripsim.isa import TAG_EVENT,TAG_DATA,TAG_ERR
from i2c_arbitration_reference import Rival


def trace(period):
    image,compiler=compile_file(ROOT/'programs/i2c_controller_arbitration.trw',{'PERIOD':period})
    chip=Chip();chip.settle_inputs(uio=255);load(chip,image)
    peer=Rival(1,period);ext=255;last_scl=1;last_wait=None;events=[]
    chip.host_push(0,TAG_EVENT);chip.host_push(255,TAG_DATA)
    for cycle in range(1600):
        uo,out,oe=chip.outputs();bus=(~oe|out)&ext&255
        _,values=peer.step(uo,out,oe,bus)
        for bit,value in values.items():ext=(ext|1<<bit) if value else ext&~(1<<bit)
        chip.uio_in=(~oe|out)&ext&255
        scl=chip.uio_in>>1&1;wait=chip.pins[1].wait_edge
        if scl!=last_scl:events.append(dict(cycle=cycle,event='scl_rise' if scl else 'scl_fall'))
        if wait!=last_wait:events.append(dict(cycle=cycle,event='scl_wait',value=wait,previous_synced_scl=chip.pins[1]._prev_b_tx))
        last_scl,last_wait=scl,wait
        chip.step()
        if chip.host_out:break
    rise=next(e['cycle'] for e in events if e['event']=='scl_rise')
    armed=next(e['cycle'] for e in events if e['event']=='scl_wait' and e['value']=='rise')
    return dict(period=period,horizon=cycle+1,loss_bit=1,first_scl_rise=rise,first_scl_wait_armed=armed,
        arm_minus_raw_rise=armed-rise,final_scl=last_scl,final_wait=chip.pins[1].wait_edge,
        rival_falls=peer.falls,host_out=list(chip.host_out),flags=chip.unit_flags,events=events,
        arm_previous_synced_scl=next(e['previous_synced_scl'] for e in events if e['event']=='scl_wait' and e['value']=='rise'),
        compiler_report_sha256=hashlib.sha256(compiler.encode()).hexdigest(),
        bit_routine_steps=int(re.search(r'\| bit \| \d+ \| (\d+) \|',compiler)[1]))


def validate(rows):
    trial,control=rows
    if (trial['period']!=50 or trial['first_scl_rise']>=trial['first_scl_wait_armed']
            or trial['final_wait']!='rise' or trial['final_scl']!=1 or trial['rival_falls']!=1
            or trial['host_out'] or trial['horizon']!=1600 or trial['arm_previous_synced_scl']!=1):raise ValueError('PERIOD50 missed-edge diagnosis does not reproduce')
    if (control['period']!=124 or control['first_scl_wait_armed']>=control['first_scl_rise']
            or control['rival_falls']!=2 or control['host_out']!=[(TAG_ERR,1)] or control['arm_previous_synced_scl']!=0):
        raise ValueError('Accepted-setting diagnostic control does not reproduce')
    if any(any(r['flags']) or r['bit_routine_steps']!=26 for r in rows):raise ValueError('Changed firmware cost/status')


def main():
    output=ROOT/'docs/reports/phase4_arbitration_wait_diagnostic.json';output.unlink(missing_ok=True)
    names=['programs/i2c_controller_arbitration.trw','test_internal/chip/i2c_arbitration_reference.py',
        'scripts/ci/phase4_arbitration_wait_diagnostic.py','spec/tripwire.yaml','tools/tripwire_spec.py']
    for package in ['tripc','tripsim','protomodels']:
        names+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={name:sha(ROOT/name) for name in names}
    rows=[trace(period) for period in [50,124]];validate(rows)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Diagnostic inputs changed')
    output.write_text(json.dumps(dict(source_sha256=before,cases=rows,accepted_1mhz_arbitration=False,
        phase4_gate_complete=False,scope='Finite independent-model firmware diagnosis at loss bit1. PERIOD50 arms its own SCL WAIT after the raw rising edge and remains waiting; accepted PERIOD124 control reports ERR1. No firmware/RTL edits, measured1MHz operation, universal arbitration proof or matrix closure.'),indent=2)+'\n')
    print([{k:r[k] for k in ['period','first_scl_rise','first_scl_wait_armed','final_wait','rival_falls','host_out','bit_routine_steps']} for r in rows])


if __name__=='__main__':main()
