"""Recover generic cold-write bounded results or their actual native fault control."""
import argparse
import json
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_generic_write import prepare
from formal_i2c_native_inputs import context_inputs
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config,recover

FIELDS={'active','write_pointer','write_data','memory_en','memory_we','memory_addr','memory_wdata'}


def aig_metrics(path):
    path=Path(path)
    with path.open('rb') as stream:header=stream.readline().split()
    if len(header)<7 or header[0]!=b'aig' or int(header[6])==0:raise ValueError('Missing nonempty AIG assertion model')
    return dict(aig_bytes=path.stat().st_size,bad_properties=int(header[6]),aig_sha256=sha(path))


def bad_store(path):
    scope=[];names={};values={};now=None;bad=[]
    def save():
        if now is None or now%10:return
        row={name:values.get(code) for name,code in names.items()}
        if row.get('active') and row.get('memory_en') and row.get('memory_we'):
            if any(type(row.get(n)) is not int for n in FIELDS):raise ValueError('Unknown actual store observation')
            if row['memory_addr']!=32+row['write_pointer'] or row['memory_wdata']!=(row['write_data']^1):raise ValueError('Wrong native store counterexample')
            bad.append(dict(clock=now//10,pointer=row['write_pointer'],expected_data=row['write_data'],actual_data=row['memory_wdata'],address=row['memory_addr']))
    with Path(path).open() as stream:
        for line in stream:
            words=line.split()
            if not words:continue
            if words[0]=='$scope':scope.append(words[2])
            elif words[0]=='$upscope':scope.pop()
            elif words[0]=='$var' and scope==['i2c_first_ack'] and words[4] in FIELDS:names[words[4]]=words[3]
            elif line.startswith('#'):save();now=int(line[1:])
            elif line.startswith('b'):
                bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<=set('01') else None
    save()
    if set(names)!=FIELDS or not bad:raise ValueError('Missing actual wrong-store witness')
    return bad


def main(artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    report=json.loads((artifacts/'result.json').read_text());inputs=json.loads((artifacts/'inputs.json').read_text())
    if any(report[k]!=v for k,v in inputs.items()):raise ValueError('Generic write input/result mismatch')
    for name,digest in report['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed generic-write input: '+name)
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    context=context_inputs(parent)
    if report['source_context']!=context:raise ValueError('Different qualified native context')
    abc=report.get('engine')=='abc bmc3'
    if report.get('engine') not in [None,'abc bmc3']:raise ValueError('Unknown generic proof engine')
    wordlevel='transformation' in report and not abc
    expected=set(parent['source_sha256'])|set(context['bound_input_paths'])|{
        'scripts/formal_i2c_generic_write.py','scripts/formal_i2c_write_transaction.py',
        'scripts/formal_i2c_native_controller.py','scripts/formal_i2c_native_inputs.py',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_cold_interface.json','.github/workflows/i2c-generic-write.yaml'}
    if wordlevel:
        expected.discard('.github/workflows/i2c-generic-write.yaml')
        expected|={'scripts/formal_i2c_wordlevel.py','scripts/ci/formal_progress.py','.github/workflows/i2c-wordlevel.yaml'}
        if report['transformation']!='Only remove explicit techmap from original generic-write SMT preparation. Native/compiled source, inputs, schedule, assertions, assumptions, bound and solver unchanged.':
            raise ValueError('Unknown SMT transformation')
    if abc:
        expected.discard('.github/workflows/i2c-generic-write.yaml')
        expected|={'scripts/formal_i2c_generic_abc.py','scripts/ci/formal_progress.py','.github/workflows/i2c-generic-abc.yaml'}
        if report.get('transformation')!='Only replace proof engine smtbmc z3 with abc bmc3 in original bit-mapped generic-write configuration. All native/compiled sources, assertions, assumptions, schedule, depth650 and completion deadline640 unchanged.':
            raise ValueError('Unknown ABC transformation')
    if set(report['source_sha256'])!=expected:raise ValueError('Incomplete generic-write source inventory')
    task=report['task']
    if task not in ['bounded','wrong_store'] or report['bound_clocks']!=650:raise ValueError('Different bounded task')
    source=ROOT/'build/generic-write-independent-review'/('abc-'+task if abc else 'word-'+task if wordlevel else task)/'native';_,compiler=prepare(source)
    if abc:
        reference={p.name:p.read_bytes() for p in source.iterdir() if p.is_file()}
        from formal_i2c_generic_abc import prepare as abc_prepare
        abc_prepare(source)
        for name,content in reference.items():
            expected_content=content.replace(b'proof: smtbmc z3',b'proof: abc bmc3',1) if name=='proof.sby' else content
            if (source/name).read_bytes()!=expected_content:raise ValueError('Changed ABC obligation: '+name)
    if wordlevel:
        reference={p.name:p.read_bytes() for p in source.iterdir() if p.is_file()}
        from formal_i2c_wordlevel import prepare as word_prepare
        word_prepare(source)
        for name,content in reference.items():
            expected_content=content.replace(b'techmap\n',b'',1) if name=='proof.sby' else content
            if (source/name).read_bytes()!=expected_content:raise ValueError('Changed word-level obligation: '+name)
    if compiler!=report['compiler_report']:raise ValueError('Different compiler report')
    if task=='wrong_store':
        p=source/'trw_lane.v';p.write_text(replace_once(p.read_text(),'assign mem_wdata = acc_wd;',"assign mem_wdata = acc_wd ^ 16'd1;"))
    for p in source.iterdir():
        if p.is_file() and p.read_bytes()!=(artifacts/'native'/p.name).read_bytes():raise ValueError('Different generic native snapshot: '+p.name)
    expected='PASS' if task=='bounded' else 'FAIL'
    result=recover(dump_config('proof.sby',source,'safety'),source,artifacts/'safety',expected,'abc bmc3' if abc else 'smtbmc z3')
    for key in ['status','engine','log_sha256','task_config_sha256','status_sha256','generated_inputs_sha256','witnesses_sha256']:
        if result[key]!=report['result'][key]:raise ValueError('Generic solver record differs: '+key)
    decoded={name:bad_store(artifacts/'safety'/name) for name in result['witnesses_sha256']} if task=='wrong_store' else {}
    metrics=None
    if abc:
        metrics=aig_metrics(artifacts/'safety/model/design_aiger.aig')
        if task=='bounded' and not re.search(r'No output asserted in 650 frames\.',(artifacts/'safety.log').read_text()):
            raise ValueError('Missing complete650-frame ABC BMC')
    if wordlevel:
        smt=artifacts/'safety/model/design_smt2.smt2';text=smt.read_text()
        metrics=dict(smt_bytes=smt.stat().st_size,declared_functions=text.count('(declare-fun '),defined_functions=text.count('(define-fun '),assertions=text.count('; yosys-smt2-assert '),smt_sha256=sha(smt),accepted=False)
        if metrics!=json.loads((artifacts/'model-metrics.json').read_text()) or metrics['assertions']==0:raise ValueError('Missing or inconsistent SMT model metrics')
    output.write_text(json.dumps(dict(representation='ABC SAT bit-mapped' if abc else 'word-level' if wordlevel else 'bit-mapped',model_metrics=metrics,ci_run=report['ci_run'],source_revision=report['source_revision'],task=task,
        source_sha256=report['source_sha256'],result_sha256=sha(artifacts/'result.json'),inputs_sha256=sha(artifacts/'inputs.json'),
        proof=result,decoded_faults=decoded,accepted=True,phase4_gate_complete=False,reviewer_sha256=sha(Path(__file__)),
        scope='Actual650-clock generic cold-write BMC or named native wrong-store FAIL/VCD independently regenerated and recovered. Negative control acceptance does not imply positive theorem PASS; no unbounded/warm/complete L5b acceptance.'),indent=2)+'\n')
    print('Generic cold-write',task,expected,'independently recovered;',decoded if decoded else 'bounded completion theorem only')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.output)
