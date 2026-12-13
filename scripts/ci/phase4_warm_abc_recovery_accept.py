"""Independently accept a recovered warm ABC witness replay."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_abc_witness_recovery import legacy_map
from phase4_warm_abc_recovery import verify_original
from phase4_warm_readback_accept import bad_readback


def check_phase(record,text,name,expected_rc):
    command=record['command']
    if (command[:5]!=['yosys-smtbmc','-s','z3','--noprogress','--aig']
            or command[6]!='--aig-noheader' or record['returncode']!=expected_rc
            or record.get('timeout_seconds')!=9000 or record['seconds']<=0
            or not command[5].endswith('/legacy.aim:engine_0/trace.aiw')):
        raise ValueError('Wrong warm recovery command/status')
    if name=='force_failure':
        if (command[7:]!=['--check-witness','model/design_smt2.smt2']
                or 'Checking witness constraints...' not in text or 'BMC failed!' not in text
                or not text.rstrip().endswith('Status: PASSED')):
            raise ValueError('Missing warm witness sufficiency result')
    elif (len(command)!=12 or command[7]!='--dump-vcd' or Path(command[8]).name!='trace.vcd'
            or command[9]!='--dump-yw' or Path(command[10]).name!='trace.yw'
            or command[11]!='model/design_smt2.smt2' or 'BMC failed!' not in text
            or 'Assert failed' not in text or not text.rstrip().endswith('Status: FAILED')):
        raise ValueError('Missing actual warm native fault replay')
    if 'Traceback' in text or 'Keyboard interrupt' in text:
        raise ValueError('Incomplete warm recovery phase')


def main(artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    original=artifacts/'warm-abc-inputs';recovery=artifacts/'warm-abc-witness-recovery'
    report=json.loads((recovery/'result.json').read_text());inputs=json.loads((recovery/'inputs.json').read_text())
    if (report['original_status']!='ERROR' or report.get('accepted') is not False
            or inputs.get('timeout_seconds')!=9000 or report.get('timeout_seconds')!=9000
            or report.get('budget_rationale')!=inputs.get('budget_rationale')
            or any(report.get(k)!=v for k,v in inputs.items())):
        raise ValueError('Different original warm recovery inputs/status')
    sources=report['recovery_source_sha256']
    expected={'scripts/ci/phase4_warm_abc_recovery.py','scripts/ci/phase4_abc_witness_recovery.py',
        'scripts/ci/phase4_warm_readback_accept.py','scripts/ci/phase4_pin_remaining_campaign.py',
        '.github/workflows/warm-abc-witness-recovery.yaml'}
    if set(sources)!=expected or any(sha(ROOT/n)!=h for n,h in sources.items()):
        raise ValueError('Changed warm recovery source inventory')
    scratch=ROOT/'build/warm-abc-recovery-independent-review';scratch.mkdir(parents=True,exist_ok=True)
    raw,evidence=verify_original(original,scratch)
    if raw!=report['original_inputs'] or evidence!=report['original_evidence']:
        raise ValueError('Warm original ERROR evidence does not reproduce')
    adapted=scratch/'legacy.aim';adapter=legacy_map(original/'safety/model/design_aiger.aim',adapted)
    if adapter!=report['map_adapter'] or adapted.read_bytes()!=(recovery/'legacy.aim').read_bytes():
        raise ValueError('Warm semantic mapping adapter differs')
    for name,key,rc in [('force_failure','witness_sufficiency',0),('native_trace','native_replay',1)]:
        log=recovery/(name+'.log');record=report[key]
        if sha(log)!=record['log_sha256']:raise ValueError('Changed warm replay log: '+name)
        check_phase(record,log.read_text(),name,rc)
    trace=recovery/'trace.vcd'
    if sha(trace)!=report['trace_sha256']:raise ValueError('Changed warm replay VCD')
    decoded=bad_readback(trace)
    if decoded!=report['decoded_faults']:raise ValueError('Warm readback fault decode differs')
    timeout=ROOT/'docs/reports/phase4_warm_abc_failure_49074081502.json'
    if json.loads(timeout.read_text())['control']['evidence']!=evidence:
        raise ValueError('Recovered control is not bound to the reviewed warm ERROR')
    output.write_text(json.dumps(dict(ci_run=report['ci_run'],source_revision=report['source_revision'],
        original_ci_run=49074081502,original_status='ERROR',accepted=True,accepted_control=True,
        phase4_gate_complete=False,original_evidence=evidence,recovery_source_sha256=sources,
        map_adapter=adapter,witness_sufficiency=report['witness_sufficiency'],native_replay=report['native_replay'],
        decoded_faults=decoded,trace_sha256=sha(trace),result_sha256=sha(recovery/'result.json'),
        inputs_sha256=sha(recovery/'inputs.json'),reviewer_sha256=sha(Path(__file__)),
        scope='Separate warm native SMT witness sufficiency and actual corrupted-SRAM-return FAIL/VCD replay. Original ABC converter ERROR remains ERROR; the all-byte positive remains TIMEOUT. No warm positive BMC, unbounded, arbitrary transaction, full timing or L5b acceptance.'),indent=2)+'\n')
    print('Warm wrong-readback witness independently accepted as native FAIL/VCD:',decoded)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args();main(a.artifacts,a.output)
