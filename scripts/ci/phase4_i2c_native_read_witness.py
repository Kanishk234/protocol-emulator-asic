"""Decode a finite actual-L1 read witness; never accept unbounded safety from it."""
import json
from phase4_coverage import ROOT,sha
from phase4_i2c_read_byte_witness import snapshots,decode,verify_record
from phase4_i2c_owner_witness import mux_frames,validate_mux

FIELDS={'active','done','memory_en','memory_we','memory_addr','memory_data','memory_debug_regs','memory_debug_state','memory_debug_flags','memory_debug_rpc','memory_debug_rir_valid'}
READS=[(2,299),(299,0x0841),(300,0x88ff),(301,0x1802),(302,0xc420),(33,255),(303,0xf100)]


def native_frames(path):
    scope=[];names={};values={};frames=[];now=None
    def save():
        if now is not None and now%10==0:frames.append({name:values.get(code) for name,code in names.items()})
    for line in path.read_text().splitlines():
        parts=line.split()
        if not parts:continue
        if parts[0]=='$scope':scope.append(parts[2])
        elif parts[0]=='$upscope':scope.pop()
        elif parts[0]=='$var' and scope==['i2c_first_ack'] and parts[4] in FIELDS:names[parts[4]]=parts[3]
        elif line.startswith('#'):save();now=int(line[1:])
        elif line.startswith('b'):
            bits,code=line[1:].split();values[code]=int(bits,2) if set(bits)<=set('01') else None
    save()
    if set(names)!=FIELDS:raise ValueError('Missing actual L1/SRAM observations: '+str(FIELDS-set(names)))
    return frames


def validate_native(frames):
    rows=[row for row in frames if row.get('active')]
    if not rows or not any(row.get('done')==1 for row in rows):raise ValueError('Missing complete native endpoint')
    rows=rows[:next(i for i,row in enumerate(rows) if row.get('done')==1)+1]
    actual=[]
    for clock,row in enumerate(rows):
        if row.get('memory_we')!=0:raise ValueError('Unexpected native SRAM write')
        if row.get('memory_en'):
            if clock+1>=len(rows):raise ValueError('Missing native one-clock return')
            actual.append((row['memory_addr'],rows[clock+1]['memory_data']))
    if actual!=READS:raise ValueError('Wrong compiled advance-read SRAM access/return history')
    end=rows[-1]
    if (end.get('memory_debug_regs'),end.get('memory_debug_state'),end.get('memory_debug_flags'))!=(0x000000ff00ff0001,7,0):raise ValueError('Wrong native pointer/cache/return endpoint')
    if end.get('memory_debug_rir_valid')!=0 or end.get('memory_debug_rpc')!=304:raise ValueError('Unfinished native read routine')
    return dict(reads=actual,one_clock_returns=True,pointer=1,cache=255,state='M_WAIT',routine_returned=True)


def run_observed_cover():
    from formal_i2c_native_read import prepare as native_prepare
    from formal_i2c_prefix_composition import replace_once
    from formal_task_checkpoint import run_checkpoint
    folder=ROOT/'build/formal_i2c_native_read';source=folder/'read-cover-observed-source'
    native_prepare(source)
    path=source/'service.sv';text=path.read_text()
    text=replace_once(text,'(* anyconst *) reg [7:0] address;',"wire [7:0] address=8'ha1;")
    goals=[line for line in text.splitlines() if line.strip().startswith('cover(done')]
    if len(goals)!=3:raise ValueError('Changed native cover inventory')
    text='\n'.join(line for line in text.splitlines() if line not in goals or line.strip().startswith('cover(done && is_read'))+'\n' 
    text=replace_once(text,'    wire memory_en,memory_we;',
        '    (* keep *) wire memory_en,memory_we;')
    text=replace_once(text,'endmodule',"    reg memory_no_writes=1;\n    always @(posedge clk) if(active && memory_we) memory_no_writes<=0;\nendmodule")
    text=replace_once(text,'cover(done && is_read','cover(done && memory_no_writes && is_read')
    path.write_text(text)
    record=run_checkpoint('proof.sby',source,'reachable',folder/'read_cover_observed','PASS','smtbmc z3',timeout_seconds=900)
    (folder/'read_cover_observed_diagnostic.json').write_text(json.dumps(dict(reachable=record,accepted=False,scope='Finite complete native read with retained write observation and no-write history; not unbounded safety.'),indent=2)+'\n')


def main():
    folder=ROOT/'build/formal_i2c_native_read';output=folder/'native_wire_review.json';output.unlink(missing_ok=True)
    record_path=folder/'read_cover_observed_diagnostic.json';record=json.loads(record_path.read_text())['reachable']
    if record['status']!='PASS':raise ValueError('Missing completed native read cover')
    verify_record(folder/'read_cover_observed',record)
    if len(record['witnesses_sha256'])!=1:raise ValueError('Missing single complete native read witness')
    covers={}
    for name,digest in record['witnesses_sha256'].items():
        vcd=folder/'read_cover_observed'/name;wire=decode(snapshots(vcd))
        if wire['kind']!='cold_first_read':raise ValueError('Wrong native wire endpoint')
        covers[name]=dict(vcd_sha256=digest,wire=wire,mux=validate_mux(mux_frames(vcd)),memory=validate_native(native_frames(vcd)))
    parent_path=ROOT/'docs/reports/phase4_i2c_read_pad_owners.json';parent=json.loads(parent_path.read_text())
    names=set(parent['source_sha256'])|{'docs/reports/phase4_i2c_read_pad_owners.json','scripts/formal_i2c_native_read.py','scripts/ci/phase4_i2c_native_read_witness.py','scripts/ci/phase4_i2c_owner_witness.py','scripts/ci/phase4_i2c_read_byte_witness.py','scripts/ci/phase4_i2c_ack_witness.py'}
    sources={name:sha(ROOT/name) for name in sorted(names)}
    for name,digest in parent['source_sha256'].items():
        if sources[name]!=digest:raise ValueError('Changed native parent dependency')
    output.write_text(json.dumps(dict(source_sha256=sources,cover_receipt_sha256=sha(record_path),cover_record=record,covers=covers,
        scope='Finite fixed-schedule native L1/compiled one-clock SRAM/whole cold FF-byte and owner-routing witness. Initial cache is used, advance_read loads the next cache and returns. No unbounded acceptance, controller ACK/NACK, later bytes/writes/queued/repeated/recovery or whole I2C theorem.',phase4_gate_complete=False),indent=2)+'\n')
    print(json.dumps(covers,indent=2))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run-cover',action='store_true')
    if parser.parse_args().run_cover:run_observed_cover()
    main()
