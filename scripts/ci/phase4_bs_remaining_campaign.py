"""Run five new BITSYNC cases on exact qualified hardware; retain overlay provenance."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
from phase4_coverage import ROOT,sha,case_inventory,validate_xml
from verify_integrated_candidate import verify,CURRENT_MANIFEST

MODULE='test_pin_bs_remaining'
OVERLAY='test_internal/pin/'+MODULE+'.py'


def snapshot(candidate):
    names=subprocess.check_output(['git','ls-files','-z','src','macro','programs',
        'spec','tools','test_internal','scripts/ci','requirements-dev.txt'],cwd=candidate).decode().split('\0')
    return {n:sha(candidate/n) for n in names if n}


def fresh_output(output):
    output=Path(output)
    if output.exists() and any(output.iterdir()):
        if not (output/'inputs.json').is_file():
            raise ValueError('Preserve unexplained campaign output: '+str(output))
        archived=output.with_name(output.name+'-previous-'+str(time.time_ns()))
        output.rename(archived)
    output.mkdir(parents=True,exist_ok=True)


def collect(candidate,output,full,simulator):
    candidate,output=Path(candidate).resolve(),Path(output).resolve()
    fresh_output(output)
    if full!=1 or simulator not in ['icarus','verilator']:raise ValueError('Invalid pin campaign setting')
    qualification=verify(ROOT)
    manifest=json.loads((ROOT/CURRENT_MANIFEST).read_text())
    for name,digest in manifest['physical_inputs'].items():
        if sha(candidate/name)!=digest:raise ValueError('Unqualified candidate input: '+name)
    if subprocess.check_output(['git','status','--porcelain','--untracked-files=no'],cwd=candidate):
        raise ValueError('Candidate tracked files have changes')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=candidate,text=True).strip()
    before=snapshot(candidate)
    if OVERLAY in before:raise ValueError('Use a baseline candidate without the new overlay test')
    target=candidate/OVERLAY
    if target.exists() and sha(target)!=sha(ROOT/OVERLAY):raise ValueError('Preserve unexplained candidate overlay')
    shutil.copyfile(ROOT/OVERLAY,target)
    # Record the new stimulus separately; never pretend it belonged to the
    # original candidate revision or mutate the original baseline inventory.
    overlay=dict(path=OVERLAY,sha256=sha(target),source_revision=os.environ.get('GITHUB_SHA'))
    expected=case_inventory(candidate/'test_internal/pin',[MODULE])
    if len(expected)!=5:raise ValueError('Changed reviewed pin testcase inventory')
    version=subprocess.check_output([simulator if simulator=='verilator' else 'iverilog','--version' if simulator=='verilator' else '-V'],text=True,stderr=subprocess.STDOUT).splitlines()[0]
    if simulator=='verilator' and not version.startswith('Verilator 5.049 '):
        raise ValueError('Coverage requires the pinned baseline Verilator5.049')
    inputs=dict(candidate_revision=revision,ci_run=os.environ.get('GITHUB_RUN_ID'),
        orchestration_revision=os.environ.get('GITHUB_SHA'),input_sha256=before,overlay=overlay,
        qualification=qualification,simulator_version=version,full=full,simulator=simulator,
        runner_sha256=sha(Path(__file__)))
    (output/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    env=dict(os.environ)
    for name in ['TESTCASE','COCOTB_TESTCASE','TRIPWIRE_SKIP_SIGROK','COCOTB_RESOLVE_X']:env.pop(name,None)
    env['PYTHONPATH']=str(candidate/'tools')+os.pathsep+str(ROOT/'scripts/ci')
    env['TRIPWIRE_BS_REMAINING_RESULT']=str(output/'witness')
    xml=output/'results.xml';database=output/'coverage.dat'
    args=['make','-C',str(candidate/'test_internal/pin'),'SIM='+simulator,'FULL='+str(full),
          'COCOTB_TEST_MODULES='+MODULE,'COCOTB_RESULTS_FILE='+str(xml)]
    if simulator=='verilator':
        env['EXTRA_ARGS']='--coverage'
        args.append('SIM_ARGS=+verilator+coverage+file+'+str(database))
    with (output/'simulation.log').open('w') as log:subprocess.run(args,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    count=validate_xml(xml,expected)
    witnesses=sorted(output.glob('witness-*.json'))
    if count!=5 or len(witnesses)!=5:raise ValueError('Incomplete new native pin tests/witnesses')
    for p in witnesses:
        witness=json.loads(p.read_text())
        if witness['full']!=bool(full):raise ValueError('Wrong native FULL setting')
        for name,digest in witness['source_sha256'].items():
            expected_digest=overlay['sha256'] if name==OVERLAY else before.get(name)
            if expected_digest!=digest:raise ValueError('Changed native witness input: '+name)
    if before!=snapshot(candidate) or sha(target)!=overlay['sha256']:
        raise ValueError('Candidate or overlay inputs changed during run')
    if simulator=='verilator' and not database.is_file():raise ValueError('Missing raw native counters')
    artifacts={p.name:sha(p) for p in output.iterdir() if p.is_file() and p.name!='campaign.json'}
    result=dict(**inputs,expected_tests=sorted(expected),tests=count,failures=0,skips=0,
        artifact_sha256=artifacts,phase4_gate_complete=False,
        scope='Five new finite native BITSYNC readback/status-backpressure/JAM/SE0 cases on exact qualified hardware with explicit new test overlay. Raw counters and original baseline inventory remain separate. No coverage-hit or gate claim until matching-identity review.')
    (output/'campaign.json').write_text(json.dumps(result,indent=2)+'\n')
    print(simulator,'FULL',full,'five exact new BITSYNC cases PASS; raw artifacts retained')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate',type=Path,default=Path('candidate'));p.add_argument('--full',type=int,choices=[1],required=True)
    p.add_argument('--simulator',choices=['icarus','verilator'],required=True)
    a=p.parse_args();collect(a.candidate,ROOT/'build/bs-remaining'/f'{a.simulator}-full{a.full}',a.full,a.simulator)
