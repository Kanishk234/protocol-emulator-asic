#!/usr/bin/env python3
"""Same native warm readback BMC obligation using ABC's SAT-based bmc3 engine."""
import argparse
import json
import os
from formal_channels import ROOT,sha
from formal_i2c_warm_readback import prepare as original,PROFILES
from formal_i2c_native_inputs import context_inputs,check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint
from ci.formal_progress import monitor


def prepare(folder):
    image,report=original(folder)
    p=folder/'proof.sby';p.write_text(replace_once(p.read_text(),'proof: smtbmc z3','proof: abc bmc3'))
    return image,report


def main(task,prepare_only=False,timeout_seconds=7200):
    if timeout_seconds not in [7200,18000]:raise ValueError('Unreviewed warm ABC timeout budget')
    out=ROOT/'build/formal_i2c_warm_abc'/task;out.mkdir(parents=True,exist_ok=True);(out/'result.json').unlink(missing_ok=True)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    names=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_warm_abc.py','scripts/formal_i2c_warm_readback.py','scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py','scripts/formal_task_checkpoint.py',
        'scripts/formal_task_runtime.py','scripts/ci/formal_progress.py','docs/reports/phase4_i2c_cold_interface.json',
        '.github/workflows/i2c-warm-abc.yaml'}
    before={n:sha(ROOT/n) for n in sorted(names)};native=out/'native';_,compiler=prepare(native);check_direct_graph(native,context)
    inputs=dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),source_sha256=before,
        source_context=context,task=task,accepted=False,profile='internal',timing=PROFILES['internal'],bound_clocks=1500,
        engine='abc bmc3',timeout_seconds=timeout_seconds,
        transformation='Only replace proof engine smtbmc z3 with abc bmc3 in original bit-mapped warm-readback configuration. All native/compiled sources, assertions, assumptions, internal schedule, depth1500 and completion deadline1490 unchanged.')
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    expect='PASS'
    if task=='wrong_readback':
        p=native/'service.sv';p.write_text(replace_once(p.read_text(),'memory_data<=(stored_valid && memory_addr==write_address) ? stored : initial_word(memory_addr);',"memory_data<=(stored_valid && memory_addr==write_address) ? (stored ^ 16'd1) : initial_word(memory_addr);"));expect='FAIL'
    with monitor(out):result=run_checkpoint('proof.sby',native,'safety',out/'safety',expect,'abc bmc3',timeout_seconds=timeout_seconds)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('ABC warm-readback inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,result=result,compiler_report=compiler,phase4_gate_complete=False,
        scope='Controlled solver comparison for same1500-clock all-byte cold-write/warm-pointer/repeated-START/stored-data-read/NACK/STOP completion obligation or actual native wrong-readback control. No new premise, unbounded/arbitrary-queued/recovery/full-timing/L5b acceptance; actual engine/config/snapshot/log/status and real fault VCD need independent acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--task',choices=['bounded','wrong_readback'],required=True);p.add_argument('--prepare-only',action='store_true')
    p.add_argument('--timeout-seconds',type=int,choices=[7200,18000],default=7200)
    a=p.parse_args();main(a.task,a.prepare_only,a.timeout_seconds)
