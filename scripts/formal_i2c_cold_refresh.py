#!/usr/bin/env python3
"""Fresh original cold-prefix graphs on qualified hardware; no historical PASS transfer."""
import argparse
import importlib
import json
import os
from pathlib import Path
import shutil
import sys
from formal_channels import ROOT,sha
from formal_i2c_native_inputs import context_inputs
from formal_i2c_first_ack_composed import cache_dependency
from formal_i2c_first_address import projection_dependency
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import run_checkpoint
from tripc.response import compiled_image_hash

STAGES=['first_command','first_read_command','first_ack_release','first_read_byte','read_pad_owners','native_read_witness']
PARENTS={n:'first_address' for n in STAGES[:3]}
PARENTS.update(first_read_byte='first_ack_release',read_pad_owners='first_read_byte',native_read_witness='read_pad_owners')


def prepare(folder,stage):
    if stage not in STAGES:raise ValueError('Unknown cold-prefix stage')
    name='native_read' if stage=='native_read_witness' else stage
    return importlib.import_module('formal_i2c_'+name).prepare(folder)


def context(stage):
    parent_path='docs/reports/phase4_i2c_'+PARENTS[stage]+'.json'
    parent=json.loads((ROOT/parent_path).read_text())
    # Only the reviewed, physically qualified BS delta is admitted. This
    # context supplies an inventory, never an accepted current-hardware PASS.
    fresh=context_inputs(parent)
    names=set(parent['source_sha256'])|set(fresh['bound_input_paths'])|{
        parent_path,'scripts/formal_i2c_cold_refresh.py','.github/workflows/formal.yaml',
        'scripts/formal_task_checkpoint.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_first_cached_reply.json','docs/reports/phase4_i2c_event_projection.json',
        'scripts/formal_i2c_first_ack_composed.py','scripts/formal_i2c_native_inputs.py',
        'scripts/ci/phase4_i2c_native_read_witness.py','scripts/ci/phase4_i2c_read_byte_witness.py',
        'scripts/ci/phase4_i2c_owner_witness.py','scripts/ci/phase4_i2c_ack_witness.py'}
    names|={'scripts/formal_i2c_'+n+'.py' for n in STAGES[:-1]+['native_read']}
    return fresh,{n:sha(ROOT/n) for n in sorted(names)},parent_path


