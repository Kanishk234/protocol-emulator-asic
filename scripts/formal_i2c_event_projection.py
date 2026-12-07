#!/usr/bin/env python3
"""Prove EVENT timestamp projection is invisible to exact compiled target L0."""
import json
import shutil
import sys
from formal_channels import ROOT, run, sha
from formal_i2c_prefix_composition import configuration, image_files, replace_once

sys.path.insert(0, str(ROOT/'tools'))
from tripc.compiler import compile_file
from tripc.response import compiled_image_hash

RTL=['trw_lane.v','trw_alu.v','trw_defs.vh','trw_assert.vh']


def prepare(folder):
    folder.mkdir(parents=True,exist_ok=True)
    image, _=compile_file(ROOT/'programs/i2c_target_eeprom_guard.trw')
    hex_files=image_files(folder,image['lanes']['L0'])
    for name in RTL:
        shutil.copyfile(ROOT/'src'/name,folder/name)
    shutil.copyfile(ROOT/'formal/props/i2c_event_projection.sv',folder/'service.sv')
    (folder/'proof.sby').write_text(configuration('i2c_event_projection',RTL,hex_files,32))
    return image


def main():
    out=ROOT/'build/formal_i2c_event_projection'
    out.mkdir(parents=True,exist_ok=True)
    (out/'result.json').unlink(missing_ok=True)
    inputs=['src/'+p for p in RTL]+['formal/props/i2c_event_projection.sv',
        'scripts/formal_i2c_event_projection.py','scripts/formal_channels.py',
        'scripts/formal_i2c_prefix_composition.py','programs/i2c_target_eeprom_guard.trw',
        'tools/tripwire_spec.py','spec/tripwire.yaml']
    for package in ['tripc','tripsim']:
        inputs+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    before={p:sha(ROOT/p) for p in inputs}
    folder=out/'native'
    image=prepare(folder)
    proofs={task:run('proof.sby',folder,task,out/task,'PASS',engine)
            for task,engine in [('safety','abc pdr'),('reachable','smtbmc z3')]}
    controls={}
    for name,old,new in [
        ('lose_polarity','original_heads[15],15\'d0',"1'b0,15'd0"),
        ('erase_data',': original_heads[17:0]',": {original_heads[17:16],16'd0}")]:
        fault=out/(name+'-source')
        prepare(fault)
        path=fault/'service.sv'
        path.write_text(replace_once(path.read_text(),old,new))
        path=fault/'proof.sby'
        path.write_text(path.read_text().replace('proof: mode prove','proof: mode bmc\nproof: depth 32')
                        .replace('proof: abc pdr','proof: smtbmc z3'))
        controls[name]=run('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3')
    if before!={p:sha(ROOT/p) for p in inputs}:
        raise ValueError('Projection sources changed')
    receipt=dict(source_sha256=before,compiled_image_sha256=compiled_image_hash(image),
        proofs=proofs,mutation_controls=controls,
        scope='Relational native compiled L0 proof from reset/compiled initialization: '
        'zeroing only I0 EVENT timestamp bits14:0 preserves consumer takes, output '
        'valid/sequence/load/tokens, registers/state/flags/PEND and memory requests. '
        'Input heads/availability, time, SRAM responses and RUN pauses are arbitrary '
        'and corresponding. Shared output release is monotone until sequence changes, '
        'as in a static native blocking fabric; reconfiguration/reset during service '
        'is outside that premise. DATA/CTRL/ERR and EVENT polarity remain '
        'unchanged. Does not prove raw RX framing, guard timing, ACK delivery or L5b.',
        phase4_gate_complete=False)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n')


if __name__=='__main__':
    main()
