#!/usr/bin/env python3
"""Diagnostic current-source native L1 proof; never an accepted parent receipt.

The historical entry point correctly rejects a changed RX. This separate task
rebuilds the actual native composition on current inputs for research, retaining
every assertion and reporting accepted=False even if safety passes. It cannot
substitute for native covers, semantic controls or composition review.
"""
import argparse
import json
from formal_channels import ROOT,sha
from formal_i2c_native_read_logic import prepare
from formal_task_checkpoint import run_checkpoint
from formal_i2c_prefix_composition import replace_once


def main(depth=32,budget=300):
    if depth<=0 or budget<=0:raise ValueError('Diagnostic depth/budget must be positive')
    label='formal_i2c_native_read_candidate'+('' if depth==32 else f'_depth{depth}')
    out=ROOT/'build'/label;out.mkdir(parents=True,exist_ok=True)
    result=out/'diagnostic.json';result.unlink(missing_ok=True)
    names={str(p.relative_to(ROOT)) for pattern in ['src/*.v','src/*.vh','scripts/formal_*.py',
        'formal/props/*.sv','tools/tripc/*.py','tools/tripsim/*.py'] for p in ROOT.glob(pattern)}
    names.update(['programs/i2c_target_eeprom_guard.trw','spec/tripwire.yaml','tools/tripwire_spec.py'])
    before={name:sha(ROOT/name) for name in sorted(names)}
    folder=out/'native';prepare(folder)
    if depth!=32:
        config=folder/'proof.sby';config.write_text(replace_once(config.read_text(),'proof: depth 32',f'proof: depth {depth}'))
    record=dict(source_sha256=before,accepted=False,phase4_gate_complete=False,induction_depth=depth,runtime_budget_seconds=budget,
        scope='Current-source research: actual native L1 and compiled one-clock read-only SRAM through the first cached-byte prefix. Historical parent guards stay unchanged. Safety alone does not accept the I2C program or complete covers/controls.')
    try:
        record['safety']=run_checkpoint('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',
            timeout_seconds=budget,require_induction=True)
    except (ValueError,RuntimeError) as error:
        record['diagnostic_error']=str(error)
        raise
    finally:
        record['inputs_unchanged']=before=={name:sha(ROOT/name) for name in before}
        result.write_text(json.dumps(record,indent=2)+'\n')
    if not record['inputs_unchanged']:raise ValueError('Candidate proof inputs changed')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--depth',type=int,default=32)
    parser.add_argument('--budget',type=int,default=300)
    args=parser.parse_args();main(args.depth,args.budget)
