#!/usr/bin/env python3
"""Compose native first ACK wire setup/hold/release with the cold read boundary."""
import json
import shutil
from formal_channels import ROOT, sha
from formal_task_runtime import run_task
from formal_i2c_first_read_command import prepare as read_command
from formal_i2c_first_ack_composed import cache_dependency
from formal_i2c_first_address import projection_dependency
from formal_i2c_prefix_composition import replace_once
from tripc.response import compiled_image_hash


def prepare(folder):
    image, report = read_command(folder)
    path = folder / 'service.sv'; text = path.read_text()
    text = replace_once(text, '            if((want && (address[0] ? second_command_seen : command_seen)) || (!want && prefix_done)) done<=1;',
        '''            if(phase==6 && age>=3) begin
                assert(!target_low);
                done<=1;
            end''')
    text = replace_once(text, '        if(second_command_seen) assert(want && address[0] && command_seen && first_cache_consumed);',
        """        if(second_command_seen) begin
            assert(want && address[0] && command_seen && first_cache_consumed);
            // A linked receiver cannot accept the queued word until the
            // synchronized first ACK falling edge has started the ACK bit.
            assert(phase>=4 && (phase!=4 || age>=3));
        end""")
    start = text.index('        cover(done && commands_ok'); stop = text.index('    end\n    // Keep real native behavior', start)
    text = text[:start] + '''        cover(done && commands_ok && wire_ok && wire_count==9 && wire_address==address && wire_ack==!want && command_seen==want && want && !address[0]);
        cover(done && commands_ok && wire_ok && wire_count==9 && wire_address==address && wire_ack==!want && second_command_seen && first_cache_consumed && want && address[0]);
        cover(done && commands_ok && wire_ok && wire_count==9 && wire_address==address && wire_ack==!want && !command_seen && !want);
''' + text[stop:]
    path.write_text(text); return image, report


def main():
    out = ROOT / 'build/formal_i2c_first_ack_release'; out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    cached = json.loads((ROOT / 'docs/reports/phase4_i2c_first_cached_reply.json').read_text())
    prefix = json.loads((ROOT / 'docs/reports/phase4_i2c_first_address.json').read_text())
    for name, digest in prefix['source_sha256'].items():
        if sha(ROOT/name) != digest: raise ValueError('Changed prefix dependency: '+name)
    names = set(cached['source_sha256']) | set(prefix['source_sha256']) | {
        'scripts/formal_i2c_first_ack_release.py','scripts/formal_i2c_first_read_command.py',
        'scripts/formal_i2c_first_ack_composed.py','scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_first_cached_reply.json','docs/reports/phase4_i2c_first_address.json',
        'docs/reports/phase4_i2c_event_projection.json'}
    before = {name: sha(ROOT/name) for name in sorted(names)}
    folder = out / 'native'; image, report = prepare(folder)
    cache_dependency(image,cached)
    projection_dependency(image,json.loads((ROOT/'docs/reports/phase4_i2c_event_projection.json').read_text()))
    safety=run_task('proof.sby',folder,'safety',out/'safety','PASS','smtbmc z3',timeout_seconds=900,require_induction=True)
    reachable=run_task('proof.sby',folder,'reachable',out/'reachable','PASS','smtbmc z3',timeout_seconds=900)
    if len(reachable['witnesses_sha256'])!=3:raise ValueError('Missing native wire endpoints')
    controls={}
    mutations={
        'suppress_ack':('trw_pin_tx.v','wire        bit_o = sreg[bi];',"wire        bit_o = 1'b1;"),
        'publish_own_ack':('trw_pin_rx.v','wire emit  = done && (!taint || rx_echo);','wire emit  = done;'),
        'wrong_forward':('trw_alu.v','`TRW_OP_OR:    d = a | b;',"`TRW_OP_OR:    d = (a | b) ^ 16'd1;"),
    }
    for name,(source,old,new) in mutations.items():
        fault=out/(name+'-source');shutil.copytree(folder,fault,dirs_exist_ok=True)
        path=fault/source;path.write_text(replace_once(path.read_text(),old,new))
        path=fault/'proof.sby'
        config=path.read_text().replace('proof: mode prove\nproof: depth 32','proof: mode bmc\nproof: depth 160')
        config=replace_once(config,'proof: read -formal -sv -I.','proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        path.write_text(config)
        controls[name]=run_task('proof.sby',fault,'safety',out/name,'FAIL','smtbmc z3',timeout_seconds=900)
    if before!={name:sha(ROOT/name) for name in before}:raise ValueError('Changed proof inputs')
    (out/'result.json').write_text(json.dumps(dict(source_sha256=before,
        compiled_image_sha256=compiled_image_hash(image),proofs=dict(safety=safety,reachable=reachable),
        mutation_controls=controls,safety_kind='unbounded k-induction',compiler_report=report,
        scope='Raw START/address through native synchronized U0 RX/TX, compiled L0/full fabric/native guard, proved cold L1 response boundary, actual ACK command take/release and first wire ACK setup/hold/release. Matching read also queues DATA70FF; own ACK is not republished. Static configuration, START hold >=40 clocks, high/low >=4, final address high >=13; arbitrary pauses. Later boundary outputs unrestricted; direct guard feedback, no full owner mux. Ends after ninth-clock fall/release, before read-byte completion, later SRAM/repeated transactions/recovery. Conditional prefix theorem, not whole I2C/L5b.',
        phase4_gate_complete=False),indent=2)+'\n')


if __name__=='__main__':main()
