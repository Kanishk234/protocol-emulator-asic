"""Record exact failure/timeout outcomes of warm ABC campaign49074081502."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs
from formal_i2c_warm_abc import prepare
from phase4_abc_witness_recovery import legacy_map
from phase4_pin_remaining_campaign import fresh_output
from phase4_warm_abc_recovery import verify_original


def main(artifacts,output):
    artifacts,output=Path(artifacts).resolve(),Path(output).resolve();output.unlink(missing_ok=True)
    bounded=artifacts/'i2c-warm-abc-bounded';fault=artifacts/'i2c-warm-abc-wrong_readback'
    inputs=json.loads((bounded/'inputs.json').read_text())
    if (str(inputs.get('ci_run'))!='49074081502' or inputs.get('task')!='bounded'
            or inputs.get('engine')!='abc bmc3' or inputs.get('bound_clocks')!=1500):
        raise ValueError('Different warm positive task')
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());ctx=context_inputs(parent)
    expected=set(parent['source_sha256'])|set(ctx['bound_input_paths'])|{
        'scripts/formal_i2c_warm_abc.py','scripts/formal_i2c_warm_readback.py',
        'scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py','scripts/ci/formal_progress.py',
        'docs/reports/phase4_i2c_cold_interface.json','.github/workflows/i2c-warm-abc.yaml'}
    if set(inputs['source_sha256'])!=expected or inputs['source_context']!=ctx:
        raise ValueError('Different warm positive source inventory/context')
    if any(sha(ROOT/n)!=digest for n,digest in inputs['source_sha256'].items()):
        raise ValueError('Warm positive source changed')
    scratch=ROOT/'build/warm-abc-failure-review-state-49074081502';fresh_output(scratch)
    (scratch/'inputs.json').write_text(json.dumps(dict(ci_run=inputs['ci_run'],source_revision=inputs['source_revision']))+'\n')
    native=scratch/'native';prepare(native)
    for p in native.iterdir():
        if p.is_file() and p.read_bytes()!=(bounded/'native'/p.name).read_bytes():
            raise ValueError('Different warm positive graph snapshot: '+p.name)
    timeout=json.loads((bounded/'safety.timeout.json').read_text())
    text=(bounded/'safety.log').read_text()
    frames=re.findall(r'engine_0: (\d+) \+ : Var =',text)
    config=(bounded/'safety/config.sby').read_text()
    if (timeout.get('status')!='TIMEOUT' or timeout.get('accepted') is not False
            or timeout.get('engine')!='abc bmc3' or timeout.get('timeout_seconds')!=7200
            or timeout.get('log_sha256')!=sha(bounded/'safety.log')
            or '[options]\nmode bmc\ndepth 1500' not in config or '[engines]\nabc bmc3' not in config
            or not frames or int(frames[-1])!=1274 or 'Keyboard interrupt or external termination signal' not in text
            or (bounded/'result.json').exists()):
        raise ValueError('Warm positive is not the retained controlled timeout at frame1274')
    original_inputs,original=verify_original(fault,scratch/'control')
    if original_inputs!=json.loads((fault/'inputs.json').read_text()):raise ValueError('Warm control input mismatch')
    adapted=scratch/'control-adapted.aim';adapter=legacy_map(fault/'safety/model/design_aiger.aim',adapted)
    # Bind the control to the same source, compiled inputs and profile as the positive task.
    if (original_inputs['source_revision']!=inputs['source_revision']
            or original_inputs['source_sha256']!=inputs['source_sha256']
            or original_inputs['source_context']!=inputs['source_context']):
        raise ValueError('Warm positive and control obligations use different source inputs')
    report=dict(ci_run=inputs['ci_run'],source_revision=inputs['source_revision'],
        positive=dict(status='TIMEOUT',accepted=False,engine='abc bmc3',timeout_seconds=7200,
            last_abc_frame=int(frames[-1]),timeout_sha256=sha(bounded/'safety.timeout.json'),
            log_sha256=sha(bounded/'safety.log'),inputs_sha256=sha(bounded/'inputs.json'),
            model_sha256=sha(bounded/'safety/model/design_aiger.aig')),
        control=dict(status='ERROR',accepted=False,engine='abc bmc3',output=original['engine_output'],
            frame=original['engine_frame'],seconds=original['engine_seconds'],
            converter='pinned yosys-witness aiw2yw assertion on unmapped legacy witness inputs',
            evidence=original,inputs_sha256=sha(fault/'inputs.json'),map_adapter=adapter),
        same_source_and_compiled_inputs=True,source_sha256=inputs['source_sha256'],
        reviewer_sha256=sha(Path(__file__)),accepted=False,phase4_gate_complete=False,
        scope='Warm all-byte positive BMC timed out before completing1500 frames; actual wrong-readback search found a violation at frame1081 but conversion ended ERROR without native VCD. No positive theorem or accepted fault control. Use separate direct-AIG native witness recovery; do not change original statuses.')
    output.write_text(json.dumps(report,indent=2)+'\n')
    print('Warm ABC outcome verified: positive TIMEOUT at frame1274; control ERROR after output228/frame1081')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--output',type=Path,default=ROOT/'docs/reports/phase4_warm_abc_failure_49074081502.json')
    a=p.parse_args();main(a.artifacts,a.output)
