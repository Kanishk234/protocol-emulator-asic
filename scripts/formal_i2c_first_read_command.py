#!/usr/bin/env python3
"""Prove cold cached read reply through real L0/fabric/native TX admission."""
import json
import shutil
from formal_channels import ROOT, sha
from formal_task_runtime import run_task
from formal_i2c_first_ack_composed import prepare as composed, cache_dependency
from formal_i2c_first_address import projection_dependency
from formal_i2c_prefix_composition import replace_once
from tripc.response import compiled_image_hash


def prepare(folder):
    image, report = composed(folder)
    path = folder / 'service.sv'; text = path.read_text()
    text = replace_once(text, "            if(phase==6 && age>=3) begin\n                assert(!target_low);\n                done<=1;\n            end", """            if((want && (address[0] ? second_command_seen : command_seen)) || (!want && prefix_done)) done<=1;
            if(second_command_seen) begin
                assert(first_cache_consumed && port_last[4]==0 && released[4]);
                assert(lane_token[17:0]=={`TRW_TAG_DATA,16'h70ff});
            end""")
    anchor = '        if(prefix_done) assert(start_age==31 && guard_age==20);'
    text = replace_once(text, anchor, anchor + """
        // Native producer valid is sticky once its first load commits.
        // The read token can be in EXEC in the clock after its input take.
        if(first_cache_consumed) assert(lane_valid[0] || lane_load[0]);
        // Preserve proved command progress across the final address high
        // phase. These are inductive assertions, never environment premises.
        if(want && ((phase==3 && bit_index==7 && age>=10) || phase>=4))
            assert(memory_stage==2);
        if(want && address[0] && ((phase==3 && bit_index==7 && age>=11) || phase>=4))
            assert(first_reply_published);
        if(want && address[0] && ((phase==4 && age>=1) || phase>=5))
            assert(first_cache_consumed);
""")
    text = replace_once(text, '    reg command_seen=0;', """    reg command_seen=0;
    reg commands_ok=1;
    always @(posedge clk) if(running && command_take)
        if(heads[89:72]!={`TRW_TAG_DATA,(command_seen ? 16'h70ff : 16'h0000)}) commands_ok<=0;""")
    start = text.index('        cover(done && wire_ok'); stop = text.index('    end\n    // Keep real native behavior', start)
    text = text[:start] + """        cover(done && commands_ok && want && !address[0] && command_seen && released[4]);
        cover(done && commands_ok && observed_tx==30'h28700ff1 && lane_token[17:0]=={`TRW_TAG_DATA,16'h70ff} && want && address[0] && second_command_seen && first_cache_consumed && released[4]);
        cover(done && !want && prefix_done && !command_seen);
""" + text[stop:]
    path.write_text(text)
    return image, report


def main():
    out = ROOT / 'build/formal_i2c_first_read_command'; out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True); (out / 'safety_diagnostic.json').unlink(missing_ok=True)
    cached = json.loads((ROOT / 'docs/reports/phase4_i2c_first_cached_reply.json').read_text())
    prefix = json.loads((ROOT / 'docs/reports/phase4_i2c_first_address.json').read_text())
    for name, digest in prefix['source_sha256'].items():
        if sha(ROOT / name) != digest: raise ValueError('Changed prefix dependency: '+name)
    names = set(cached['source_sha256']) | set(prefix['source_sha256']) | {'scripts/formal_i2c_first_read_command.py',
        'scripts/formal_i2c_first_ack_composed.py', 'scripts/formal_task_runtime.py',
        'docs/reports/phase4_i2c_first_cached_reply.json', 'docs/reports/phase4_i2c_event_projection.json',
        'docs/reports/phase4_i2c_first_address.json'}
    before = {name: sha(ROOT / name) for name in sorted(names)}
    folder = out / 'native'; image, report = prepare(folder)
    cache_dependency(image, cached)
    projection_dependency(image, json.loads((ROOT / 'docs/reports/phase4_i2c_event_projection.json').read_text()))
    safety = run_task('proof.sby', folder, 'safety', out / 'safety', 'PASS', 'smtbmc z3', timeout_seconds=900, require_induction=True)
    if before != {name: sha(ROOT / name) for name in before}: raise ValueError('Changed inputs')
    reachable = run_task('proof.sby', folder, 'reachable', out / 'reachable', 'PASS', 'smtbmc z3', timeout_seconds=900)
    if len(reachable['witnesses_sha256']) != 3: raise ValueError('Missing endpoints')
    controls = {}
    for name in ['blocked_reply', 'wrong_forward', 'missing_read_release']:
        fault = out / (name+'-source'); shutil.copytree(folder, fault, dirs_exist_ok=True)
        if name == 'wrong_forward':
            path = fault / 'trw_alu.v'
            path.write_text(replace_once(path.read_text(), '`TRW_OP_OR:    d = a | b;', "`TRW_OP_OR:    d = (a | b) ^ 16'd1;"))
        else:
            path = fault / 'service.sv'; text = path.read_text()
            if name == 'blocked_reply':
                text = replace_once(text, 'wire memory_request=first_reply ||', "wire memory_request=1'b0 && first_reply ||")
            else:
                text = replace_once(text, ".take({3'd0,guard_take,command_take,memory_take,lane_take})", ".take({3'd0,guard_take,(command_take && !command_seen),memory_take,lane_take})")
            path.write_text(text)
        path = fault / 'proof.sby'
        config = path.read_text().replace('proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 160')
        config = replace_once(config, 'proof: read -formal -sv -I.', 'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        path.write_text(config)
        controls[name] = run_task('proof.sby', fault, 'safety', out / name, 'FAIL', 'smtbmc z3', timeout_seconds=900)
    if before != {name: sha(ROOT / name) for name in before}: raise ValueError('Changed inputs')
    (out / 'result.json').write_text(json.dumps(dict(source_sha256=before,
        compiled_image_sha256=compiled_image_hash(image), proofs=dict(safety=safety,reachable=reachable),
        mutation_controls=controls, safety_kind='unbounded k-induction', compiler_report=report,
        scope='Raw START/address through native U0 RX, compiled L0/full fabric/guard, proved cold L1 response boundary and native U0 TX admission. Initial cached FF becomes DATA70FF, consumed and producer released before ACK high. Static configuration, START hold >=40, data high/low >=4, final address high >=13 clocks; arbitrary pauses. Later boundary outputs unrestricted. Direct guard feedback, no full owner mux. Stops before eight-bit read transmission, later SRAM/transactions/recovery. Not complete L5b.',
        phase4_gate_complete=False),indent=2)+'\n')
    print('Cold read command safety, covers and semantic controls passed',flush=True)


if __name__ == '__main__': main()
