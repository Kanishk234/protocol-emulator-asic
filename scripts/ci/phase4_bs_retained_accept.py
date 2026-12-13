"""Reproduce native BITSYNC retained state graph and independently inspect proof artifacts."""
import argparse
import json
from pathlib import Path
import re
import shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_bs_retained_state import prepare,CONTROLS
from formal_task_checkpoint import dump_config,recover
from formal_i2c_prefix_composition import replace_once


def main(artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    inputs=json.loads((artifacts/'inputs.json').read_text())
    report=json.loads((artifacts/'result.json').read_text())
    if any(report[k]!=v for k,v in inputs.items()):raise ValueError('Proof and input records disagree')
    expected={'src/trw_pin_bs.v','src/trw_defs.vh','src/trw_assert.vh','scripts/formal_bs_retained_state.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/bs-retained-state.yaml'}
    if set(inputs['source_sha256'])!=expected:raise ValueError('Incomplete native framing inputs')
    for name,digest in inputs['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed BITSYNC retained state source: '+name)
    if not inputs['native_functional_text_unchanged']:raise ValueError('Changed native function')
    scratch=ROOT/'build/bs-retained-independent-review';native=scratch/'native';prepare(native)
    for p in native.iterdir():
        if p.read_bytes()!=(artifacts/'native'/p.name).read_bytes():raise ValueError('Generated graph differs: '+p.name)
    accepted={}
    for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]:
        config=dump_config('proof.sby',native,task)
        checked=recover(config,native,artifacts/task,'PASS',engine)
        saved=report['proofs'][task]
        for key in ['status','engine','log_sha256','witnesses_sha256','cover_steps','generated_inputs_sha256','task_config_sha256','status_sha256']:
            if checked[key]!=saved[key]:raise ValueError('Proof record does not reproduce: '+task+' '+key)
        accepted[task]=checked
    if len(accepted['reachable']['witnesses_sha256'])!=2:raise ValueError('Missing both state/load covers')
    controls={}
    for name,(old,new) in CONTROLS.items():
        folder=scratch/name;shutil.copytree(native,folder,dirs_exist_ok=True)
        p=folder/'trw_pin_bs.v';p.write_text(replace_once(p.read_text(),old,new))
        p=folder/'proof.sby';p.write_text(p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 32').replace('proof: abc pdr','proof: smtbmc z3'))
        checked=recover(dump_config('proof.sby',folder,'safety'),folder,artifacts/name,'FAIL','smtbmc z3')
        saved=report['mutation_controls'][name]
        for key in ['status','engine','log_sha256','witnesses_sha256','generated_inputs_sha256','task_config_sha256','status_sha256']:
            if checked[key]!=saved[key]:raise ValueError('Control record does not reproduce: '+name+' '+key)
        controls[name]=checked
    output.write_text(json.dumps(dict(ci_run=inputs['ci_run'],source_revision=inputs['source_revision'],
        source_sha256=inputs['source_sha256'],input_receipt_sha256=sha(artifacts/'inputs.json'),
        result_sha256=sha(artifacts/'result.json'),proofs=accepted,mutation_controls=controls,
        proved_zero_bits=dict(w=15,wn=4),proved_queue_exclusion='!q_clash',reviewer_sha256=sha(Path(__file__)),
        accepted=True,phase4_gate_complete=False,
        scope='Unbounded native BITSYNC retained-word/count bounds and TX queue load/dequeue exclusion with arbitrary static configuration, coherent native cached sample_delta/idle, arbitrary operational inputs/restarts/backpressure. Two covers establish count15 and an actual sixteen-bit DATA output with bit15 set. Two actual semantic FAIL/VCD controls independently recovered. No protocol/I2C or whole-chip theorem. Native coverage mapping is separate.'),indent=2)+'\n')
    print('Native BITSYNC retained state unbounded safety, two covers, two semantic controls independently accepted')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.output)
