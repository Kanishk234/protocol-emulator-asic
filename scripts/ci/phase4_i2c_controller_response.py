"""Decode controller ACK/NACK wires and native fabric delivery independently."""
import argparse
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import verify_record
from phase4_i2c_owner_witness import mux_frames,validate_mux

FIELDS={'active','controller_done','controller_bit','raw_scl','raw_sda','master_sda',
    'target_out','target_oe','target_low','rx_load','rx_tag','rx_data','lane_take',
    'memory_take','heads','received_controller','lane_state','command_take'}


def frames(path):
    scope=[];names={};values={};rows=[];now=None
    def number(bits):return int(bits,2) if bits and set(bits)<={'0','1'} else None
    def save():
        if now is None or now%10:return
        row={}
        for name,code in names.items():
            bits=values.get(code,'x')
            if name=='heads':
                bits=bits.rjust(162,bits[0] if bits[0] in 'xz' else '0')
                for output,offset in [('head0',0),('head3',54),('head4',72)]:row[output]=number(bits[162-offset-18:162-offset])
                continue
            if name in ['lane_take','memory_take']:
                bits=bits.rjust(2,bits[0] if bits[0] in 'xz' else '0')
                bits=bits[-1:] if name=='lane_take' else bits[-2:-1]
            row[name]=number(bits)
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
    if set(names)!=FIELDS:raise ValueError('Missing native controller observations: '+str(sorted(FIELDS-set(names))))
    return rows


def validate(rows):
    rows=[r for r in rows if r.get('active')]
    ends=[i for i,r in enumerate(rows) if r.get('controller_done')==1]
    if not ends:raise ValueError('Missing actual controller-delivery endpoint')
    rows=rows[:ends[0]+1];bit=rows[-1].get('controller_bit')
    if type(bit) is not int or bit not in [0,1]:raise ValueError('Unknown controller bit')
    rises=[];falls=[];samples=[];starts=[];publications=[];lane=[];memory=[];commands=[]
    prev_scl=prev_sda=1
    for i,r in enumerate(rows):
        for n in ['raw_scl','raw_sda','master_sda','target_out','target_oe','target_low',
                  'rx_load','lane_take','memory_take','command_take']:
            if type(r.get(n)) is not int or r[n] not in [0,1]:raise ValueError('Unknown controller wire/control')
        if r.get('controller_bit')!=bit:raise ValueError('Changing controller bit')
        scl,sda=r['raw_scl'],r['raw_sda']
        if r['target_low']!=int(bool(r['target_oe'] and not r['target_out'])) or sda!=int(bool(r['master_sda'] and not r['target_low'])):raise ValueError('Broken open-drain bus')
        if scl and prev_scl and prev_sda and not sda:starts.append(i)
        if scl and not prev_scl:rises.append(i);samples.append(sda)
        if prev_scl and not scl:falls.append(i)
        if r['rx_load']:publications.append((i,r.get('rx_tag'),r.get('rx_data')))
        if r['lane_take']:lane.append((i,r.get('head0')))
        if r['memory_take']:memory.append((i,r.get('head3')))
        if r['command_take']:commands.append(r.get('head4'))
        prev_scl,prev_sda=scl,sda
    if len(starts)!=1 or len(rises)!=18 or len(falls) not in [18,19]:raise ValueError('Wrong controller wire framing')
    if falls[0]-starts[0]<40:raise ValueError('Short START hold')
    edges=sorted(rises+falls)
    if any(b-a<4 for a,b in zip(edges,edges[1:])):raise ValueError('Short SCL phase')
    if falls[8]-rises[7]<13:raise ValueError('Short final address high')
    address=0
    for b in samples[:8]:address=(address<<1)|b
    if address!=161 or samples[8]!=0 or samples[9:17]!=[1]*8 or samples[17]!=bit:raise ValueError('Wrong address/ACK/read/controller bits')
    if commands!=[0,0x70ff]:raise ValueError('Wrong address/read commands')
    for i in range(falls[8]+3,falls[9]):
        if rows[i]['target_low']!=1:raise ValueError('Address ACK setup/hold missing')
    # FF read bits are released by the target. SDA may change for the next
    # ACK during the low tail after the last data fall, not during SCL high.
    for i in range(falls[9]+3,len(rows)):
        if rows[i]['target_oe'] or rows[i]['target_low']:raise ValueError('Target drove during read/controller response')
        if i<falls[17] and rows[i]['raw_scl'] and rows[i]['raw_sda']!=1:raise ValueError('Unstable read data')
        if i>=falls[17] and rows[i]['master_sda']!=bit:raise ValueError('Unstable controller setup/hold')
    if len(publications)!=3 or [t for i,t,v in publications]!=[2,0,0]:raise ValueError('Wrong native RX publication sequence')
    if publications[0][2] is None or publications[0][2]>>15 or [v for i,t,v in publications[1:]]!=[161,bit]:raise ValueError('Wrong native RX payload')
    if [v for i,v in lane]!=[0x20000,161,bit]:raise ValueError('Wrong native lane input consumption')
    if [v for i,v in memory]!=[0x13009,1,bit]:raise ValueError('Wrong memory input delivery')
    if not rises[17]<publications[2][0]<lane[2][0]<memory[2][0]:raise ValueError('Wrong controller pipeline order')
    latency=memory[2][0]-rises[17]
    if latency>20:raise ValueError('Controller delivery exceeds20 clocks')
    if rows[-1].get('received_controller')!=bit or rows[memory[2][0]].get('lane_state')!=(0 if bit else 4):raise ValueError('Wrong controller endpoint/state')
    return dict(address=address,read_byte=255,controller_bit=bit,delivery_clocks=latency,
        rx_publications=publications,lane_takes=lane,memory_takes=memory,commands=commands)


