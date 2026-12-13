"""Independently recover fresh conditional-prefix proofs, controls and decoders."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT,sha
from formal_i2c_cold_refresh import STAGES,CONTROLS,prepare,context,cover_source,control_source,validate_decoded
from formal_i2c_first_ack_composed import cache_dependency
from formal_i2c_first_address import projection_dependency
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config,recover
from tripc.response import compiled_image_hash
from phase4_i2c_read_byte_witness import snapshots,decode
from phase4_i2c_owner_witness import mux_frames,validate_mux
from phase4_i2c_native_read_witness import native_frames,validate_native


def compact(record):
    return {k:record[k] for k in ['status','engine','log_sha256','task_config_sha256','status_sha256','witnesses_sha256']}


def checked(source,task,actual,saved,expect,induction=False):
    row=recover(dump_config('proof.sby',source,task),source,actual,expect,'smtbmc z3',require_induction=induction)
    for k in ['status','engine','log_sha256','task_config_sha256','status_sha256','generated_inputs_sha256','witnesses_sha256','cover_steps']:
        if row[k]!=saved[k]:raise ValueError('Saved native result differs: '+str(actual)+' '+k)
    return compact(row)


def observed_source(source):
    p=source/'service.sv';text=p.read_text()
    text=replace_once(text,'(* anyconst *) reg [7:0] address;',"wire [7:0] address=8'ha1;")
    goals=[l for l in text.splitlines() if l.strip().startswith('cover(done')]
    if len(goals)!=3:raise ValueError('Changed native witness goals')
    text='\n'.join(l for l in text.splitlines() if l not in goals or l.strip().startswith('cover(done && is_read'))+'\n'
    text=replace_once(text,'    wire memory_en,memory_we;','    (* keep *) wire memory_en,memory_we;')
    text=replace_once(text,'endmodule',"    reg memory_no_writes=1;\n    always @(posedge clk) if(active && memory_we) memory_no_writes<=0;\nendmodule")
    text=replace_once(text,'cover(done && is_read','cover(done && memory_no_writes && is_read')
    p.write_text(text)


def main(artifacts,output):
    artifacts,output=Path(artifacts),Path(output);output.unlink(missing_ok=True)
    sources={};stages={};run=None;revision=None
    for stage in STAGES:
        artifact=artifacts/('formal-phase4-i2c-'+stage)
        folder=artifact/'formal_i2c_cold_refresh'/stage
        data=json.loads((folder/'result.json').read_text());inputs=json.loads((folder/'inputs.json').read_text())
        fresh,before,parent=context(stage)
        if (data['source_sha256']!=before or data['source_context']!=fresh or data['historical_inventory_receipt']!=parent
                or any(data[k]!=v for k,v in inputs.items())):raise ValueError('Stale or inconsistent fresh prefix sources')
        if run is None:run,revision=data['ci_run'],data['source_revision']
        if (data['ci_run'],data['source_revision'],data['stage'])!=(run,revision,stage):raise ValueError('Mixed fresh prefix run')
        for name,digest in before.items():
            if name in sources and sources[name]!=digest:raise ValueError('Conflicting native source')
            sources[name]=digest
        native=ROOT/'build/cold-refresh-independent-review'/stage/'native';image,report=prepare(native,stage)
        if data['compiled_image_sha256']!=compiled_image_hash(image):raise ValueError('Changed compiled image')
        cache_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_first_cached_reply.json').read_text()))
        projection_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
        for p in native.iterdir():
            if p.is_file() and p.read_bytes()!=(folder/'native'/p.name).read_bytes():raise ValueError('Different original native graph: '+p.name)
        proofs={};controls={};decoded={}
        if stage=='native_read_witness':
            if set(data['proofs'])!={'reachable'} or data['mutation_controls']:raise ValueError('Wrong finite witness status inventory')
            observed_source(native)
            actual=artifact/'formal_i2c_native_read/read_cover_observed'
            saved=data['proofs']['reachable'];proofs['reachable']=checked(native,'reachable',actual,saved,'PASS')
            for name,digest in saved['witnesses_sha256'].items():
                p=actual/name;decoded[name]=dict(wire=decode(snapshots(p)),mux=validate_mux(mux_frames(p)),memory=validate_native(native_frames(p)),vcd_sha256=digest)
        else:
            proofs['safety']=checked(native,'safety',folder/'safety',data['proofs']['safety'],'PASS',True)
            if stage in ['first_read_byte','read_pad_owners']:
                read=image['lanes']['L0']['k'][1]|1
                addresses={'read':read,'write':read&254,'nack':(read&254)^2} if stage=='first_read_byte' else {'read':read}
                prefixes=dict(read='cover(done && is_read',write='cover(done && want',nack='cover(done && !want')
                expected={'safety'}|{'cover_'+n for n in addresses}
                for name,address in addresses.items():
                    source=native.parent/('cover-'+name);cover_source(native,source,address,prefixes[name])
                    key='cover_'+name;saved=data['proofs'][key]
                    proofs[key]=checked(source,'reachable',folder/key,saved,'PASS')
                    if len(saved['witnesses_sha256'])!=1:raise ValueError('Missing single endpoint witness')
                    for witness,digest in saved['witnesses_sha256'].items():
                        p=folder/key/witness;decoded[key+'/'+witness]=dict(wire=decode(snapshots(p)),vcd_sha256=digest)
                        if stage=='read_pad_owners':decoded[key+'/'+witness]['mux']=validate_mux(mux_frames(p))
            else:
                expected={'safety','reachable'};saved=data['proofs']['reachable']
                proofs['reachable']=checked(native,'reachable',folder/'reachable',saved,'PASS')
                if len(saved['witnesses_sha256'])!=3:raise ValueError('Missing original three prefix covers')
            if set(data['proofs'])!=expected or set(data['mutation_controls'])!=set(CONTROLS[stage]):raise ValueError('Changed original task/control inventory')
            for name in CONTROLS[stage]:
                source=native.parent/name;control_source(native,source,stage,name,image)
                controls[name]=checked(source,'safety',folder/name,data['mutation_controls'][name],'FAIL')
        validate_decoded(stage,decoded)
        if json.loads(json.dumps(decoded))!=data['decoded_covers']:raise ValueError('Native wire/memory decode differs')
        stages[stage]=dict(result_sha256=sha(folder/'result.json'),inputs_sha256=sha(folder/'inputs.json'),
            compiled_image_sha256=data['compiled_image_sha256'],proofs=proofs,mutation_controls=controls,decoded_covers=decoded)
    output.write_text(json.dumps(dict(ci_run=run,source_revision=revision,source_sha256=sources,
        stages=stages,reviewer_sha256=sha(Path(__file__)),accepted=True,phase4_gate_complete=False,
        scope='Fresh five conditional cold-prefix unbounded inductions, original covers and13 actual FAIL/VCD controls, plus finite native L1 wire/SRAM witness. Original graph/config/assumptions/oracles and independent wire/mux/native-memory decoders recovered on actual qualified source. Cold native-L1 reduction remains in five proofs; not complete/general I2C, warm/repeated/recovery/timing composition or L5b acceptance.'),indent=2)+'\n')
    print('Five fresh conditional inductions, original covers,13 controls and finite native read independently accepted')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--artifacts',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();main(a.artifacts,a.output)
