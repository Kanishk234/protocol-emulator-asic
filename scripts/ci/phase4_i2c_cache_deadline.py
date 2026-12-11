"""Independently time actual native cache returns in the deadline proof covers."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_read_followup import frames,validate as validate_followup
from phase4_i2c_read_byte_witness import verify_record


def validate(rows,bound=40):
    endpoint=validate_followup(rows)
    rows=[r for r in rows if r.get('active')]
    rows=rows[:next(i for i,r in enumerate(rows) if r.get('complete'))+1]
    requests=[i for i,r in enumerate(rows) if r.get('pending')==1 and r.get('memory_take')==1 and r.get('stage') in [1,2]]
    if len(requests)!=2:raise ValueError('Missing two actual native read requests')
    counts=[];count=0
    for r in rows:counts.append(count);count+=int(bool(r.get('memory_en')))
    delays=[]
    for number,start in enumerate(requests,1):
        ready=[i for i in range(start+1,len(rows))
            if counts[i]==7*number and rows[i].get('debug_regs')==0x000000ff00ff0000+number
            and rows[i].get('debug_state') in [0,7] and rows[i].get('debug_flags')==0
            and rows[i].get('debug_rpc')==304 and rows[i].get('debug_rir_valid')==0]
        if not ready:raise ValueError('Missing actual native routine return')
        delay=min(ready)-start
        if delay>bound:raise ValueError('Actual native return exceeds service budget')
        delays.append(delay)
    return dict(**endpoint,observed_return_latencies_clocks=delays,return_deadline_clocks=bound)


def main(folder):
    folder=Path(folder);output=folder/'review.json';output.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if type(proof.get('return_deadline_clocks')) is not int or proof['return_deadline_clocks']!=40:
        raise ValueError('Different native deadline obligation')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed cache deadline source: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='abc pdr':
        raise ValueError('No complete unbounded native deadline proof')
    if set(proof['mutation_controls'])!={'too_short','starved_grants'}:raise ValueError('Missing deadline fault controls')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete native deadline evidence')
            verify_record(folder/n,r)
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_cache_deadline.py',
        'scripts/ci/phase4_i2c_read_followup.py','scripts/ci/phase4_i2c_advance_read.py',
        'scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing native deadline covers')
    decoded={n:validate(frames(folder/'reachable'/n)) for n in covers}
    if {r['released'] for r in decoded.values()}!={False,True}:raise ValueError('Missing held/released endpoints')
    if sources!={n:sha(ROOT/n) for n in sources}:raise ValueError('Changed deadline decoder during review')
    output.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,return_deadline_clocks=40,
        native_l1_service_deadline_accepted=True,scope=proof['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Native deadline covers independently verify both actual routine returns within forty clocks')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_cache_deadline')
    main(parser.parse_args().folder)
