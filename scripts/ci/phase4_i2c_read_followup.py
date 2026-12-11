"""Independently decode native queued ACK/read/NACK component covers."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_advance_read import READS as FIRST_READS
from phase4_i2c_read_byte_witness import verify_record

READS=FIRST_READS+[(34 if a==33 else a,v) for a,v in FIRST_READS]
FIELDS={'active','complete','memory_en','memory_we','memory_addr','memory_data',
    'debug_regs','debug_state','debug_flags','debug_rpc','debug_rir_valid','rotation',
    'release_mask','queued_ack','expected_replies','memory_valid','memory_seq',
    'memory_token','pending','memory_take','stage'}


def frames(path):
    scope=[];names={};values={};rows=[];now=None
    def save():
        if now is None or now%10:return
        row={}
        for name,code in names.items():
            bits=values.get(code,'x')
            if name=='memory_token':bits=bits[-18:]  # Only native O0 is used.
            if name=='memory_take':
                bits=bits.rjust(2,bits[0] if bits[0] in 'xz' else '0')[-2:-1]
                # Supplied tokens enter I1; unused I0 is not part of the oracle.
            row[name]=int(bits,2) if bits and set(bits)<={'0','1'} else None
        rows.append(row)
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and scope==['first_cached_reply'] and words[4] in FIELDS:names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=bits
    save()
    if set(names)!=FIELDS:raise ValueError('Missing followup observations: '+str(sorted(FIELDS-set(names))))
    return rows


def validate(rows):
    rows=[r for r in rows if r.get('active')]
    ends=[i for i,r in enumerate(rows) if r.get('complete')==1]
    if not ends:raise ValueError('Missing NACK return endpoint')
    rows=rows[:ends[0]+1];reads=[];replies=[];previous_seq=0;queued=False
    for i,r in enumerate(rows):
        if r.get('memory_we')!=0:raise ValueError('Unexpected SRAM write')
        if i:
            prev=rows[i-1]
            if r.get('rotation')!=(prev['rotation']+1)%4:raise ValueError('Wrong grant cadence')
            if r.get('stage')!=prev['stage'] and not (
                    prev.get('pending')==1 and prev.get('memory_take')==1 and r['stage']==prev['stage']+1):
                raise ValueError('Input advanced without native consumption')
        if r.get('pending')==1 and r.get('stage')==2 and r.get('memory_take')==0 and r.get('debug_flags',0)&8:
            queued=True
        if r.get('memory_en'):
            if r.get('rotation')!=1 or i+1>=len(rows):raise ValueError('Missing granted read/return')
            reads.append((r['memory_addr'],rows[i+1]['memory_data']))
        if r.get('memory_valid') not in [0,1] or r.get('memory_seq') not in [0,1]:
            raise ValueError('Unknown/active second output')
        if r['memory_valid']:
            if r.get('memory_token')!=255:raise ValueError('Wrong native response token')
            if r['memory_seq']!=previous_seq:replies.append(r['memory_token'])
        previous_seq=r['memory_seq']
    if reads!=READS:raise ValueError('Wrong two-advance SRAM history')
    if replies!=[255,255]:raise ValueError('Missing or extra native replies')
    end=rows[-1]
    wanted=dict(debug_regs=0x000000ff00ff0002,debug_state=0,debug_flags=0,
        debug_rpc=304,debug_rir_valid=0,expected_replies=2,stage=4,memory_valid=1,memory_seq=0,queued_ack=1)
    if any(end.get(n)!=v for n,v in wanted.items()):raise ValueError('Wrong native NACK/pointer/cache endpoint')
    if not queued:raise ValueError('No actual busy-time queued ACK')
    if type(end.get('release_mask')) is not int or not 0<=end['release_mask']<=3:raise ValueError('Missing release observation')
    return dict(reads=reads,replies=replies,pointer=2,cache=255,state='M_IDLE',
        routine_returned=True,queued_while_busy=True,released=bool(end['release_mask']&1))


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    names=['scripts/ci/phase4_i2c_read_followup.py','scripts/ci/phase4_i2c_advance_read.py',
           'scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']
    decoder_sources={n:sha(ROOT/n) for n in names}
    p=folder/'result.json';d=json.loads(p.read_text())
    if not d['source_sha256']:raise ValueError('Empty proof source binding')
    for n,h in d['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native followup source: '+n)
    if set(d['proofs'])!={'safety','reachable'} or d['proofs']['safety']['engine']!='abc pdr':raise ValueError('No complete unbounded proof')
    if set(d['mutation_controls'])!={'bad_return','bad_increment'}:raise ValueError('Incomplete fault controls')
    for group in ['proofs','mutation_controls']:
        for n,r in d[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete proof/control')
            verify_record(folder/n,r)
    covers=d['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing held/released covers')
    decoded={n:validate(frames(folder/'reachable'/n)) for n in covers}
    if {r['released'] for r in decoded.values()}!={False,True}:raise ValueError('Missing output-release alternatives')
    if decoder_sources!={n:sha(ROOT/n) for n in names}:raise ValueError('Changed decoder during review')
    out.write_text(json.dumps(dict(source_sha256=d['source_sha256'],reviewer_sha256=sha(__file__),
        decoder_source_sha256=decoder_sources,proof_receipt_sha256=sha(p),covers=decoded,
        scope=d['scope'],native_l1_read_followup_accepted=True,phase4_gate_complete=False),indent=2)+'\n')
    print('Native followup covers independently decode queued busy-time ACK, two replies, fourteen SRAM returns and NACK return')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_read_followup')
    main(parser.parse_args().folder)
