"""Independently recover warm readback BMC or its native SRAM-return fault."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_warm_readback import prepare,PROFILES
from formal_i2c_native_inputs import context_inputs
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config,recover,snapshot_manifest
from phase4_generic_write_accept import aig_metrics

FIELDS=set('active warm_started write_done stored_valid stored write_pointer write_data memory_en memory_we memory_addr memory_data'.split())


def frames(path):
    scope=[];names={};values={};now=None
    with Path(path).open() as stream:
        for line in stream:
            words=line.split()
            if not words:continue
            if words[0]=='$scope':scope.append(words[2])
            elif words[0]=='$upscope':scope.pop()
            elif words[0]=='$var' and scope==['i2c_first_ack'] and words[4] in FIELDS:names[words[4]]=words[3]
            elif line.startswith('#'):
                if now is not None and now%10==0:yield now//10,{n:values.get(c) for n,c in names.items()}
                now=int(line[1:])
            elif line.startswith('b'):
                bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<=set('01') else None
            elif line[0] in '01xz':values[line[1:].strip()]=int(line[0]) if line[0] in '01' else None
    if set(names)!=FIELDS:raise ValueError('Missing native warm return observations')
    if now is not None and now%10==0:yield now//10,{n:values.get(c) for n,c in names.items()}


def bad_readback(path):
    previous=None;bad=[]
    for clock,row in frames(path):
        if previous is not None:
            prior_clock,request=previous
            if (request.get('active')==1 and request.get('warm_started')==1
                    and request.get('memory_en')==1 and request.get('memory_we')==0
                    and request.get('memory_addr')==32+request.get('write_pointer',-1000)):
                if clock!=prior_clock+1 or any(type(request.get(n)) is not int for n in FIELDS-{'memory_data'}):
                    raise ValueError('Unknown or discontinuous warm SRAM request')
                if request['write_done']!=1 or request['stored_valid']!=1 or request['stored']!=request['write_data']:
                    raise ValueError('Missing prior actual cold store')
                if row.get('memory_data')!=(request['write_data']^1):raise ValueError('Wrong native readback corruption')
                bad.append(dict(request_clock=prior_clock,return_clock=clock,pointer=request['write_pointer'],
                    address=request['memory_addr'],expected_data=request['write_data'],actual_data=row['memory_data']))
        previous=(clock,row)
    if not bad:raise ValueError('Missing actual warm readback corruption')
    return bad


def timeout_progress(record,text,log_digest):
    if (record.get('status')!='TIMEOUT' or record.get('accepted') is not False
            or record.get('timeout_seconds')!=7200 or record.get('engine')!='smtbmc z3'
            or record.get('log_sha256')!=log_digest or not 7200<=record.get('seconds',0)<7230
            or 'external termination signal' not in text or 'DONE (' in text):
        raise ValueError('Missing actual controlled warm timeout')
    steps=re.findall(r'Checking (assumptions|assertions) in step (\d+)',text)
    if not steps:raise ValueError('Missing actual warm solver progress')
    return dict(kind=steps[-1][0],step=int(steps[-1][1]))


def main(artifacts,output,review_timeout=False):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    inputs=json.loads((artifacts/'inputs.json').read_text())
    if review_timeout and (artifacts/'result.json').exists():raise ValueError('Timeout review found a completed result')
    report=inputs if review_timeout else json.loads((artifacts/'result.json').read_text())
    if any(report.get(k)!=v for k,v in inputs.items()):raise ValueError('Warm input/result mismatch')
    if not str(report.get('ci_run','')).isdecimal() or not re.fullmatch('[0-9a-f]{40}',report.get('source_revision','')):
        raise ValueError('Missing source-bound cloud identity')
    abc=report.get('engine')=='abc bmc3'
    if report.get('engine') not in [None,'abc bmc3']:raise ValueError('Unknown warm proof engine')
    if abc and review_timeout:raise ValueError('ABC timeout is not a completed warm proof')
    budget=report.get('timeout_seconds',7200)
    if budget not in [7200,18000]:raise ValueError('Unknown warm ABC timeout budget')
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text());context=context_inputs(parent)
    expected=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_warm_readback.py','scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py','docs/reports/phase4_i2c_cold_interface.json',
        '.github/workflows/i2c-warm-readback.yaml'}
    if abc:
        expected.discard('.github/workflows/i2c-warm-readback.yaml')
        expected|={'scripts/formal_i2c_warm_abc.py','scripts/ci/formal_progress.py','.github/workflows/i2c-warm-abc.yaml'}
        if report.get('transformation')!='Only replace proof engine smtbmc z3 with abc bmc3 in original bit-mapped warm-readback configuration. All native/compiled sources, assertions, assumptions, internal schedule, depth1500 and completion deadline1490 unchanged.':
            raise ValueError('Unknown warm ABC transformation')
    if set(report['source_sha256'])!=expected:raise ValueError('Incomplete warm source inventory')
    if report['source_context']!=context:raise ValueError('Different qualified warm context')
    for name,digest in report['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed warm input: '+name)
    task,profile=report['task'],report['profile']
    if task not in ['bounded','wrong_readback'] or profile not in PROFILES:raise ValueError('Unknown warm task/profile')
    if abc and profile!='internal':raise ValueError('Unreviewed ABC warm timing profile')
    timing=PROFILES[profile]
    if report['timing']!=timing or report['bound_clocks']!=timing['bound']:raise ValueError('Different warm bound/timing')
    name=('abc-' if abc else '')+profile+'-'+task
    source=ROOT/'build/warm-readback-independent-review'/name/'native'
    _,compiler=prepare(source,profile=profile)
    if abc:
        reference={p.name:p.read_bytes() for p in source.iterdir() if p.is_file()}
        from formal_i2c_warm_abc import prepare as abc_prepare
        abc_prepare(source)
        for name,content in reference.items():
            wanted=content.replace(b'proof: smtbmc z3',b'proof: abc bmc3',1) if name=='proof.sby' else content
            if (source/name).read_bytes()!=wanted:raise ValueError('Changed ABC warm obligation: '+name)
    if not review_timeout and compiler!=report['compiler_report']:raise ValueError('Different warm compiler report')
    if task=='wrong_readback':
        p=source/'service.sv';p.write_text(replace_once(p.read_text(),
            'memory_data<=(stored_valid && memory_addr==write_address) ? stored : initial_word(memory_addr);',
            "memory_data<=(stored_valid && memory_addr==write_address) ? (stored ^ 16'd1) : initial_word(memory_addr);"))
    if {p.name for p in source.iterdir() if p.is_file()}!={p.name for p in (artifacts/'native').iterdir() if p.is_file()}:
        raise ValueError('Different warm snapshot inventory')
    for p in source.iterdir():
        if p.is_file() and p.read_bytes()!=(artifacts/'native'/p.name).read_bytes():raise ValueError('Different warm snapshot: '+p.name)
    config=dump_config('proof.sby',source,'safety')
    if review_timeout:
        task_dir=artifacts/'safety';log=artifacts/'safety.log';text=log.read_text()
        receipt=artifacts/'safety.timeout.json';record=json.loads(receipt.read_text())
        if ((task_dir/'config.sby').read_text().strip()!=config.strip()
                or config.split('[engines]',1)[1].split('[script]',1)[0].strip()!='smtbmc z3'):
            raise ValueError('Different timed-out warm task configuration')
        snapshots=snapshot_manifest(config,source)
        if any(sha(task_dir/'src'/n)!=digest for n,digest in snapshots.items()):raise ValueError('Different timed-out warm source')
        progress=timeout_progress(record,text,sha(log))
        output.write_text(json.dumps(dict(ci_run=report['ci_run'],source_revision=report['source_revision'],task=task,
            profile=profile,status='TIMEOUT',accepted=False,phase4_gate_complete=False,
            source_sha256=report['source_sha256'],inputs_sha256=sha(artifacts/'inputs.json'),
            timeout_receipt_sha256=sha(receipt),timeout=record,task_config_sha256=sha(task_dir/'config.sby'),
            generated_inputs_sha256=snapshots,last_check=progress,
            compiler_report=compiler,reviewer_sha256=sha(Path(__file__)),
            scope='Source/config-bound controlled solver timeout only; no positive theorem or fault counterexample accepted.'),indent=2)+'\n')
        print('Warm readback',task,'TIMEOUT; last check',progress);return
    expected='PASS' if task=='bounded' else 'FAIL'
    result=recover(config,source,artifacts/'safety',expected,'abc bmc3' if abc else 'smtbmc z3')
    for key in ['status','engine','log_sha256','task_config_sha256','status_sha256','generated_inputs_sha256','witnesses_sha256']:
        if result[key]!=report['result'][key]:raise ValueError('Warm solver record differs: '+key)
    metrics=aig_metrics(artifacts/'safety/model/design_aiger.aig') if abc else None
    if task=='bounded' and abc:
        if not re.search(r'No output asserted in 1500 frames\.',(artifacts/'safety.log').read_text()):
            raise ValueError('Missing complete1500-frame ABC warm BMC')
    if task=='bounded' and not abc:
        log=(artifacts/'safety.log').read_text();last=timing['bound']-1
        if f'Checking assertions in step {last}' not in log or f'Checking assumptions in step {last}' not in log or 'Status: passed' not in log:
            raise ValueError('Missing complete warm bounded check')
    decoded={name:bad_readback(artifacts/'safety'/name) for name in result['witnesses_sha256']} if task=='wrong_readback' else {}
    output.write_text(json.dumps(dict(ci_run=report['ci_run'],source_revision=report['source_revision'],task=task,profile=profile,
        engine='abc bmc3' if abc else 'smtbmc z3',model_metrics=metrics,
        source_sha256=report['source_sha256'],result_sha256=sha(artifacts/'result.json'),inputs_sha256=sha(artifacts/'inputs.json'),
        proof=result,decoded_faults=decoded,accepted=True,phase4_gate_complete=False,reviewer_sha256=sha(Path(__file__)),
        scope='Named fixed-schedule all-byte warm readback BMC or actual native corrupted SRAM-return control only. No unbounded, arbitrary queued/recovery, full timing or complete L5b acceptance.'),indent=2)+'\n')
    print('Warm readback',profile,task,expected,'independently recovered')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--timeout',action='store_true',help='Record actual controlled timeout with accepted=false; never accept as proof')
    a=p.parse_args();main(a.artifacts,a.output,a.timeout)
