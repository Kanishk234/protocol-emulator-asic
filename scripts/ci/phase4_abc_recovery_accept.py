"""Independently accept a preserved ABC witness's native SMT fault replay."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_abc_witness_recovery import verify_original,legacy_map
from phase4_generic_write_accept import bad_store


def phase(record,text,name,expected_rc):
    command=record['command']
    if (command[:5]!=['yosys-smtbmc','-s','z3','--noprogress','--aig']
            or command[6]!='--aig-noheader' or record['returncode']!=expected_rc
            or not command[5].endswith('/legacy.aim:engine_0/trace.aiw')
            or record['seconds']<=0):raise ValueError('Wrong native witness phase command/status')
    if name=='force_failure':
        if (command[7:]!=['--check-witness','model/design_smt2.smt2'] or 'Checking witness constraints...' not in text
                or 'BMC failed!' not in text or not text.rstrip().endswith('Status: PASSED')):
            raise ValueError('Missing actual witness sufficiency check')
    else:
        if (len(command)!=12 or command[7]!='--dump-vcd' or Path(command[8]).name!='trace.vcd'
                or command[9]!='--dump-yw' or Path(command[10]).name!='trace.yw'
                or command[11]!='model/design_smt2.smt2' or 'BMC failed!' not in text
                or 'Assert failed in i2c_first_ack:' not in text or not text.rstrip().endswith('Status: FAILED')):
            raise ValueError('Missing actual native fault replay')
    if 'Traceback' in text or 'Keyboard interrupt' in text:raise ValueError('Incomplete native witness phase')


def check_recovery_run(actual,expected):
    actual,expected=str(actual),str(expected)
    if not actual.isdecimal() or not expected.isdecimal() or actual!=expected:
        raise ValueError('Unexpected recovery workflow run ID')


def main(artifacts,output,expected_recovery_run='49074081458'):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    original=artifacts/'abc-witness-inputs';recovery=artifacts/'abc-witness-recovery'
    report=json.loads((recovery/'result.json').read_text());inputs=json.loads((recovery/'inputs.json').read_text())
    check_recovery_run(report['ci_run'],expected_recovery_run)
    if (report['original_status']!='ERROR' or any(report.get(k)!=v for k,v in inputs.items())):
        raise ValueError('Different source-bound recovery result/inputs')
    expected={'scripts/ci/phase4_abc_witness_recovery.py','scripts/ci/phase4_generic_write_accept.py',
        'scripts/ci/phase4_pin_remaining_campaign.py','.github/workflows/abc-witness-recovery.yaml'}
    sources=report['recovery_source_sha256']
    if set(sources)!=expected or any(sha(ROOT/n)!=h for n,h in sources.items()):raise ValueError('Changed recovery source inventory')
    scratch=ROOT/'build/abc-recovery-independent-review';scratch.mkdir(parents=True,exist_ok=True)
    raw,evidence=verify_original(original,scratch)
    if raw!=report['original_inputs'] or evidence!=report['original_evidence']:raise ValueError('Original ERROR evidence does not reproduce')
    adapted=scratch/'legacy.aim';adapter=legacy_map(original/'safety/model/design_aiger.aim',adapted)
    if adapter!=report['map_adapter'] or adapted.read_bytes()!=(recovery/'legacy.aim').read_bytes():raise ValueError('Different semantic AIG map adaptation')
    for name,key,rc in [('force_failure','witness_sufficiency',0),('native_trace','native_replay',1)]:
        log=recovery/(name+'.log');record=report[key]
        if sha(log)!=record['log_sha256']:raise ValueError('Changed native phase log: '+name)
        phase(record,log.read_text(),name,rc)
    trace=recovery/'trace.vcd'
    if sha(trace)!=report['trace_sha256']:raise ValueError('Changed native fault VCD')
    decoded=bad_store(trace)
    if decoded!=report['decoded_faults']:raise ValueError('Different actual corrupt native store')
    positive=ROOT/'docs/reports/phase4_generic_abc_bounded_acceptance_49071933979.json'
    bound=json.loads(positive.read_text())
    if (not bound['accepted'] or bound['task']!='bounded'
            or bound['source_sha256']!=raw['source_sha256'] or bound['source_revision']!=raw['source_revision']):
        raise ValueError('Native fault is not bound to same positive obligation inputs')
    output.write_text(json.dumps(dict(ci_run=report['ci_run'],source_revision=report['source_revision'],
        original_ci_run=raw['ci_run'],original_status='ERROR',accepted=True,accepted_control=True,phase4_gate_complete=False,
        original_evidence=evidence,recovery_source_sha256=sources,map_adapter=adapter,
        witness_sufficiency=report['witness_sufficiency'],native_replay=report['native_replay'],decoded_faults=decoded,
        trace_sha256=sha(trace),result_sha256=sha(recovery/'result.json'),inputs_sha256=sha(recovery/'inputs.json'),
        positive_acceptance_sha256=sha(positive),reviewer_sha256=sha(Path(__file__)),
        scope='Separately accepted native SMT fault witness: preserved ABC inputs independently force failure, actual unmodified original SMT model replay emits FAIL/VCD and decoded XOR1 store. Only format metadata removed, all semantic mappings preserved. Bound to same native/source/compiled obligation as accepted650-frame positive. Original SBY ERROR remains ERROR; no new positive, unbounded/warm/timing/L5b acceptance.'),indent=2)+'\n')
    print('Preserved ABC control independently accepted as native SMT FAIL/VCD:',decoded)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--expected-recovery-run',default='49074081458')
    a=p.parse_args();main(a.artifacts,a.output,a.expected_recovery_run)
