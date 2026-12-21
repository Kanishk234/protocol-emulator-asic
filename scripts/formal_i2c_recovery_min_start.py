"""Check guarded partial recovery at minimum Fm+ START timing."""
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT/'docs/reports/phase4_i2c_guarded_recovery_partitions.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    stamp[str(parent.relative_to(ROOT))] = sha(parent)
    stamp[str(Path(__file__).resolve().relative_to(ROOT))] = sha(__file__)
    if any(sha(ROOT/name)!=digest for name,digest in stamp.items()):
        raise ValueError('Minimum START proof dependencies changed')
    receipts = {}
    for kind in ('stop','restart'):
        [case] = [case for case in prior['cases']
                  if case['delimiter']==kind and case['prefix_bits']==7]
        baseline = ROOT/f'build/formal-i2c-guarded-recovery-{kind}/native'
        cfg = dump_config('proof.sby',baseline,'safety')
        if snapshot_manifest(cfg,baseline)!=case['proof']['generated_inputs_sha256']:
            raise ValueError(f'Changed native {kind} model')
        out=ROOT/f'build/formal-i2c-recovery-min-start-{kind}'
        native=out/'native'
        shutil.copytree(baseline,native,dirs_exist_ok=True)
        path=native/'service.sv'
        text=replace_once(path.read_text(),
            "wire [5:0] limit=phase==1 || phase==5 || (phase==4 && repeated_start) ? 39 :",
            '''wire [5:0] limit=phase==1 || phase==5 || (phase==4 && repeated_start) ? 12 :
        ((phase==2 || phase==6) && bit_index==0) ? 24 :''')
        path.write_text(text)
        receipts[kind]=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS',
                                      'abc bmc3',timeout_seconds=1200)
    if stamp!={name:sha(ROOT/name) for name in stamp}:
        raise ValueError('Minimum START proof sources changed')
    result=dict(source_sha256=stamp,proofs=receipts,phase4_gate_complete=False,
        scope='Two 325-step compiled native seven-bit recovery proofs with 13-clock '
              'START hold and 25-clock first low phase. Prefix data and address match '
              'are symbolic. Other data phases use the synthetic schedule.')
    path=ROOT/'build/phase4-i2c-recovery-min-start.json'
    path.write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    main()
