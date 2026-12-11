"""Independently decode native write address/data, page wrap and SRAM returns."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import verify_record

FIELDS={'active','complete','pointer','write_byte','pending','memory_take','stage',
    'rotation','memory_en','memory_we','memory_addr','memory_wdata','memory_data',
    'debug_regs','debug_state','debug_flags','debug_rpc','debug_rir_valid',
    'written','stored','queued_write'}


def frames(path):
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
        elif words[0]=='$var' and scope==['native_write_byte'] and words[4] in FIELDS:names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=bits
    save()
    if set(names)!=FIELDS:raise ValueError('Missing native write observations: '+str(sorted(FIELDS-set(names))))
    return rows


def validate(rows):
    rows=[r for r in rows if r.get('active')]
    ends=[i for i,r in enumerate(rows) if r.get('complete')==1]
    if not ends:raise ValueError('Missing native write completion')
    rows=rows[:ends[0]+1];first=rows[0];pointer=first.get('pointer');byte=first.get('write_byte')
    if type(pointer) is not int or not 0<=pointer<=255 or type(byte) is not int or not 0<=byte<=255:
        raise ValueError('Unknown pointer/payload')
    next_pointer=(pointer&248)|((pointer+1)%8)
    expected=[(0,288),(288,0xc420),(32+pointer,255),(289,0xf100),
        (1,290),(290,0xdc20),(32+pointer,byte),(291,0x1c47),
        (292,0x0d41),(293,0x1d47),(294,0x8cf8),(295,0x1803),
        (296,0x2002),(297,0xc420),(32+next_pointer,255),(298,0xf100)]
    actual=[];taken=[];queued=False
    for i,r in enumerate(rows):
        if r.get('pointer')!=pointer or r.get('write_byte')!=byte:raise ValueError('Changing supplied constant')
        if i:
            prev=rows[i-1]
            if r.get('rotation')!=(prev['rotation']+1)%4:raise ValueError('Wrong grant cadence')
            if r.get('stage')!=prev['stage'] and not (
                prev.get('pending')==1 and prev.get('memory_take')==1 and r['stage']==prev['stage']+1):
                raise ValueError('Input advanced without native consumption')
        if r.get('pending')==1 and r.get('memory_take')==1:taken.append(r.get('stage'))
        if r.get('pending')==1 and r.get('stage')==3 and r.get('memory_take')==0 and r.get('debug_flags',0)&8:queued=True
        if r.get('memory_en'):
            if r.get('rotation')!=1 or i+1>=len(rows):raise ValueError('Missing granted memory completion')
            write=len(actual)==6
            if r.get('memory_we')!=int(write):raise ValueError('Wrong write count/order')
            value=r.get('memory_wdata') if write else rows[i+1].get('memory_data')
            actual.append((r.get('memory_addr'),value))
    if taken!=[0,1,2,3]:raise ValueError('Missing four actual supplied-token takes')
    if actual!=expected:raise ValueError('Wrong native SRAM address/data history')
    end=rows[-1];registers=(248<<48)|((next_pointer%8)<<32)|(255<<16)|next_pointer
    wanted=dict(stage=4,debug_regs=registers,debug_state=4,debug_flags=0,debug_rpc=299,
        debug_rir_valid=0,written=1,stored=byte,queued_write=1)
    if any(end.get(n)!=v for n,v in wanted.items()):raise ValueError('Wrong native write/cache/page endpoint')
    if not queued:raise ValueError('No actual busy-time queued write')
    return dict(pointer=pointer,write_byte=byte,next_pointer=next_pointer,cache=255,
        accesses=actual,writes=1,queued_while_busy=True,routine_returned=True)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if not proof.get('source_sha256'):raise ValueError('Empty proof source binding')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed native write proof source: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='abc pdr':raise ValueError('Missing unbounded write safety')
    if set(proof['mutation_controls'])!={'bad_store_offset','bad_page_mask'}:raise ValueError('Missing write fault controls')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete native write evidence')
            verify_record(folder/n,r)
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing both write completion covers')
    decoded={n:validate(frames(folder/'reachable'/n)) for n in covers}
    if {(r['pointer'],r['write_byte']) for r in decoded.values()}!={(7,165),(6,90)}:raise ValueError('Missing wrap/nonwrap witnesses')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_write_byte.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,native_l1_write_byte_accepted=True,
        scope=proof['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Native write covers independently verify actual SRAM write and page wrap')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_write_byte')
    main(p.parse_args().folder)
