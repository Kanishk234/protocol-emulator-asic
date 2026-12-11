"""Independently review native L1 advance-read covers and source-bound proof."""
import json
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import verify_record

FIELDS={'active','complete','memory_en','memory_we','memory_addr','memory_data',
        'debug_regs','debug_state','debug_flags','debug_rpc','debug_rir_valid','rotation','release_mask'}
READS=[(2,299),(299,0x0841),(300,0x88ff),(301,0x1802),
       (302,0xc420),(33,255),(303,0xf100)]


def frames(path):
    scope=[];names={};values={};rows=[];now=None
    def save():
        if now is not None and now%10==0:
            rows.append({name:values.get(code) for name,code in names.items()})
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and scope==['first_cached_reply'] and words[4] in FIELDS:
            names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split()
            values[code]=int(bits,2) if set(bits)<={'0','1'} else None
    save()
    if set(names)!=FIELDS:raise ValueError('Missing native advance-read observations')
    return rows


def validate(rows):
    rows=[row for row in rows if row.get('active')]
    endpoints=[i for i,row in enumerate(rows) if row.get('complete')==1]
    if not endpoints:raise ValueError('Missing native return endpoint')
    rows=rows[:endpoints[0]+1];reads=[]
    for i,row in enumerate(rows):
        if row.get('memory_we')!=0:raise ValueError('Unexpected SRAM write')
        if i and row.get('rotation')!=(rows[i-1]['rotation']+1)%4:
            raise ValueError('Wrong native rotation cadence')
        if row.get('memory_en'):
            if row.get('rotation')!=1 or i+1>=len(rows):raise ValueError('Missing granted read/return')
            reads.append((row['memory_addr'],rows[i+1]['memory_data']))
    if reads!=READS:raise ValueError('Wrong ordered native SRAM reads or returns')
    end=rows[-1]
    expected=dict(debug_regs=0x000000ff00ff0001,debug_state=7,debug_flags=0,
                  debug_rpc=304,debug_rir_valid=0)
    if any(end.get(n)!=v for n,v in expected.items()):raise ValueError('Wrong pointer/cache/return endpoint')
    if type(end.get('release_mask')) is not int or not 0<=end['release_mask']<=3:
        raise ValueError('Missing output release observation')
    return dict(reads=reads,pointer=1,cache=255,state='M_WAIT',routine_returned=True,
                one_clock_returns=True,grant_spacing=4,released=bool(end['release_mask']&1))


def main():
    folder=ROOT/'build/formal_i2c_advance_read';p=folder/'result.json'
    out=folder/'review.json';out.unlink(missing_ok=True);d=json.loads(p.read_text())
    if not d['source_sha256']:raise ValueError('Empty native proof binding')
    if set(d['proofs'])!={'safety','reachable'} or set(d['mutation_controls'])!={'bad_return','bad_increment'}:
        raise ValueError('Incomplete native proof/control inventory')
    for n,h in d['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed advance-read proof input: '+n)
    if d['proofs']['safety']['engine']!='abc pdr':raise ValueError('No unbounded PDR safety')
    for name,record in d['proofs'].items():
        if record['status']!='PASS':raise ValueError('Incomplete native proof')
        verify_record(folder/name,record)
    for name,record in d['mutation_controls'].items():
        if record['status']!='FAIL' or not record['witnesses_sha256']:raise ValueError('No actual fault witness')
        verify_record(folder/name,record)
    covers=d['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing release/stall covers')
    decoded={n:validate(frames(folder/'reachable'/n)) for n in covers}
    if {r['released'] for r in decoded.values()}!={False,True}:
        raise ValueError('Missing held/released native output covers')
    out.write_text(json.dumps(dict(source_sha256=d['source_sha256'],
        reviewer_sha256=sha(__file__),proof_receipt_sha256=sha(p),covers=decoded,
        scope=d['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Native L1: both covers independently decode seven one-clock SRAM returns and pointer/cache/return endpoint')


if __name__=='__main__':main()
