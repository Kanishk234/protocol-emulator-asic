"""Review the service cut on actual extended controller-wire witnesses."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_wire_memory_window import FIELDS as OLD_FIELDS,SLICES
from phase4_i2c_controller_response import frames as wire_frames,validate as wire_validate
from phase4_i2c_owner_witness import mux_frames,validate_mux
from phase4_i2c_read_byte_witness import verify_record


def selected_frames(path,fields,slices=None):
    slices=slices or {};scope=[];names={};values={};rows=[];now=None
    def save():
        if now is None or now%10:return
        row={}
        for n,c in names.items():
            value=values.get(c)
            if value is not None and n in slices:
                width,offset,size=slices[n];value=(value>>offset)&((1<<size)-1)
            row[n]=value
        rows.append(row)
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and scope==['i2c_first_ack'] and words[4] in fields:names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<={'0','1'} else None
    save()
    if set(names)!=fields:raise ValueError('Missing actual cut observations')
    return rows


def window_frames(path):
    # ctrl_seen is optimized out of these covers. Decode actual CTRL takes
    # instead of inventing the missing ghost value. All concrete inputs remain
    # required, and the unbounded proof checks the observer invariant.
    return selected_frames(path,OLD_FIELDS-{'ctrl_seen'},SLICES)


def extra_frames(path):return selected_frames(path,{'input_gap','available'})


def window_validate(rows):
    rows=[r for r in rows if r.get('active')]
    ends=[i for i,r in enumerate(rows) if r.get('done')==1]
    if not ends:raise ValueError('Missing first-byte endpoint')
    rows=rows[:ends[0]+1]
    takes=[(i,r.get('heads')) for i,r in enumerate(rows) if r.get('running') and r.get('memory_take')==1]
    if [v for i,v in takes]!=[0x13009,1]:raise ValueError('Wrong actual prefix input sequence')
    direction=takes[1][0];elapsed=len(rows)-1-direction
    if elapsed<48:raise ValueError('Short actual prefix service window')
    for i,r in enumerate(rows):
        if any(type(r.get(n)) is not int or r[n] not in [0,1] for n in ['running','done','memory_take','available','released','memory_seq','is_read']):raise ValueError('Unknown concrete cut control')
        if r['is_read']!=1:raise ValueError('Not a matching read')
        if i>direction:
            if r['running'] and r['available']!=0:raise ValueError('Intervening memory input')
            if r.get('direction_age')!=min(127,i-direction-1):raise ValueError('Wrong prefix age')
            if r['running'] and r['memory_seq']==rows[i-1]['memory_seq'] and rows[i-1]['released']==1 and r['released']!=1:raise ValueError('Nonmonotone release')
    end=rows[-1]
    if end.get('direction_seen')!=1 or end.get('delivered_inputs')!=2 or end.get('direction_age',-1)<48:raise ValueError('Wrong prefix endpoint')
    return dict(delivered_tokens=[v for i,v in takes],direction_to_done_clocks=elapsed,
        observer_age_at_done=end['direction_age'],no_later_input=True,monotone_release=True)


def validate_cut(window,wire,extra):
    if len(window)!=len(wire) or len(wire)!=len(extra):raise ValueError('Different cut observation clocks')
    prefix=window_validate(window);response=wire_validate(wire)
    rows=[(a,b,c) for a,b,c in zip(window,wire,extra) if a.get('active')]
    ends=[i for i,(a,b,c) in enumerate(rows) if b.get('controller_done')==1]
    if not ends:raise ValueError('Missing controller endpoint')
    rows=rows[:ends[0]+1]
    takes=[(i,a.get('heads')) for i,(a,b,c) in enumerate(rows) if a.get('running') and a.get('memory_take')]
    if [v for i,v in takes]!=[0x13009,1,response['controller_bit']]:raise ValueError('Wrong actual extended input sequence')
    direction=takes[1][0];endpoint=takes[2][0]
    if direction-takes[0][0]<2:raise ValueError('Short CTRL/direction spacing')
    for i,(a,b,c) in enumerate(rows):
        if type(c.get('available')) is not int or c['available']&4:raise ValueError('Unexpected native memory I0 input')
        if i>direction:
            if c.get('input_gap')!=3:raise ValueError('Missing retained input-gap history')
            if a.get('direction_age')!=min(127,i-direction-1):raise ValueError('Wrong extended service-age history')
    a,b,c=rows[endpoint]
    if a.get('direction_age',-1)<48 or a.get('released')!=1:raise ValueError('Native readiness cut lacks service time or release')
    return dict(prefix=prefix,controller=response,ctrl_direction_gap=direction-takes[0][0],
        direction_to_controller_take_clocks=endpoint-direction,observer_age_at_controller_take=a['direction_age'],
        release_at_controller_take=True,no_memory_i0=True)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed controller-window source: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='smtbmc z3':raise ValueError('Incomplete controller-window proof set')
    if 'successful proof by k-induction.' not in (folder/'safety.log').read_text():raise ValueError('Missing unbounded induction')
    if set(proof['mutation_controls'])!={'erase_direction_age'}:raise ValueError('Missing observer fault control')
    for group in ['proofs','mutation_controls']:
        for name,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete service-cut evidence')
            verify_record(folder/name,r)
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing controller ACK/NACK alternatives')
    decoded={}
    for name in covers:
        path=folder/'reachable'/name
        decoded[name]=dict(cut=validate_cut(window_frames(path),wire_frames(path),extra_frames(path)),
            mux=validate_mux(mux_frames(path)))
    if {r['cut']['controller']['controller_bit'] for r in decoded.values()}!={0,1}:raise ValueError('Missing both controller choices')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_controller_window.py',
        'scripts/ci/phase4_i2c_wire_memory_window.py','scripts/ci/phase4_i2c_controller_response.py',
        'scripts/ci/phase4_i2c_owner_witness.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(ci_run=proof['ci_run'],source_revision=proof['source_revision'],
        source_sha256=proof['source_sha256'],decoder_source_sha256=sources,proof_receipt_sha256=sha(p),
        covers=decoded,controller_service_cut_accepted=True,whole_i2c_accepted=False,
        phase4_gate_complete=False,scope=proof['scope']),indent=2)+'\n')
    print('Extended controller wire/service-window cut independently accepted; native composition still requires mapping')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,required=True)
    main(p.parse_args().folder)
