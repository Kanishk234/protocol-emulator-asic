"""Review finite actual-L1/controller-wire covers without claiming induction."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from phase4_coverage import ROOT,sha
from phase4_i2c_controller_response import frames,validate
from phase4_i2c_owner_witness import mux_frames,validate_mux
from phase4_i2c_advance_read import READS
from phase4_i2c_read_byte_witness import verify_record

FIELDS={'done','controller_done','memory_en','memory_we','memory_addr','memory_data',
    'memory_debug_regs','memory_debug_state','memory_debug_flags','memory_debug_pending',
    'memory_debug_rpc','memory_debug_rir_valid','tnow'}


def native_frames(path):
    scope=[];names={};values={};rows=[];now=None
    def save():
        if now is not None and now%10==0:rows.append({n:values.get(c) for n,c in names.items()})
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and scope==['i2c_first_ack'] and words[4] in FIELDS:names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<={'0','1'} else None
    save()
    if set(names)!=FIELDS:raise ValueError('Missing actual native L1 observations')
    return rows


def validate_native(wire,native):
    if len(wire)!=len(native):raise ValueError('Different native/wire observation clocks')
    rows=[dict(w,**n) for w,n in zip(wire,native) if w.get('active')]
    ends=[i for i,r in enumerate(rows) if r.get('controller_done')==1]
    if not ends:raise ValueError('Missing actual native controller endpoint')
    rows=rows[:ends[0]+1];history=[]
    for i,r in enumerate(rows):
        if r.get('memory_we')!=0:raise ValueError('Unexpected native SRAM write')
        if r.get('memory_en'):
            if type(r.get('tnow')) is not int or r['tnow']%4!=1 or i+1>=len(rows):
                raise ValueError('Missing native granted SRAM return')
            history.append((r.get('memory_addr'),rows[i+1].get('memory_data')))
        if r.get('done')==1 and not r.get('controller_done'):
            expected=dict(memory_debug_state=7,memory_debug_flags=0,memory_debug_regs=0x000000ff00ff0001,
                memory_debug_rpc=304,memory_debug_rir_valid=0,memory_en=0)
            if any(r.get(n)!=v for n,v in expected.items()):raise ValueError('Native L1 not returned before controller take')
    if history!=READS:raise ValueError('Wrong actual native SRAM access/return history')
    end=rows[-1];bit=end.get('controller_bit')
    if type(bit) is not int or bit not in [0,1]:raise ValueError('Unknown controller choice')
    expected=dict(memory_debug_regs=0x000000ff00ff0001,memory_debug_state=0 if bit else 6,
        memory_debug_flags=0,memory_debug_pending=0,memory_debug_rpc=304,memory_debug_rir_valid=0,memory_en=0)
    if any(end.get(n)!=v for n,v in expected.items()):raise ValueError('Wrong actual native NACK/ACK endpoint')
    return dict(reads=history,pointer=1,cache=255,routine_returned_before_controller=True,
        controller_bit=bit,state='M_IDLE' if bit else 'M_ADVANCE')


def main(folder):
    folder=Path(folder);out=folder/'finite_review.json';out.unlink(missing_ok=True)
    p=folder/'stage-witness.json';proof=json.loads(p.read_text());revision=proof.get('source_revision','')
    if not re.fullmatch('[0-9a-f]{40}',revision):raise ValueError('Missing historical source revision')
    # Research may have advanced since the cover run. Verify every recorded
    # source against its actual Git object; never relabel it as current source.
    for name,h in proof['source_sha256'].items():
        if Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError('Unsafe recorded source')
        data=subprocess.check_output(['git','show',revision+':'+name],cwd=ROOT)
        if hashlib.sha256(data).hexdigest()!=h:raise ValueError('Recorded source differs: '+name)
    record=proof['proofs']['reachable']
    if record['status']!='PASS' or len(record['witnesses_sha256'])!=2:raise ValueError('Incomplete native controller covers')
    verify_record(folder/'reachable',record)
    decoded={}
    for name in record['witnesses_sha256']:
        path=folder/'reachable'/name;wire=frames(path)
        decoded[name]=dict(wire=validate(wire),native=validate_native(wire,native_frames(path)),
            mux=validate_mux(mux_frames(path)))
    if {r['native']['controller_bit'] for r in decoded.values()}!={0,1}:raise ValueError('Missing ACK/NACK alternatives')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_native_controller.py',
        'scripts/ci/phase4_i2c_controller_response.py','scripts/ci/phase4_i2c_owner_witness.py',
        'scripts/ci/phase4_i2c_advance_read.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(ci_run=proof['ci_run'],source_revision=revision,
        source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,finite_native_controller_witnesses_accepted=True,
        unbounded_native_controller_accepted=False,phase4_gate_complete=False,
        scope='Finite actual compiled L1/SRAM/controller-wire examples only; no unbounded integration acceptance.'),indent=2)+'\n')
    print('Both actual-L1 controller covers independently decoded: seven SRAM returns, real ACK/NACK endpoints; finite only')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,required=True)
    main(p.parse_args().folder)
