"""Independently decode the native cold first-read-byte completion covers."""
import json
from pathlib import Path
from phase4_coverage import ROOT,sha
from phase4_i2c_ack_witness import FIELDS,snapshots,decode as decode_ack


def decode(frames,target=160):
    active=[row for row in frames if row.get('active')]
    if not active or not any(row.get('done')==1 for row in active):raise ValueError('Incomplete byte endpoint')
    rows=active[:next(i for i,row in enumerate(active) if row.get('done')==1)+1]
    if any(any(type(row.get(name)) is not int for name in FIELDS) for row in rows):raise ValueError('Missing or unknown native observations')
    address=rows[0]['address'];matching=(address&254)==target
    if not (matching and address&1):return dict(kind='ack_only',**decode_ack(frames,target))
    if any(row['address']!=address for row in rows):raise ValueError('Changed address')
    starts=0;previous_scl=previous_sda=1;samples=[];rises=[];falls=[];commands=[];publications=0
    for clock,row in enumerate(rows):
        scl,sda,low=row['raw_scl'],row['raw_sda'],row['target_low']
        if low!=int(bool(row['target_oe'] and not row['target_out'])) or sda!=int(bool(row['master_sda'] and not low)):
            raise ValueError('Broken open-drain relation')
        if previous_scl and scl and previous_sda and not sda:starts+=1
        if scl and not previous_scl:samples.append(sda);rises.append(clock)
        if previous_scl and not scl:falls.append(clock)
        if row['command_take']:
            commands.append((clock,(row['heads']>>72)&0x3ffff))
            if clock+1>=len(rows):raise ValueError('Missing native release observation')
            after=rows[clock+1]
            if ((after['port_last']>>4)&1)!=(row['lane_seq']&1):raise ValueError('Consumer sequence mismatch')
            if (after['lane_seq']&1)==(row['lane_seq']&1) and not ((after['released']>>4)&1):raise ValueError('Producer not released')
        publications+=row['rx_load'];previous_scl,previous_sda=scl,sda
    if starts!=1 or len(samples)!=17 or len(falls)!=18:raise ValueError('Wrong first-byte wire framing')
    decoded=0
    for bit in samples[:8]:decoded=(decoded<<1)|bit
    value=0
    for bit in samples[9:]:value=(value<<1)|bit
    if decoded!=address or samples[8]!=0 or value!=255:raise ValueError('Wrong address/ACK/read byte')
    if [word for _,word in commands]!=[0,0x70ff]:raise ValueError('Wrong native read command sequence')
    if publications!=2:raise ValueError('Unexpected RX publication, including own read')
    if any(b-a<4 for a,b in zip(sorted(rises+falls),sorted(rises+falls)[1:])):raise ValueError('Too-short SCL phase')
    for clock in range(falls[8]+3,falls[9]):
        if rows[clock]['target_low']!=1:raise ValueError('ACK setup/hold missing')
    for clock in range(falls[9]+3,len(rows)):
        row=rows[clock]
        if row['target_low'] or not row['raw_sda'] or not row['master_sda']:raise ValueError('Wrong read-data setup/hold/release')
    return dict(kind='cold_first_read',address=address,decoded_address=decoded,ack_bit=0,
        read_byte=value,read_bits=len(samples)-9,scl_rises=rises,ack_fall=falls[9],data_tail_fall=falls[-1],
        commands=commands,rx_publications=publications,observer_clocks=len(rows))


def verify_record(base,record):
    if record.get('status') not in ['PASS','FAIL']:raise ValueError('Incomplete proof record')
    if sha(base.with_suffix('.log'))!=record['log_sha256']:raise ValueError('Changed proof log')
    if record.get('subtasks'):
        if record['status']!='PASS' or any(row['status']!='PASS' for row in record['subtasks'].values()):
            raise ValueError('Incomplete cover aggregate')
        for name,row in record['subtasks'].items():verify_record(base/name,row)
    if record['status']=='FAIL' and not record['witnesses_sha256']:raise ValueError('Missing real fault witness')
    for name,digest in record['witnesses_sha256'].items():
        if sha(base/name)!=digest:raise ValueError('Changed native witness')
    if 'generated_inputs_sha256' in record:
        for name,digest in record['generated_inputs_sha256'].items():
            if sha(base/'src'/name)!=digest:raise ValueError('Changed formal snapshot')
        if sha(base/'config.sby')!=record['task_config_sha256']:raise ValueError('Changed task configuration')
        if sha(base/'status')!=record['status_sha256']:raise ValueError('Changed completed task status')


def main():
    folder=ROOT/'build/formal_i2c_first_read_byte';output=folder/'wire_review.json';output.unlink(missing_ok=True)
    proof_path=folder/'result.json';proof=json.loads(proof_path.read_text())
    if proof['proofs']['safety']['status']!='PASS' or proof['safety_kind']!='unbounded k-induction':raise ValueError('Missing byte safety')
    for name,digest in proof['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed byte proof source: '+name)
    for group in ['proofs','mutation_controls']:
        for task,record in proof[group].items():
            base=folder/task;verify_record(base,record)
            if group=='mutation_controls' and record['status']!='FAIL':raise ValueError('Missing real fault witness')
    covers={}
    for name,digest in proof['proofs']['reachable']['witnesses_sha256'].items():
        path=folder/'reachable'/name;covers[name]=dict(vcd_sha256=digest,decoded=decode(snapshots(path)))
    roles={('read' if row['decoded']['kind']=='cold_first_read' else 'write' if row['decoded']['matching'] else 'nack') for row in covers.values()}
    if len(covers)!=3 or roles!={'read','write','nack'}:raise ValueError('Missing native byte cover set')
    output.write_text(json.dumps(dict(proof_receipt_sha256=sha(proof_path),decoder_sha256=sha(__file__),
        native_parser_sha256=sha(ROOT/'scripts/ci/phase4_i2c_ack_witness.py'),covers=covers,
        scope='Independent finite wire/native cover decoding supplement to the separately checked unbounded conditional cold-prefix proof.'),indent=2)+'\n')
    print(json.dumps({name:row['decoded'] for name,row in covers.items()},indent=2))


if __name__=='__main__':main()
