#!/usr/bin/env python3
"""Prove the native first-ACK command consumption endpoint, before wire ACK."""
import argparse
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
    path = folder / 'service.sv'
    text = path.read_text()
    text = replace_once(text, "            if(phase==6 && age>=3) begin\n                assert(!target_low);\n                done<=1;\n            end", """            // End only after the real consumer has taken the command.
            // Nonmatching addresses instead end at the checked prefix decision.
            if(command_seen || (!want && prefix_done)) done<=1;
            if(prefix_done) assert(command_seen==want);
            if(command_seen) assert(port_last[4] && released[4]);""")
    text = replace_once(text, '    reg command_seen=0;', """    reg command_seen=0;
    reg first_command_ok=1;
    always @(posedge clk) if(running && command_take && !command_seen)
        if(heads[89:72]!={`TRW_TAG_DATA,16'd0}) first_command_ok<=0;""")
    start = text.index('        cover(done && wire_ok')
    stop = text.index('    end\n    // Keep real native behavior', start)
    text = text[:start] + """        cover(done && first_command_ok && observed_tx==30'h1000000 && command_seen && port_last[4] && released[4] && want && !address[0]);
        cover(done && first_command_ok && observed_tx==30'h1000000 && command_seen && port_last[4] && released[4] && want && address[0]);
        cover(done && !command_seen && !lane_valid[0] && !want);
""" + text[stop:]
    path.write_text(text)
    return image, report


def main(timeout_seconds=900):
    out = ROOT / 'build/formal_i2c_first_command'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'result.json').unlink(missing_ok=True)
    cache_path = ROOT / 'docs/reports/phase4_i2c_first_cached_reply.json'
    cache = json.loads(cache_path.read_text())
    prefix_path = ROOT / 'docs/reports/phase4_i2c_first_address.json'
    prefix = json.loads(prefix_path.read_text())
    for name, digest in prefix['source_sha256'].items():
        if sha(ROOT / name) != digest: raise ValueError('Changed first-address dependency: ' + name)
    names = set(cache['source_sha256']) | set(prefix['source_sha256']) | {
        'scripts/formal_i2c_first_command.py', 'scripts/formal_i2c_first_ack_composed.py',
        'scripts/formal_task_runtime.py', str(cache_path.relative_to(ROOT)), str(prefix_path.relative_to(ROOT)),
        'docs/reports/phase4_i2c_event_projection.json',
    }
    before = {name: sha(ROOT / name) for name in sorted(names)}
    folder = out / 'native'
    image, report = prepare(folder)
    cache_dependency(image, cache)
    projection_dependency(image, json.loads((ROOT / 'docs/reports/phase4_i2c_event_projection.json').read_text()))
    safety = run_task('proof.sby', folder, 'safety', out / 'safety', 'PASS', 'smtbmc z3',
        timeout_seconds=timeout_seconds, require_induction=True)
    if before != {name: sha(ROOT / name) for name in before}: raise ValueError('Changed proof inputs')
    reachable = run_task('proof.sby', folder, 'reachable', out / 'reachable', 'PASS', 'smtbmc z3',
        timeout_seconds=timeout_seconds)
    if len(reachable['witnesses_sha256']) != 3: raise ValueError('Missing first-command endpoints')
    controls = {}
    for name in ['blocked_tx', 'wrong_command', 'missing_release']:
        fault = out / (name + '-source')
        shutil.copytree(folder, fault, dirs_exist_ok=True)
        path = fault / 'service.sv'
        text = path.read_text()
        if name == 'blocked_tx':
            text = replace_once(text, '.tx_avail(available[4])', ".tx_avail(1'b0)")
        elif name == 'wrong_command':
            text = replace_once(text, '.tx_data(heads[87:72])', ".tx_data(heads[87:72] ^ 16'd1)")
        else:
            text = replace_once(text, '.take({3\'d0,guard_take,command_take,memory_take,lane_take})',
                ".take({3'd0,guard_take,1'b0,memory_take,lane_take})")
        path.write_text(text)
        path = fault / 'proof.sby'
        config = path.read_text().replace('proof: mode prove\nproof: depth 32', 'proof: mode bmc\nproof: depth 160')
        config = replace_once(config, 'proof: read -formal -sv -I.',
            'proof: read -formal -sv -DTRW_FIRST_ADDRESS_WITNESS -I.')
        path.write_text(config)
        controls[name] = run_task('proof.sby', fault, 'safety', out / name, 'FAIL', 'smtbmc z3',
            timeout_seconds=timeout_seconds)
    if before != {name: sha(ROOT / name) for name in before}: raise ValueError('Changed proof inputs')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=before, compiled_image_sha256=compiled_image_hash(image),
        proofs=dict(safety=safety, reachable=reachable), mutation_controls=controls,
        safety_kind='unbounded k-induction', compiler_report=report,
        scope='Raw sampled START/address through synchronizers, native U0 RX/TX, compiled L0, full fabric and guard to actual first ACK DATA0 consumption and producer release. Static owners/configuration, START hold >=40 clocks, data high/low >=4; final address high >=13. Proved cold-L1 interface reduction; direct guard feedback, no full pad-owner mux. Stops before ACK wire transmission, cold cached read consumption, later SRAM, repeated transactions or recovery. Not complete L5b.',
        phase4_gate_complete=False), indent=2)+'\n')
    print('First-command safety, covers and semantic controls passed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--timeout-seconds', type=int, default=900)
    args = parser.parse_args()
    if args.timeout_seconds <= 0: parser.error('Runtime budget must be positive')
    main(args.timeout_seconds)
