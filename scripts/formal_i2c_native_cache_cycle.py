"""Check the repeated native L1 read step from an idle coherent M_WAIT."""

import argparse
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('offset', type=int, choices=range(4))
    args = parser.parse_args()
    parent = ROOT / 'docs/reports/phase4_i2c_native_cache_address.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Native cache prerequisites changed')
    part = next(p for p in prior['partitions'] if p['offset'] == args.offset)
    base = ROOT / f'build/formal-i2c-native-cache-address-{args.offset}/native'
    if not (base / 'service.sv').exists():
        raise ValueError('Run the corresponding cache address partition first')
    config = dump_config('proof.sby', base, 'safety')
    if snapshot_manifest(config, base) != part['proofs']['safety']['generated_inputs_sha256']:
        raise ValueError('Native cache address model changed')
    out = ROOT / f'build/formal-i2c-native-cache-cycle-{args.offset}'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    lane = native / 'trw_lane.v'
    text = replace_once(lane.read_text(), 'output wire formal_idle_wait',
                        'output wire formal_idle_wait, input wire formal_prior_valid,'
                        ' input wire formal_prior_seq')
    text = replace_once(text, "out_valid <= 2'd0;",
                        "out_valid <= {1'b0,formal_prior_valid};")
    text = replace_once(text, "out_seq   <= 2'd0;",
                        "out_seq   <= {1'b0,formal_prior_seq};")
    lane.write_text(text)
    service = native / 'service.sv'
    text = replace_once(service.read_text(),
                        'wire pending=age==delimiter || age==direction || age==control;',
                        'wire pending=age==direction || age==control;')
    text = replace_once(text, '''wire [17:0] token=age==delimiter ? {`TRW_TAG_CTRL,16'h3009} :
                      age==direction ? {`TRW_TAG_DATA,16'd1} :''',
                        '''wire [17:0] token=age==direction ? {`TRW_TAG_DATA,16'd0} :''')
    text = replace_once(text, ".host_we(boot>=4 && boot<=7),.host_sel(boot-4'd4),",
                        ".host_we(boot>=4 && boot<=8),.host_sel(boot-4'd4),")
    text = replace_once(text, ".host_wdata(boot==4 ? {8'd0,initial_pointer} :",
                        ".host_wdata(boot==8 ? 16'd7 : boot==4 ? {8'd0,initial_pointer} :")
    text = replace_once(text, '    trw_lane memory_lane(',
                        '''    (* anyconst *) reg initial_valid, initial_seq;
    trw_lane memory_lane(.formal_prior_valid(initial_valid),.formal_prior_seq(initial_seq),''')
    text = replace_once(text, 'assert(memory_seq[0]==nack);',
                        'assert(memory_seq[0]==(initial_seq ^ nack));')
    text = replace_once(text, '        if(pending) assert(memory_take==2\'b10);',
                        '''        if(pending) assert(memory_take==2'b10);
        if(age==direction) begin
            assert(idle_wait && (!memory_valid[0] || release_mask[0]));
            assert(debug_regs[31:0]=={8'd0,current_byte,8'd0,initial_pointer});
        end''')
    service.write_text(text)
    proofs = {task: run_checkpoint('proof.sby', native, task, out / task,
                                   'PASS', 'smtbmc z3', timeout_seconds=240)
              for task in ('safety', 'reachable')}
    if len(proofs['reachable']['cover_steps']) != 3:
        raise ValueError('Missing repeated-read ACK/NACK/wrap covers')
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Native cache sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', offset=args.offset,
        proofs=proofs, depth=55, phase4_gate_complete=False,
        scope='Induction step for the compiled L1 data path. From coherent, idle M_WAIT '
              'and reusable output with arbitrary retained validity and sequence, an ACK consumes the current cached byte and publishes it '
              'within two clocks. Exactly one SRAM LD fills the wrapped successor cache '
              'and returns to idle M_WAIT by clock 32, while first-reply occupancy may last '
              'through clock 10. The next ACK/NACK exercises re-entry and exit. One grant '
              'offset per partition. Pin pacing and producer release remain separate.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
