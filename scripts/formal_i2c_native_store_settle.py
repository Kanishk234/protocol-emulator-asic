"""Bound store drain before the next data token despite early or late delimiters."""

import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_native_store_retention import DRAINED
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_native_pending_store.json'
    proof = json.loads(parent.read_text())
    stamp = dict(proof['source_sha256'])
    retention = ROOT / 'scripts/formal_i2c_native_store_retention.py'
    for path in (parent, retention, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Pending-store prerequisites changed')
    base = ROOT / 'build/formal-i2c-native-pending-store-0/native'
    config = dump_config('proof.sby', base, 'safety')
    if snapshot_manifest(config, base) != proof['partitions'][0]['proofs']['safety']['generated_inputs_sha256']:
        raise ValueError('Pending-store snapshot changed')
    out = ROOT / 'build/formal-i2c-native-store-settle'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    lane = native / 'trw_lane.v'
    text = replace_once(lane.read_text(), 'output wire [1:0] formal_tag',
                        'output wire [1:0] formal_tag, output wire formal_store_drained')
    lane.write_text(replace_once(text, '\nendmodule', f'''
    assign formal_store_drained = {DRAINED};
endmodule'''))
    service = native / 'service.sv'
    text = replace_once(service.read_text(), '''    (* anyconst *) reg [3:0] delimiter_delay;
    (* anyconst *) reg [2:0] restart_gap;''', '''    (* anyconst *) reg [1:0] grant_phase;
    (* anyseq *) reg send_delimiter, send_start;
    wire store_drained;''')
    text = replace_once(text, '''        (phase==1 && age>=delimiter_delay) ||
        (phase==2 && age>=restart_gap) ||
        (phase==3 && age==64));''', '''        (phase==1 && age>=4 && send_delimiter) ||
        (phase==2 && send_start));''')
    text = replace_once(text, '        assume(delimiter_delay>=4);\n', '')
    start = text.index('            if(phase==3) begin')
    finish = text.index('    wire [1:0] release_mask', start)
    text = text[:start] + '''        end
        assert(!memory_valid[0]);
        if(total==64) begin
            assert(wrote && store_drained && !memory_en);
            assert(debug_regs[31:0]=={8'd0,next_byte,8'd0,next_pointer});
            assert(debug_state==0 || debug_state==1 || debug_state==4);
            cover(interrupted_busy && with_stop && phase==3);
            cover(interrupted_busy && !with_stop && phase==3);
            cover(phase==1);
        end
    end
''' + text[finish:]
    text = replace_once(text, ".my_slot(tnow[1:0]==0)", '.my_slot(tnow[1:0]==grant_phase)')
    text = replace_once(text, '    trw_lane memory_lane(',
                        '    trw_lane memory_lane(.formal_store_drained(store_drained),')
    service.write_text(text)
    cfg = native / 'proof.sby'
    cfg.write_text(cfg.read_text().replace('depth 123', 'depth 77'))
    proofs = {task: run_checkpoint('proof.sby', native, task, out / task,
                                   'PASS', engine, timeout_seconds=180)
              for task, engine in (('safety','abc bmc3'), ('reachable','smtbmc z3'))}
    if len(proofs['reachable']['cover_steps']) != 3:
        raise ValueError('Missing quiet or interrupted store witness')
    if any(sha(ROOT / key) != digest for key, digest in stamp.items()):
        raise ValueError('Store settle sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, status='PASS', proofs=proofs, depth=77, idle_predicate=DRAINED,
        phase4_gate_complete=False,
        scope='Arbitrary pointer, write byte and next cached byte, all four grant phases. '
              'No new DATA after the write. At most one STOP and one START at arbitrary '
              'clocks, starting five intervals after the write take. By 64 intervals after '
              'the take the write committed exactly once, the page-wrap cache is coherent, '
              'and no native SRAM routine, request or pending return remains.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