def cover_source(native,out,address,prefix):
    shutil.copytree(native,out,dirs_exist_ok=True)
    p=out/'service.sv';text=p.read_text()
    text=replace_once(text,'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{address};")
    lines=text.splitlines();goals=[l for l in lines if l.strip().startswith('cover(done')]
    kept=[l for l in goals if l.strip().startswith(prefix)]
    if len(goals)!=3 or len(kept)!=1:raise ValueError('Changed original cover inventory')
    p.write_text('\n'.join(l for l in lines if l not in goals or l in kept)+'\n')


def control_source(native,out,stage,name,image):
    shutil.copytree(native,out,dirs_exist_ok=True)
    mutations={
        'first_command':{
            'blocked_tx':('service.sv','.tx_avail(available[4])',".tx_avail(1'b0)"),
            'wrong_command':('service.sv','.tx_data(heads[87:72])',".tx_data(heads[87:72] ^ 16'd1)"),
            'missing_release':('service.sv',".take({3'd0,guard_take,command_take,memory_take,lane_take})",".take({3'd0,guard_take,1'b0,memory_take,lane_take})")},
        'first_read_command':{
            'blocked_reply':('service.sv','wire memory_request=first_reply ||',"wire memory_request=1'b0 && first_reply ||"),
            'wrong_forward':('trw_alu.v','`TRW_OP_OR:    d = a | b;',"`TRW_OP_OR:    d = (a | b) ^ 16'd1;"),
            'missing_read_release':('service.sv',".take({3'd0,guard_take,command_take,memory_take,lane_take})",".take({3'd0,guard_take,(command_take && !command_seen),memory_take,lane_take})")},
        'first_ack_release':{
            'suppress_ack':('trw_pin_tx.v','wire        bit_o = sreg[bi];',"wire        bit_o = 1'b1;"),
            'publish_own_ack':('trw_pin_rx.v','wire emit  = done && (!taint || rx_echo);','wire emit  = done;'),
            'wrong_forward':('trw_alu.v','`TRW_OP_OR:    d = a | b;',"`TRW_OP_OR:    d = (a | b) ^ 16'd1;")},
        'first_read_byte':{
            'wrong_last_bit':('trw_pin_tx.v','wire        bit_o = sreg[bi];',"wire        bit_o = sreg[bi] && !(sreg[7] && bi==0);"),
            'publish_own_read':('trw_pin_rx.v','wire emit  = done && (!taint || rx_echo);','wire emit  = done && (!taint || rx_echo || !fph_b);'),
            'short_read':('trw_pin_tx.v',"rem <= {1'b0, lenm1} + 5'd1;","rem <= lenm1==7 ? 5'd7 : {1'b0, lenm1} + 5'd1;")},
        'read_pad_owners':{
            'stolen_owner':('service.sv',".own_wdata(boot==4 ? 3'd0 : 3'd1)",".own_wdata(boot==4 ? 3'd2 : 3'd1)")}}
    file,old,new=mutations[stage][name];p=out/file;p.write_text(replace_once(p.read_text(),old,new))
    p=out/'proof.sby';text=p.read_text()
    depth=32 if stage=='read_pad_owners' else 230 if stage=='first_read_byte' else 160
    text=replace_once(text,'proof: mode prove\nproof: depth 32',f'proof: mode bmc\nproof: depth {depth}')
    if stage!='read_pad_owners':
        text=replace_once(text,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
    p.write_text(text)
    if stage=='first_read_byte':
        p=out/'service.sv';p.write_text(replace_once(p.read_text(),'(* anyconst *) reg [7:0] address;',f"wire [7:0] address=8'd{image['lanes']['L0']['k'][1]|1};"))


CONTROLS={
    'first_command':['blocked_tx','wrong_command','missing_release'],
    'first_read_command':['blocked_reply','wrong_forward','missing_read_release'],
    'first_ack_release':['suppress_ack','publish_own_ack','wrong_forward'],
    'first_read_byte':['wrong_last_bit','publish_own_read','short_read'],
    'read_pad_owners':['stolen_owner']}


def validate_decoded(stage,decoded):
    if stage=='first_read_byte':
        roles={('read' if r['wire']['kind']=='cold_first_read' else 'write' if r['wire']['matching'] else 'nack') for r in decoded.values()}
        if len(decoded)!=3 or roles!={'read','write','nack'}:raise ValueError('Missing native byte cover set')
    elif stage in ['read_pad_owners','native_read_witness']:
        if len(decoded)!=1 or next(iter(decoded.values()))['wire']['kind']!='cold_first_read':
            raise ValueError('Missing completed native read')


def main(stage,prepare_only=False):
    out=ROOT/'build/formal_i2c_cold_refresh'/stage;out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    fresh,before,parent_path=context(stage)
    native=out/'native';image,report=prepare(native,stage)
    cache_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_first_cached_reply.json').read_text()))
    projection_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
    text=(native/'service.sv').read_text()
    if (text.count('assume(')!=1 or 'assume(advance)' not in text
            or ".bitsync_active(1'b0)" not in text or ".bitsync_next(1'b0)" not in text):
        raise ValueError('Changed symbolic schedule or native inactive-BS connection')
    inputs=dict(stage=stage,ci_run=os.environ.get('GITHUB_RUN_ID'),source_revision=os.environ.get('GITHUB_SHA'),
        source_sha256=before,source_context=fresh,historical_inventory_receipt=parent_path,
        compiled_image_sha256=compiled_image_hash(image),accepted=False,
        theorem_dependency='Only unchanged source-bound native cold-cache and EVENT projection abstractions. Historical prefix hardware PASS is not transferred.')
    (out/'inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
    if prepare_only:return
    proofs={};controls={};decoded={}
    if stage=='native_read_witness':
        # The existing generator adds write observation and no-write cover
        # history; its old parent-source acceptance main is deliberately not
        # called. This is a new, explicitly bound finite witness review.
        sys.path.insert(0,str(ROOT/'scripts/ci'))
        from phase4_i2c_native_read_witness import run_observed_cover,native_frames,validate_native
        from phase4_i2c_read_byte_witness import snapshots,decode,verify_record
        from phase4_i2c_owner_witness import mux_frames,validate_mux
        run_observed_cover()
        original=ROOT/'build/formal_i2c_native_read'
        record=json.loads((original/'read_cover_observed_diagnostic.json').read_text())['reachable']
        verify_record(original/'read_cover_observed',record)
        for name,digest in record['witnesses_sha256'].items():
            p=original/'read_cover_observed'/name
            decoded[name]=dict(wire=decode(snapshots(p)),mux=validate_mux(mux_frames(p)),memory=validate_native(native_frames(p)),vcd_sha256=digest)
        if len(decoded)!=1:raise ValueError('Missing complete native read witness')
        proofs['reachable']=record
    else:
        proofs['safety']=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=2400,require_induction=True)
        if stage in ['first_read_byte','read_pad_owners']:
            read=image['lanes']['L0']['k'][1]|1
            addresses={'read':read,'write':read&254,'nack':(read&254)^2} if stage=='first_read_byte' else {'read':read}
            prefixes=dict(read='cover(done && is_read',write='cover(done && want',nack='cover(done && !want')
            for name,address in addresses.items():
                source=out/('cover-'+name+'-source');cover_source(native,source,address,prefixes[name])
                proofs['cover_'+name]=run_checkpoint('proof.sby',source,'reachable',out/('cover_'+name),'PASS','smtbmc z3',timeout_seconds=2400)
                if len(proofs['cover_'+name]['witnesses_sha256'])!=1:raise ValueError('Missing single original endpoint witness')
        else:
            proofs['reachable']=run_checkpoint('proof.sby',native,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=2400)
            if len(proofs['reachable']['witnesses_sha256'])!=3:raise ValueError('Missing original cover endpoints')
        for name in CONTROLS[stage]:
            source=out/(name+'-source');control_source(native,source,stage,name,image)
            controls[name]=run_checkpoint('proof.sby',source,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=2400)
        if stage in ['first_read_byte','read_pad_owners']:
            sys.path.insert(0,str(ROOT/'scripts/ci'))
            from phase4_i2c_read_byte_witness import snapshots,decode
            from phase4_i2c_owner_witness import mux_frames,validate_mux
            for key,record in proofs.items():
                if not key.startswith('cover_'):continue
                for name,digest in record['witnesses_sha256'].items():
                    p=out/key/name;decoded[key+'/'+name]=dict(wire=decode(snapshots(p)),vcd_sha256=digest)
                    if stage=='read_pad_owners':decoded[key+'/'+name]['mux']=validate_mux(mux_frames(p))
    validate_decoded(stage,decoded)
    if before!={n:sha(ROOT/n) for n in before}:raise ValueError('Fresh cold-prefix inputs changed')
    (out/'result.json').write_text(json.dumps(dict(**inputs,proofs=proofs,mutation_controls=controls,
        decoded_covers=decoded,compiler_report=report,phase4_gate_complete=False,
        scope='Fresh original named conditional cold-prefix graph, original symbolic assumptions/oracles/covers/semantic controls, actual qualified hardware. Static configuration and documented peer schedules. Native cold-L1 reduction retained except finite native witness. No historical hardware PASS transfer, complete I2C, broader memory/recovery or L5b gate acceptance.'),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stage',choices=STAGES,required=True);p.add_argument('--prepare-only',action='store_true')
    a=p.parse_args();main(a.stage,a.prepare_only)
