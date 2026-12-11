"""Independently check actual cold wire/fabric delivery and elapsed service time."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import verify_record,decode,snapshots
from phase4_i2c_owner_witness import validate_mux,mux_frames

FIELDS={'active','running','done','memory_take','heads','available','released',
    'memory_seq','direction_age','ctrl_seen','direction_seen','delivered_inputs','is_read'}
SLICES={'memory_take':(2,1,1),'heads':(162,54,18),'available':(9,3,1),
    'released':(9,6,1),'memory_seq':(2,0,1)}


def frames(path):
    scope=[];names={};values={};rows=[];now=None
    def save():
        if now is None or now%10:return
        row={}
        for name,code in names.items():
            bits=values.get(code,'x')
            if name in SLICES:
                width,offset,size=SLICES[name]
                bits=bits.rjust(width,bits[0] if bits[0] in 'xz' else '0')
                bits=bits[width-offset-size:width-offset]
            row[name]=int(bits,2) if bits and set(bits)<={'0','1'} else None
        rows.append(row)
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and scope==['i2c_first_ack'] and words[4] in FIELDS:names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=bits
    save()
    if set(names)!=FIELDS:raise ValueError('Missing actual wire-window observations')
    return rows


def validate(rows):
    rows=[r for r in rows if r.get('active')]
    ends=[i for i,r in enumerate(rows) if r.get('done')==1]
    if not ends:raise ValueError('Missing first-read endpoint')
    rows=rows[:ends[0]+1]
    for r in rows:
        if any(type(r.get(n)) is not int or r[n] not in [0,1] for n in
            ['running','done','memory_take','available','released','memory_seq','is_read']):
            raise ValueError('Unknown native window control')
    takes=[(i,r.get('heads')) for i,r in enumerate(rows) if r.get('running') and r.get('memory_take')==1]
    if [v for i,v in takes]!=[0x13009,1]:raise ValueError('Wrong actual CTRL/read delivery')
    direction=takes[1][0];elapsed=len(rows)-1-direction
    if elapsed<48:raise ValueError('Short actual observer service window')
    for i,r in enumerate(rows):
        if r.get('is_read')!=1:raise ValueError('Not a matching cold read')
        if i>direction:
            if r.get('running') and r.get('available')!=0:raise ValueError('Extra post-direction input')
            if r.get('direction_age')!=min(127,i-direction-1):raise ValueError('Inconsistent elapsed observer')
            if r.get('running') and r.get('memory_seq')==rows[i-1].get('memory_seq'):
                if rows[i-1].get('released')==1 and r.get('released')!=1:raise ValueError('Nonmonotone native release')
    end=rows[-1]
    if any(end.get(n)!=v for n,v in dict(ctrl_seen=1,direction_seen=1,delivered_inputs=2).items()):raise ValueError('Wrong delivery endpoint')
    if end.get('direction_age',-1)<48:raise ValueError('Missing asserted window endpoint')
    return dict(delivered_tokens=[v for i,v in takes],direction_to_done_clocks=elapsed,
        observer_age_at_done=end['direction_age'],no_later_input=True,monotone_release=True)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if proof.get('minimum_observer_service_window_clocks')!=48:raise ValueError('Different service-window obligation')
    if not proof.get('source_sha256'):raise ValueError('Missing source binding')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed wire-window source: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='smtbmc z3':raise ValueError('Missing window safety/covers')
    if 'successful proof by k-induction.' not in (folder/'safety.log').read_text():raise ValueError('No unbounded induction success')
    if 'mode prove' not in (folder/'safety/config.sby').read_text():raise ValueError('Not an unbounded safety task')
    if set(proof['mutation_controls'])!={'erase_window','publish_own_read'}:raise ValueError('Missing window controls')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete window evidence')
            verify_record(folder/n,r)
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=1:raise ValueError('Missing completed native read cover')
    decoded={}
    for n,h in covers.items():
        vcd=folder/'reachable'/n;wire=decode(snapshots(vcd))
        if wire['kind']!='cold_first_read':raise ValueError('Wrong wire endpoint')
        decoded[n]=dict(window=validate(frames(vcd)),wire=wire,mux=validate_mux(mux_frames(vcd)))
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_wire_memory_window.py',
        'scripts/ci/phase4_i2c_owner_witness.py','scripts/ci/phase4_i2c_read_byte_witness.py',
        'scripts/ci/phase4_i2c_ack_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,wire_memory_service_window_accepted=True,
        scope=proof['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Actual CTRL/read delivery, native release, wire byte/owners and observer window independently verified')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_wire_memory_window')
    main(p.parse_args().folder)
