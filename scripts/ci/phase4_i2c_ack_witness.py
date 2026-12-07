"""Independently decode finite native first-ACK witnesses, never proof closure."""
import json
from pathlib import Path
import sys

from phase4_coverage import ROOT, sha

FIELDS = ['active','done','address','raw_scl','raw_sda','master_sda','target_out',
          'target_oe','target_low','command_take','heads','released','lane_seq','port_last','rx_load']


def snapshots(path):
    scope=[];names={};values={};frames=[];now=None
    def save():
        if now is not None and now%10==0:
            frames.append({n:values.get(code) for n,code in names.items()})
    for line in path.read_text().splitlines():
        parts=line.split()
        if not parts:continue
        if parts[0]=='$scope':scope.append(parts[2])
        elif parts[0]=='$upscope':scope.pop()
        elif parts[0]=='$var' and scope==['i2c_first_ack'] and parts[4] in FIELDS:
            names[parts[4]]=parts[3]
        elif line.startswith('#'):
            save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split()
            values[code]=int(bits,2) if set(bits)<=set('01') else None
    save()
    if set(names)!=set(FIELDS):raise ValueError('Missing native/wire observations')
    return frames


def decode(frames, target):
    rows=[f for f in frames if f.get('active')]
    if not rows or not any(f.get('done')==1 for f in rows):raise ValueError('Incomplete endpoint')
    rows=rows[:next(i for i,f in enumerate(rows) if f.get('done')==1)+1]
    if any(any(type(f.get(n)) is not int for n in FIELDS) for f in rows):
        raise ValueError('Missing or unknown observations')
    address=rows[0]['address'];want=(address&254)==target
    if any(f['address']!=address for f in rows):raise ValueError('Changed address')
    starts=0;prev_scl=prev_sda=1;samples=[];rises=[];falls=[];commands=[];publications=0
    ack_rise=ack_fall=None
    for clock,f in enumerate(rows):
        scl,sda,low=f['raw_scl'],f['raw_sda'],f['target_low']
        if low!=int(bool(f['target_oe'] and not f['target_out'])) or sda!=(f['master_sda'] and not low):
            raise ValueError('Broken open-drain wire relation')
        if prev_scl and scl and prev_sda and not sda:starts+=1
        if scl and not prev_scl:
            samples.append(sda);rises.append(clock)
            if len(samples)==9:ack_rise=clock
        if prev_scl and not scl:
            falls.append(clock)
            if len(samples)==9:ack_fall=clock
        if f['command_take']:
            commands.append((clock,(f['heads']>>72)&((1<<18)-1)))
            if clock+1>=len(rows):raise ValueError('Unobserved command release')
            after=rows[clock+1]
            if (after['port_last']>>4)&1 != f['lane_seq']&1:
                raise ValueError('Consumer did not record producer sequence')
            if after['lane_seq']&1 == f['lane_seq']&1 and not (after['released']>>4)&1:
                raise ValueError('Producer not released after command consumption')
        publications+=f['rx_load']
        if ack_rise is not None and ack_fall is None and scl and low!=want:
            raise ValueError('ACK not held through ninth high phase')
        if ack_fall is not None and clock>=ack_fall+3 and low:
            raise ValueError('SDA not released after ACK')
        if not want and low:raise ValueError('Nonmatching address drove SDA')
        prev_scl,prev_sda=scl,sda
    if starts!=1 or len(samples)!=9 or ack_fall is None:raise ValueError('Wrong START or clock framing')
    decoded=0
    for bit in samples[:8]:decoded=(decoded<<1)|bit
    if decoded!=address or samples[8]!=int(not want):raise ValueError('Wrong wire address or ACK bit')
    if len(falls)!=10 or any(b-a<4 for a,b in zip(sorted(rises+falls),sorted(rises+falls)[1:])):
        raise ValueError('Incomplete or too-short clock phases')
    for clock in range(falls[8]+3,ack_rise+1):
        if rows[clock]['target_low']!=want:raise ValueError('ACK setup missing before ninth rise')
    expected=[] if not want else [0,0x70ff] if address&1 else [0]
    if [word for _,word in commands]!=expected:raise ValueError('Wrong native TX command sequence')
    if publications!=(2 if want else 3):raise ValueError('Unexpected RX publication, including own ACK')
    return dict(address=address,decoded_address=decoded,ack_bit=samples[8],
        scl_rises=rises,ack_release_fall=ack_fall,commands=commands,
        rx_publications=publications,observer_clocks=len(rows),matching=want)


def main():
    sys.path.insert(0,str(ROOT/'scripts'))
    from formal_i2c_first_ack import generate
    from formal_i2c_first_address import compile_file, compiled_image_hash
    output=ROOT/'build/phase4_i2c_ack_witness.json'
    output.unlink(missing_ok=True)
    prefix_receipt=ROOT/'docs/reports/phase4_i2c_first_address.json'
    prefix=json.loads(prefix_receipt.read_text())
    for name,digest in prefix['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed accepted-prefix input: '+name)
    bound=set(prefix['source_sha256'])|{'scripts/formal_i2c_first_ack.py','scripts/ci/phase4_i2c_ack_witness.py'}
    before={n:sha(ROOT/n) for n in sorted(bound)}
    image,_=compile_file(ROOT/'programs/i2c_target_eeprom_guard.trw')
    folder=ROOT/'build/formal_i2c_first_ack_wire_witness'
    cover=json.loads((folder/'covers.json').read_text())
    if cover['status']!='PASS' or sorted(cover['cover_steps'])!=[140,140,140] or len(cover['witnesses_sha256'])!=3:
        raise ValueError('Missing three native-wire endpoint covers')
    if sha(folder/'reachable.log')!=cover['log_sha256']:raise ValueError('Changed cover log')
    # Recreate every source/hex input from current maintained generators. The
    # native source and image must match the actual run, not just a receipt label.
    fresh=ROOT/'build/formal_i2c_first_ack_witness_recheck';generate(fresh)
    inputs={}
    for path in fresh.iterdir():
        if not path.is_file() or path.name=='proof.sby':continue
        actual=folder/'native'/path.name
        if not actual.is_file() or sha(actual)!=sha(path):raise ValueError('Changed witness input: '+path.name)
        inputs[path.name]=sha(path)
    decoded=[]
    for name,digest in cover['witnesses_sha256'].items():
        path=folder/'reachable'/name
        if sha(path)!=digest:raise ValueError('Changed waveform')
        decoded.append(dict(path=name,sha256=digest,**decode(snapshots(path),image['params']['ADDR']<<1)))
    if {(d['matching'],d['address']&1) for d in decoded if d['matching']}!={(True,0),(True,1)} or sum(not d['matching'] for d in decoded)!=1:
        raise ValueError('Missing read/write/nonmatching witness families')
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Sources changed during acceptance')
    result=dict(compiled_image_sha256=compiled_image_hash(image),source_sha256=before,
        generated_input_sha256=inputs,prefix_receipt_sha256=sha(prefix_receipt),cover=cover,witnesses=decoded,
        safety_accepted=False,phase4_gate_complete=False,
        scope='Three independently decoded fixed-schedule native ACK wire traces, actual compiled L0/L1 and fabric, direct guard feedback and read-only synchronous SRAM contract. Finite existential evidence only; symbolic safety, later SRAM writes/transactions/recovery remain open.')
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(decoded,indent=2))


if __name__=='__main__':main()
