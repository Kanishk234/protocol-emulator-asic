#!/usr/bin/env python3
"""Try unbounded PDR on the unchanged complete native I2C property graphs."""
import argparse
import json
import os
from pathlib import Path
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint


def prepare(folder, transaction):
    if transaction=='read':
        from formal_i2c_second_read_wire import prepare as original
    elif transaction=='write':
        from formal_i2c_write_transaction import prepare as original
    else:
        raise ValueError('Unknown I2C transaction')
    image, report=original(folder)
    p=folder/'proof.sby';config=p.read_text()
    p.write_text(replace_once(config,'proof: smtbmc z3','proof: abc pdr'))
    return image,report,config


def main(transaction, prepare_only=False):
    out=ROOT/('build/formal_i2c_transaction_pdr_'+transaction)
    out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    context=context_inputs(parent)
    paths=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_transaction_pdr.py','scripts/formal_i2c_second_read_wire.py',
        'scripts/formal_i2c_write_transaction.py','scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_next_read_command.py','scripts/formal_i2c_controller_response.py',
        'scripts/formal_i2c_first_ack.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'scripts/ci/phase4_i2c_read_scope_smoke.py','.github/workflows/i2c-transaction-pdr.yaml',
        'docs/reports/phase4_i2c_cold_interface.json'}
    before={n:sha(ROOT/n) for n in sorted(paths)}
    native=out/'native';_,_,original=prepare(native,transaction)
    check_direct_graph(native,context)
    (out/'original-proof.sby').write_text(original)
    inputs=dict(source_sha256=before,transaction=transaction,
        ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),
        source_context=context,original_config_sha256=sha(out/'original-proof.sby'),
        config_change='Only proof engine smtbmc z3 -> abc pdr. Native graph, assertions, assumptions and symbolic/fixed inputs unchanged.',accepted=False)
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:
        print('Unchanged native '+transaction+' graph prepared for PDR; no solver acceptance')
        return
    proof=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','abc pdr',timeout_seconds=2400)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('PDR proof inputs changed during run')
    (out/'result.json').write_text(json.dumps(dict(**inputs,proofs=dict(safety=proof),
        phase4_gate_complete=False,
        scope='Raw unbounded reachability result on the named existing complete cold transaction graph only. Independent review, matching witnesses/diagnostics/controls and compiler reconciliation remain required. No broader/generic I2C or whole L5b acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--transaction',choices=['read','write'],required=True)
    p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();main(a.transaction,a.prepare_only)
