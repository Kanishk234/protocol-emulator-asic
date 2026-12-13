"""Replay the preserved warm ABC fault witness with pinned smtbmc."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs
from formal_i2c_prefix_composition import replace_once
from formal_i2c_warm_abc import prepare
from formal_task_checkpoint import dump_config,snapshot_manifest
from phase4_abc_witness_recovery import legacy_map,run_phase
from phase4_pin_remaining_campaign import fresh_output
from phase4_warm_readback_accept import bad_readback


def verify_original(artifacts,scratch):
    inputs=json.loads((artifacts/'inputs.json').read_text())
    if (str(inputs.get('ci_run'))!='49074081502' or inputs.get('task')!='wrong_readback'
            or inputs.get('engine')!='abc bmc3' or inputs.get('profile')!='internal'
            or inputs.get('bound_clocks')!=1500):raise ValueError('Different warm ABC control')
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    context=context_inputs(parent)
    expected=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_warm_abc.py','scripts/formal_i2c_warm_readback.py',
        'scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'scripts/ci/formal_progress.py','docs/reports/phase4_i2c_cold_interface.json',
        '.github/workflows/i2c-warm-abc.yaml'}
    if set(inputs['source_sha256'])!=expected or inputs['source_context']!=context:
        raise ValueError('Different warm ABC source inventory/context')
    revision=inputs['source_revision']
    for name,digest in inputs['source_sha256'].items():
        try:
            historical=subprocess.run(['git','show',revision+':'+name],cwd=ROOT,
                check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE).stdout
        except subprocess.CalledProcessError as exc:
            raise ValueError('Cannot retrieve original warm ABC source: '+name) from exc
        if hashlib.sha256(historical).hexdigest()!=digest:
            raise ValueError('Original warm ABC source does not match its recorded revision: '+name)
    native=scratch/'native';prepare(native)
    p=native/'service.sv'
    p.write_text(replace_once(p.read_text(),
        'memory_data<=(stored_valid && memory_addr==write_address) ? stored : initial_word(memory_addr);',
        "memory_data<=(stored_valid && memory_addr==write_address) ? (stored ^ 16'd1) : initial_word(memory_addr);"))
    for p in native.iterdir():
        if p.is_file() and p.read_bytes()!=(artifacts/'native'/p.name).read_bytes():
            raise ValueError('Different warm ABC native snapshot: '+p.name)
    config=dump_config('proof.sby',native,'safety');saved=artifacts/'safety'
    snapshots=snapshot_manifest(config,native)
    if ((saved/'config.sby').read_text().strip()!=config.strip()
            or any(sha(saved/'src'/n)!=digest for n,digest in snapshots.items())):
        raise ValueError('Different warm ABC formal config/source')
    text=(artifacts/'safety.log').read_text()
    failure=re.search(r'Output (\d+) of miter .* was asserted in frame (\d+)\. Time =\s*([0-9.]+) sec',text)
    if ((saved/'status').read_text().split()[0]!='ERROR' or not failure
            or 'DONE (ERROR, rc=16)' not in text or 'Could not determine aigsmt status' not in text
            or 'ywio.py' not in text or 'AssertionError' not in text):
        raise ValueError('Missing original warm ABC witness-converter ERROR')
    if (int(failure[1]),int(failure[2]))!=(228,1081):
        raise ValueError('Unexpected warm ABC violating output/frame')
    names=['model/design_aiger.aig','model/design_aiger.aim','model/design_aiger.ywa',
        'model/design_smt2.smt2','engine_0/trace.aiw']
    hashes={n:sha(saved/n) for n in names}
    if (saved/'model/design_smt2.smt2').read_text().count('; yosys-smt2-assert ')==0:
        raise ValueError('Empty warm ABC assertion model')
    return inputs,dict(original_log_sha256=sha(artifacts/'safety.log'),inputs_sha256=sha(artifacts/'inputs.json'),
        task_config_sha256=sha(saved/'config.sby'),generated_inputs_sha256=snapshots,
        models_and_witness_sha256=hashes,engine_output=int(failure[1]),engine_frame=int(failure[2]),
        engine_seconds=float(failure[3]))


def main(artifacts,out,verify_only=False):
    artifacts,out=Path(artifacts).resolve(),Path(out).resolve();fresh_output(out)
    inputs,original=verify_original(artifacts,out)
    adapted=out/'legacy.aim';adapter=legacy_map(artifacts/'safety/model/design_aiger.aim',adapted)
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_warm_abc_recovery.py',
        'scripts/ci/phase4_abc_witness_recovery.py','scripts/ci/phase4_warm_readback_accept.py',
        'scripts/ci/phase4_pin_remaining_campaign.py','.github/workflows/warm-abc-witness-recovery.yaml']}
    (out/'inputs.json').write_text(json.dumps(dict(original_inputs=inputs,original_evidence=original,
        recovery_source_sha256=sources,timeout_seconds=9000,
        budget_rationale='The prior exact witness-sufficiency replay timed out at3600s after checking through frame897; the known violation is frame1081. This retry changes only replay wall-clock budget.',
        map_adapter=adapter,accepted=False),indent=2)+'\n')
    if verify_only:
        print('Original warm native graph, converter ERROR and witness preserved; no replay run');return
    cwd=artifacts/'safety';base=['yosys-smtbmc','-s','z3','--noprogress','--aig',
        str(adapted)+':engine_0/trace.aiw','--aig-noheader']
    rc,text,check=run_phase(base+['--check-witness','model/design_smt2.smt2'],cwd,out,'force_failure',timeout_seconds=9000)
    if rc!=0 or 'Checking witness constraints...' not in text or 'Status: PASSED' not in text:
        raise ValueError('Warm AIG constraints do not force native assertion failure')
    trace=out/'trace.vcd'
    rc,text,replay=run_phase(base+['--dump-vcd',str(trace),'--dump-yw',str(out/'trace.yw'),
        'model/design_smt2.smt2'],cwd,out,'native_trace',timeout_seconds=9000)
    if rc!=1 or 'BMC failed!' not in text or 'Status: FAILED' not in text or not trace.is_file():
        raise ValueError('No actual warm native formal FAIL/VCD replay')
    decoded=bad_readback(trace)
    if original['models_and_witness_sha256']!={n:sha(cwd/n) for n in original['models_and_witness_sha256']}:
        raise ValueError('Warm ABC source models changed during replay')
    if sources!={n:sha(ROOT/n) for n in sources}:raise ValueError('Warm recovery source changed')
    (out/'result.json').write_text(json.dumps(dict(ci_run=os.environ.get('GITHUB_RUN_ID'),
        source_revision=os.environ.get('GITHUB_SHA'),original_inputs=inputs,original_evidence=original,
        budget_rationale='The prior exact witness-sufficiency replay timed out at3600s after checking through frame897; the known violation is frame1081. This retry changes only replay wall-clock budget.',
        original_status='ERROR',map_adapter=adapter,witness_sufficiency=check,native_replay=replay,
        trace_sha256=sha(trace),decoded_faults=decoded,recovery_source_sha256=sources,
        timeout_seconds=9000,
        accepted=False,phase4_gate_complete=False,
        scope='Separate warm native SMT witness sufficiency and actual corrupted-SRAM-return FAIL/VCD replay. Original ABC converter ERROR remains ERROR; no positive warm BMC, unbounded, arbitrary transaction, full timing or L5b acceptance.'),indent=2)+'\n')
    print('Warm corrupted-return witness replayed and decoded:',decoded,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--output',type=Path,default=ROOT/'build/warm-abc-witness-recovery');p.add_argument('--verify-only',action='store_true')
    a=p.parse_args();main(a.artifacts,a.output,a.verify_only)
