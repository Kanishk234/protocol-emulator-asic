"""Recover actual history/word-level timeout diagnostics without proof acceptance."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config,snapshot_manifest
from phase4_warm_readback_accept import timeout_progress


def main(variant,artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    if (artifacts/'result.json').exists():raise ValueError('Timeout review found completed result')
    inputs=json.loads((artifacts/'inputs.json').read_text())
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    expected=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_write_transaction.py','scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_native_inputs.py','scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'scripts/ci/formal_progress.py','docs/reports/phase4_i2c_cold_interface.json'}
    if variant=='history':
        expected|={'scripts/formal_i2c_transaction_history.py','scripts/formal_i2c_second_read_wire.py',
            'scripts/formal_i2c_next_read_command.py','scripts/formal_i2c_controller_response.py',
            'scripts/ci/phase4_i2c_read_scope_smoke.py','.github/workflows/i2c-transaction-history.yaml'}
        label=inputs['transaction']
        if label not in ['read','write'] or inputs['solver']!='z3' or inputs['timeout_seconds']!=7200:
            raise ValueError('Different history timeout task')
    elif variant=='wordlevel':
        expected|={'scripts/formal_i2c_wordlevel.py','scripts/formal_i2c_generic_write.py','.github/workflows/i2c-wordlevel.yaml'}
        label=inputs['task']
        if label not in ['bounded','wrong_store'] or inputs['bound_clocks']!=650 or inputs['transformation']!='Only remove explicit techmap from original generic-write SMT preparation. Native/compiled source, inputs, schedule, assertions, assumptions, bound and solver unchanged.':
            raise ValueError('Different word-level timeout task')
    else:raise ValueError('Unknown timeout experiment')
    if (inputs['accepted'] is not False or set(inputs['source_sha256'])!=expected or inputs['source_context']!=context
            or not str(inputs['ci_run']).isdecimal() or not re.fullmatch('[0-9a-f]{40}',inputs['source_revision'])):
        raise ValueError('Different source-bound timeout inputs')
    if any(sha(ROOT/n)!=digest for n,digest in inputs['source_sha256'].items()):raise ValueError('Changed original timeout input')
    source=ROOT/'build/i2c-solver-timeout-review'/(variant+'-'+label)/'native'
    if variant=='history':
        from formal_i2c_transaction_history import prepare
        _,compiler=prepare(source,label,'z3')
    else:
        from formal_i2c_wordlevel import prepare
        _,compiler=prepare(source)
        if label=='wrong_store':
            p=source/'trw_lane.v';p.write_text(replace_once(p.read_text(),'assign mem_wdata = acc_wd;',"assign mem_wdata = acc_wd ^ 16'd1;"))
    for p in source.iterdir():
        if p.is_file() and p.read_bytes()!=(artifacts/'native'/p.name).read_bytes():raise ValueError('Different timed-out native snapshot: '+p.name)
    config=dump_config('proof.sby',source,'safety');saved=artifacts/'safety';log=artifacts/'safety.log';text=log.read_text()
    snapshots=snapshot_manifest(config,source)
    if ((saved/'config.sby').read_text().strip()!=config.strip()
            or any(sha(saved/'src'/n)!=digest for n,digest in snapshots.items())):raise ValueError('Different timed-out task/config source')
    receipt=artifacts/'safety.timeout.json';timeout=json.loads(receipt.read_text());last=timeout_progress(timeout,text,sha(log))
    metrics=None
    if variant=='wordlevel':
        smt=saved/'model/design_smt2.smt2';model=smt.read_text()
        metrics=dict(smt_bytes=smt.stat().st_size,declared_functions=model.count('(declare-fun '),defined_functions=model.count('(define-fun '),
            assertions=model.count('; yosys-smt2-assert '),smt_sha256=sha(smt),accepted=False)
        if metrics['assertions']==0 or metrics!=json.loads((artifacts/'model-metrics.json').read_text()):raise ValueError('Different or empty actual SMT metrics')
    induction=re.findall(r'Trying induction in step (\d+)',text)
    workflow_log=artifacts.parent/'workflow.log'
    output.write_text(json.dumps(dict(variant=variant,task=label,status='TIMEOUT',accepted=False,phase4_gate_complete=False,
        ci_run=inputs['ci_run'],source_revision=inputs['source_revision'],source_sha256=inputs['source_sha256'],
        inputs_sha256=sha(artifacts/'inputs.json'),timeout_receipt_sha256=sha(receipt),timeout=timeout,last_check=last,
        last_induction_step=int(induction[-1]) if induction else None,model_metrics=metrics,
        task_config_sha256=sha(saved/'config.sby'),generated_inputs_sha256=snapshots,compiler_report=compiler,
        workflow_log_sha256=sha(workflow_log) if workflow_log.is_file() else None,
        reviewer_sha256=sha(Path(__file__)),scope='Exact regenerated source/config/snapshot-bound controlled timeout diagnostic only. No theorem, counterexample, fault-control or complete Phase4 acceptance.'),indent=2)+'\n')
    print(variant,label,'TIMEOUT;',last,'last induction',induction[-1:] if induction else None)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--variant',choices=['history','wordlevel'],required=True)
    p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.variant,a.artifacts,a.output)
