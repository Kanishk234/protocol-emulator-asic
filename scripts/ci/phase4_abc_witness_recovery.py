"""Replay the preserved ABC fault witness using pinned smtbmc's direct AIG reader."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_generic_abc import prepare
from formal_i2c_native_inputs import context_inputs
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config,snapshot_manifest
from formal_task_runtime import stop_group
from phase4_generic_write_accept import bad_store
from phase4_pin_remaining_campaign import fresh_output
from formal_progress import monitor


def legacy_map(source,target):
    rows=Path(source).read_text().splitlines(keepends=True);kept=[];metadata=[]
    for row in rows:
        words=row.split()
        if not words:kept.append(row);continue
        if words[0]=='ninitff':
            if len(words)!=2 or not words[1].isdecimal():raise ValueError('Malformed ninitff metadata')
            metadata.append(int(words[1]));continue
        if words[0] not in ['input','init','latch','invlatch','output','wire']:raise ValueError('Unknown AIG mapping row; refuse to drop constraints')
        kept.append(row)
    if len(metadata)!=1:raise ValueError('Expected one unsupported ninitff metadata record')
    Path(target).write_text(''.join(kept))
    return dict(original_sha256=sha(source),adapted_sha256=sha(target),omitted_metadata=dict(ninitff=metadata[0]),
        semantic_mapping_rows_unchanged=True)


def verify_original(artifacts,out):
    inputs=json.loads((artifacts/'inputs.json').read_text())
    if (str(inputs['ci_run'])!='49071933979' or inputs['task']!='wrong_store'
            or inputs['engine']!='abc bmc3' or inputs['bound_clocks']!=650):raise ValueError('Different original ABC control')
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    expected=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_generic_abc.py','scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py','scripts/formal_task_checkpoint.py',
        'scripts/formal_task_runtime.py','scripts/ci/formal_progress.py','docs/reports/phase4_i2c_cold_interface.json',
        '.github/workflows/i2c-generic-abc.yaml'}
    if set(inputs['source_sha256'])!=expected or inputs['source_context']!=context:raise ValueError('Different original ABC source inventory/context')
    if any(sha(ROOT/n)!=digest for n,digest in inputs['source_sha256'].items()):raise ValueError('Original ABC input changed')
    native=out/'native';prepare(native)
    p=native/'trw_lane.v';p.write_text(replace_once(p.read_text(),'assign mem_wdata = acc_wd;',"assign mem_wdata = acc_wd ^ 16'd1;"))
    for p in native.iterdir():
        if p.is_file() and p.read_bytes()!=(artifacts/'native'/p.name).read_bytes():raise ValueError('Different original ABC snapshot: '+p.name)
    config=dump_config('proof.sby',native,'safety');saved=artifacts/'safety'
    snapshots=snapshot_manifest(config,native)
    if ((saved/'config.sby').read_text().strip()!=config.strip()
            or any(sha(saved/'src'/n)!=digest for n,digest in snapshots.items())):raise ValueError('Different original formal config/source')
    text=(artifacts/'safety.log').read_text()
    failure=re.search(r'Output (\d+) of miter .* was asserted in frame (\d+)\. Time =\s*([0-9.]+) sec',text)
    if ((saved/'status').read_text().split()[0]!='ERROR' or not failure
            or 'DONE (ERROR, rc=16)' not in text or 'Could not determine aigsmt status' not in text
            or 'ywio.py' not in text or 'AssertionError' not in text):raise ValueError('Missing original ABC converter failure')
    files=['model/design_aiger.aig','model/design_aiger.aim','model/design_aiger.ywa',
        'model/design_smt2.smt2','engine_0/trace.aiw']
    hashes={n:sha(saved/n) for n in files}
    if (saved/'model/design_smt2.smt2').read_text().count('; yosys-smt2-assert ')==0:raise ValueError('Empty saved SMT assertion model')
    return inputs,dict(original_log_sha256=sha(artifacts/'safety.log'),inputs_sha256=sha(artifacts/'inputs.json'),
        task_config_sha256=sha(saved/'config.sby'),generated_inputs_sha256=snapshots,models_and_witness_sha256=hashes,
        engine_output=int(failure[1]),engine_frame=int(failure[2]),engine_seconds=float(failure[3]))


def run_phase(command,cwd,out,name,timeout_seconds=3600):
    if timeout_seconds not in [3600, 9000]:
        raise ValueError('Unreviewed witness replay timeout budget')
    log=out/(name+'.log');link=out/'safety.log'
    if link.is_symlink():link.unlink()
    elif link.exists():raise ValueError('Preserve unexplained recovery progress file')
    link.symlink_to(log.name)
    begin=time.monotonic();print(name,'start; budget'+str(timeout_seconds)+'s',flush=True)
    with log.open('w') as stream,monitor(out):
        process=subprocess.Popen(command,cwd=cwd,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        try:rc=process.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            stop_group(process);(out/(name+'.timeout.json')).write_text(json.dumps(dict(status='TIMEOUT',accepted=False,
                timeout_seconds=timeout_seconds,seconds=time.monotonic()-begin,log_sha256=sha(log)),indent=2)+'\n')
            raise RuntimeError('Witness recovery timeout; no acceptance') from None
        except BaseException:stop_group(process);raise
    return rc,log.read_text(),dict(command=command,timeout_seconds=timeout_seconds,
        seconds=round(time.monotonic()-begin,3),returncode=rc,log_sha256=sha(log))


def main(artifacts,out,verify_only=False):
    artifacts,out=Path(artifacts).resolve(),Path(out).resolve();fresh_output(out)
    inputs,original=verify_original(artifacts,out)
    adapted=out/'legacy.aim';adapter=legacy_map(artifacts/'safety/model/design_aiger.aim',adapted)
    recovery_sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_abc_witness_recovery.py',
        'scripts/ci/phase4_generic_write_accept.py','scripts/ci/phase4_pin_remaining_campaign.py',
        '.github/workflows/abc-witness-recovery.yaml']}
    (out/'inputs.json').write_text(json.dumps(dict(original_inputs=inputs,original_evidence=original,
        recovery_source_sha256=recovery_sources,map_adapter=adapter,accepted=False),indent=2)+'\n')
    if verify_only:print('Original qualified graph and ERROR/witness preserved; no replay acceptance');return
    cwd=artifacts/'safety'
    base=['yosys-smtbmc','-s','z3','--noprogress','--aig',str(adapted)+':engine_0/trace.aiw','--aig-noheader']
    rc,text,check=run_phase(base+['--check-witness','model/design_smt2.smt2'],cwd,out,'force_failure')
    if rc!=0 or 'Checking witness constraints...' not in text or 'Status: PASSED' not in text:
        raise ValueError('Preserved AIG constraints do not independently force native assertion failure')
    trace=out/'trace.vcd'
    rc,text,replay=run_phase(base+['--dump-vcd',str(trace),'--dump-yw',str(out/'trace.yw'),'model/design_smt2.smt2'],cwd,out,'native_trace')
    if rc!=1 or 'BMC failed!' not in text or 'Status: FAILED' not in text or not trace.is_file():
        raise ValueError('No actual native formal FAIL/VCD from preserved witness')
    decoded=bad_store(trace)
    if original['models_and_witness_sha256']!={n:sha(cwd/n) for n in original['models_and_witness_sha256']}:
        raise ValueError('Original engine/model/witness evidence changed during replay')
    if recovery_sources!={n:sha(ROOT/n) for n in recovery_sources}:raise ValueError('Witness recovery source changed')
    (out/'result.json').write_text(json.dumps(dict(ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),
        original_inputs=inputs,original_evidence=original,original_status='ERROR',map_adapter=adapter,witness_sufficiency=check,native_replay=replay,
        trace_sha256=sha(trace),decoded_faults=decoded,recovery_source_sha256=recovery_sources,accepted=False,phase4_gate_complete=False,
        scope='Separate native SMT witness-sufficiency check and actual fault FAIL/VCD replay using pinned direct AIG reader. Original ABC converter ERROR remains ERROR. No rerun of ABC search, native/oracle/assumption edits, positive theorem or L5b acceptance; independent recovery acceptance still required.'),indent=2)+'\n')
    print('Preserved witness forces failure; actual native wrong store:',decoded,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--output',type=Path,default=ROOT/'build/abc-witness-recovery');p.add_argument('--verify-only',action='store_true')
    a=p.parse_args();main(a.artifacts,a.output,a.verify_only)
