"""Reproduce native RX framing graph and independently inspect proof artifacts."""
import argparse
import json
from pathlib import Path
import re
import shutil
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_rx_framing_state import prepare
from formal_task_checkpoint import dump_config,recover
from formal_i2c_prefix_composition import replace_once


def main(artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    inputs=json.loads((artifacts/'inputs.json').read_text())
    report=json.loads((artifacts/'result.json').read_text())
    if any(report[k]!=v for k,v in inputs.items()):raise ValueError('Proof and input records disagree')
    expected={'src/trw_pin_rx.v','src/trw_defs.vh','scripts/formal_rx_framing_state.py',
        'scripts/formal_channels.py','scripts/formal_i2c_prefix_composition.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        '.github/workflows/rx-framing-state.yaml'}
    if set(inputs['source_sha256'])!=expected:raise ValueError('Incomplete native framing inputs')
    for name,digest in inputs['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed RX framing source: '+name)
    if not inputs['native_functional_text_unchanged']:raise ValueError('Changed native function')
    scratch=ROOT/'build/rx-framing-independent-review';native=scratch/'native';prepare(native)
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
    for name,old,new in [('bad_reset',"fc <= 5'd0;  fph", "fc <= 5'd16;  fph"),
                         ('retain_completed_word','if (rst_fr || done) begin','if (rst_fr) begin')]:
        folder=scratch/name;shutil.copytree(native,folder,dirs_exist_ok=True)
        p=folder/'trw_pin_rx.v';p.write_text(replace_once(p.read_text(),old,new))
        p=folder/'proof.sby';p.write_text(p.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 24').replace('proof: abc pdr','proof: smtbmc z3'))
        checked=recover(dump_config('proof.sby',folder,'safety'),folder,artifacts/name,'FAIL','smtbmc z3')
        saved=report['mutation_controls'][name]
        for key in ['status','engine','log_sha256','witnesses_sha256','generated_inputs_sha256','task_config_sha256','status_sha256']:
            if checked[key]!=saved[key]:raise ValueError('Control record does not reproduce: '+name+' '+key)
        controls[name]=checked
    output.write_text(json.dumps(dict(ci_run=inputs['ci_run'],source_revision=inputs['source_revision'],
        source_sha256=inputs['source_sha256'],input_receipt_sha256=sha(artifacts/'inputs.json'),
        result_sha256=sha(artifacts/'result.json'),proofs=accepted,mutation_controls=controls,
        proved_zero_bits=dict(fw=15,fc=4,fw_b=15,fc_b=4),reviewer_sha256=sha(Path(__file__)),
        accepted=True,phase4_gate_complete=False,
        scope='Unbounded native RX framing bounds for arbitrary static configuration and arbitrary samples/events/SETN/restarts/backpressure; two covers and two actual FAIL/VCD controls independently reproduced. Covers establish fc15 and a load at len16, which may be an EVENT. No complete I2C or whole-chip theorem. Native coverage mapping is separate.'),indent=2)+'\n')
    print('Native RX framing unbounded safety, two covers, two semantic controls independently accepted')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.output)