def main(folder):
    folder=Path(folder);out=folder/'review.json';out.unlink(missing_ok=True)
    p=folder/'result.json';proof=json.loads(p.read_text())
    if not proof.get('source_sha256'):raise ValueError('Missing controller proof binding')
    for n,h in proof['source_sha256'].items():
        if sha(ROOT/n)!=h:raise ValueError('Changed controller proof input: '+n)
    if set(proof['proofs'])!={'safety','reachable'} or proof['proofs']['safety']['engine']!='smtbmc z3' or 'successful proof by k-induction.' not in (folder/'safety.log').read_text():raise ValueError('Missing unbounded controller proof')
    if set(proof['mutation_controls'])!={'wrong_forwarded_bit','blocked_memory_take'}:raise ValueError('Missing controller controls')
    for group in ['proofs','mutation_controls']:
        for n,r in proof[group].items():
            if r['status']!=('PASS' if group=='proofs' else 'FAIL'):raise ValueError('Incomplete controller evidence')
            verify_record(folder/n,r)
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=2:raise ValueError('Missing both controller covers')
    decoded={n:dict(controller=validate(frames(folder/'reachable'/n)),mux=validate_mux(mux_frames(folder/'reachable'/n))) for n in covers}
    if {r['controller']['controller_bit'] for r in decoded.values()}!={0,1}:raise ValueError('Missing ACK/NACK choices')
    sources={n:sha(ROOT/n) for n in ['scripts/ci/phase4_i2c_controller_response.py',
        'scripts/ci/phase4_i2c_owner_witness.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_coverage.py']}
    out.write_text(json.dumps(dict(source_sha256=proof['source_sha256'],decoder_source_sha256=sources,
        proof_receipt_sha256=sha(p),covers=decoded,controller_wire_delivery_accepted=True,
        scope=proof['scope'],phase4_gate_complete=False),indent=2)+'\n')
    print('Controller ACK/NACK wire, RX/lane/memory delivery and20-clock bound independently verified')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--folder',type=Path,default=ROOT/'build/formal_i2c_controller_response')
    main(p.parse_args().folder)
