"""Review native endpoint witnesses supplementing the unbounded interface miter."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_advance_read import frames as native_frames,validate as native_validate
from phase4_i2c_read_byte_witness import verify_record

FIELDS={'active','complete','stage','pending','memory_take','memory_valid','memory_seq','bridge_returned'}


def interface_frames(path):
    scope=[];names={};values={};rows=[];now=None
    def save():
        if now is None or now%10:return
        row={}
        for name,code in names.items():
            bits=values.get(code,'x')
            if name=='memory_take':bits=bits.rjust(2,bits[0] if bits[0] in 'xz' else '0')[-2:-1]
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
    if set(names)!=FIELDS:raise ValueError('Missing native refinement observations')
    return rows


def validate(native,interface):
    if len(native)!=len(interface):raise ValueError('Mismatching witness clocks')
    endpoint=native_validate(native)
    ends=[i for i,r in enumerate(interface) if r.get('active') and r.get('complete')==1 and r.get('bridge_returned')==1]
    if not ends:raise ValueError('Missing completed refinement cover')
    end=min(ends);taken=[]
    for i,r in enumerate(interface[:end+1]):
        if not r.get('active'):continue
        if i and interface[i-1].get('active') and r.get('stage')!=interface[i-1].get('stage'):
            prev=interface[i-1]
            if not (prev.get('pending')==1 and prev.get('memory_take')==1 and r['stage']==prev['stage']+1):
                raise ValueError('Input advanced without native take')
        if r.get('pending')==1 and r.get('memory_take')==1:taken.append((i,r.get('stage')))
    if [stage for i,stage in taken]!=[0,1]:raise ValueError('Missing two native input takes')
    direction=taken[1][0]
    returns=[i for i,r in enumerate(native[:end+1]) if i>direction and r.get('complete')==1]
    if not returns or min(returns)-direction>40:raise ValueError('No native return within40 clocks')
    for i,r in enumerate(interface[:end+1]):
        if not r.get('active'):continue
        expected=int(i>=direction+2)
        if r.get('memory_valid')!=expected or r.get('memory_seq')!=expected:
            raise ValueError('Wrong actual first response timing/sequence')
    r=native[end]
    if r.get('debug_regs')!=0x000000ff00ff0001 or r.get('debug_state')!=7 or r.get('debug_rpc')!=304:
        raise ValueError('Wrong native cover cache/return endpoint')
    if type(r.get('release_mask')) is not int or not 0<=r['release_mask']<=3:raise ValueError('Unknown cover release')
    return dict(**endpoint,released_at_cover=bool(r['release_mask']&1),
        native_return_clocks=min(returns)-direction,first_response_latency_clocks=2)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if not proof.get('source_sha256'):raise ValueError('Missing refinement source binding')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed refinement source: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='abc pdr':raise ValueError('No unbounded refinement proof')
    if 'Property proved.' not in (folder/'safety.log').read_text():raise ValueError('No PDR success')
    if set(proof['mutation_controls'])!={'wrong_boundary_word','blocked_boundary_take'}:raise ValueError('Missing refinement controls')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete refinement evidence')
            verify_record(folder/n,r)
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing refinement covers')
    decoded={n:validate(native_frames(folder/'reachable'/n),interface_frames(folder/'reachable'/n)) for n in covers}
    if {r['released_at_cover'] for r in decoded.values()}!={False,True}:raise ValueError('Missing held/released alternatives')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_memory_refinement.py',
        'scripts/ci/phase4_i2c_advance_read.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,native_l1_cold_interface_refinement_accepted=True,
        scope=proof['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Native cold refinement proof/controls and actual takes/reply timing/SRAM/return covers verified')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_memory_refinement')
    main(p.parse_args().folder)
