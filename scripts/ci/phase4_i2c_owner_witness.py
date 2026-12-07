"""Independently check native owner routing alongside the cold-byte wire witness."""
import json
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import snapshots,decode,verify_record

FIELDS={'active','mux_owners','mux_out','mux_oe','target_out','target_oe','target_low','guard_level','guard_oe','guard_pad'}
EXPECTED=((1<<48)-1) & ~(7<<24) & ~(7<<21) | (1<<21)


def mux_frames(path):
    scope=[];names={};values={};frames=[];now=None
    def save():
        if now is not None and now%10==0:frames.append({name:values.get(code) for name,code in names.items()})
    for line in path.read_text().splitlines():
        words=line.split()
        if not words:continue
        if words[0]=='$scope':scope.append(words[2])
        elif words[0]=='$upscope':scope.pop()
        elif words[0]=='$var' and scope==['i2c_first_ack'] and words[4] in FIELDS:names[words[4]]=words[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<=set('01') else None
    save()
    if set(names)!=FIELDS:raise ValueError('Missing native mux observations')
    return frames


def validate_mux(frames):
    rows=[row for row in frames if row.get('active')]
    if not rows:raise ValueError('No active native mux observations')
    for row in rows:
        if set(row)!=FIELDS or any(type(row[name]) is not int for name in FIELDS):raise ValueError('Unknown mux observation')
        if row['mux_owners']!=EXPECTED:raise ValueError('Wrong compiled owner map')
        for bit,level,enable in [(8,'target_out','target_oe'),(7,'guard_level','guard_oe')]:
            if (row['mux_out']>>bit)&1 != row[level] or (row['mux_oe']>>bit)&1 != row[enable]:raise ValueError('Native owner routing mismatch')
        if row['target_low']!=int(bool((row['mux_oe']>>8)&1 and not (row['mux_out']>>8)&1)):raise ValueError('Broken native SDA mux path')
        if row['guard_pad']!=int(bool((row['mux_oe']>>7)&1 and (row['mux_out']>>7)&1)):raise ValueError('Broken native guard feedback path')
    return dict(active_clocks=len(rows),owner_map=[[16,0],[15,1]],sda_and_guard_routed=True)


def main():
    folder=ROOT/'build/formal_i2c_read_pad_owners';output=folder/'wire_review.json';output.unlink(missing_ok=True)
    path=folder/'result.json';proof=json.loads(path.read_text())
    if proof['safety_kind']!='unbounded k-induction' or proof['proofs']['safety']['status']!='PASS':raise ValueError('Missing owner safety')
    for name,digest in proof['source_sha256'].items():
        if sha(ROOT/name)!=digest:raise ValueError('Changed owner proof source')
    for group in ['proofs','mutation_controls']:
        for task,record in proof[group].items():
            verify_record(folder/task,record)
            if record['status']!=('FAIL' if group=='mutation_controls' else 'PASS'):raise ValueError('Incomplete owner proof/control')
    covers=proof['proofs']['reachable']['witnesses_sha256']
    if len(covers)!=1:raise ValueError('Missing single native read cover')
    decoded={}
    for name,digest in covers.items():
        vcd=folder/'reachable'/name;wire=decode(snapshots(vcd))
        if wire['kind']!='cold_first_read':raise ValueError('Missing completed native read')
        decoded[name]=dict(vcd_sha256=digest,wire=wire,mux=validate_mux(mux_frames(vcd)))
    sources=['scripts/ci/phase4_i2c_owner_witness.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_i2c_ack_witness.py']
    output.write_text(json.dumps(dict(proof_receipt_sha256=sha(path),decoder_source_sha256={name:sha(ROOT/name) for name in sources},covers=decoded,
        scope='Independent finite completed FF-byte decoding and exact native owner/mux feedback check, supplementing conditional unbounded safety. No later controller/memory/recovery theorem.'),indent=2)+'\n')
    print(json.dumps(decoded,indent=2))


if __name__=='__main__':main()
