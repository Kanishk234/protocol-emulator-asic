#!/usr/bin/env python3
"""Keep native I2C arithmetic word-level for the same SMT obligations."""
import argparse
import json
import os
from formal_channels import ROOT,sha
from formal_i2c_generic_write import prepare as generic
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint
from ci.formal_progress import monitor


def prepare(folder):
    image,report=generic(folder)
    p=folder/'proof.sby';text=p.read_text()
    # SMT supports native word operators. Explicit generic-cell bit mapping
    # is unnecessary here; no native source, oracle or assumption is changed.
    p.write_text(replace_once(text,'techmap\n',''))
    return image,report


def main(task,prepare_only=False):
    out=ROOT/'build/formal_i2c_wordlevel'/task;out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    names=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_wordlevel.py','scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py','scripts/formal_task_checkpoint.py',
        'scripts/formal_task_runtime.py','scripts/ci/formal_progress.py','docs/reports/phase4_i2c_cold_interface.json',
        '.github/workflows/i2c-wordlevel.yaml'}
    before={n:sha(ROOT/n) for n in sorted(names)}
    native=out/'native';image,report=prepare(native);check_direct_graph(native,context)
    inputs=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),source_sha256=before,
        source_context=context,task=task,accepted=False,bound_clocks=650,
        transformation='Only remove explicit techmap from original generic-write SMT preparation. Native/compiled source, inputs, schedule, assertions, assumptions, bound and solver unchanged.')
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    expect='PASS'
    if task=='wrong_store':
        p=native/'trw_lane.v';p.write_text(replace_once(p.read_text(),'assign mem_wdata = acc_wd;',"assign mem_wdata = acc_wd ^ 16'd1;"));expect='FAIL'
    try:
        with monitor(out):result=run_checkpoint('proof.sby',native,'safety',out/'safety',expect,'smtbmc z3',timeout_seconds=7200)
    finally:
        smt=out/'safety/model/design_smt2.smt2'
        if smt.is_file():
            text=smt.read_text();(out/'model-metrics.json').write_text(json.dumps(dict(smt_bytes=smt.stat().st_size,
                declared_functions=text.count('(declare-fun '),defined_functions=text.count('(define-fun '),
                assertions=text.count('; yosys-smt2-assert '),smt_sha256=sha(smt),accepted=False),indent=2)+'\n')
    if not (out/'model-metrics.json').is_file() or json.loads((out/'model-metrics.json').read_text())['assertions']==0:
        raise ValueError('Missing or empty SMT obligation model')
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Word-level proof inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,result=result,compiler_report=report,phase4_gate_complete=False,
        scope='Same650-clock all-byte cold native write/ACK/page-wrap/STOP/completion graph or actual wrong-store control using word-level SMT operators. No new scope, assumptions or bounded/unbounded acceptance without independent artifact review.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--task',choices=['bounded','wrong_store'],required=True);p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();main(a.task,a.prepare_only)
