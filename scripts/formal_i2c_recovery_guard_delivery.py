"""Check delimiter readiness on native bounded partial-byte recovery paths."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


MONITOR = """
    reg [4:0] since_guard=31, required_gap=0;
    reg loaded=0, release_due=0, ready_at_load=0;
    always @(posedge clk) if(active) begin
        if (guard_take) begin
            since_guard<=1;
            required_gap<=heads[105:90]==16'h3009 ? 20 : 6;
        end else if (since_guard!=31) since_guard<=since_guard+1'b1;
        loaded<=lane_load[1];
        release_due<=loaded && lane_token[35:34]==2'd1;
        if (lane_load[1])
            ready_at_load<=(!lane_valid[1] || released[5]) &&
                           !guard_state[5] && guard_state[2:0]==0 &&
                           since_guard>=required_gap;
        if (loaded && lane_token[35:34]==2'd1) begin
            assert(ready_at_load);
            assert(guard_take && memory_take[1]);
            assert(heads[107:90]==lane_token[35:18] && heads[71:54]==lane_token[35:18]);
        end
        if (release_due) assert(released[5]);
    end
"""


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_recovery_min_start.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Recovery guard inputs changed')
    out = ROOT / 'build/formal-i2c-recovery-guard-delivery-focused'

    def prove(kind):
        base = ROOT / f'build/formal-i2c-recovery-min-start-{kind}/native'
        config = dump_config('proof.sby', base, 'safety')
        if snapshot_manifest(config, base) != receipt['proofs'][kind]['generated_inputs_sha256']:
            raise ValueError(f'{kind} recovery model changed')
        native = out / kind / 'native'
        shutil.copytree(base, native, dirs_exist_ok=True)
        service = native / 'service.sv'
        text = service.read_text()
        body, end = text.rsplit('endmodule', 1)
        # The parent receipt already proves these properties. Remove only
        # their proof outputs to shrink this run's cone of influence.
        body, count = re.subn(r'\bassert\s*\(.*?\)\s*;', 'begin end', body, flags=re.S)
        if count == 0 or re.search(r'\bassert\s*\(', body):
            raise ValueError('Unexpected parent assertion syntax')
        service.write_text(body + MONITOR + 'endmodule' + end)
        return run_checkpoint('proof.sby', native, 'safety', out / kind / 'safety',
                              'PASS', 'abc bmc3', timeout_seconds=900)

    kinds = ('stop', 'restart')
    with ThreadPoolExecutor(max_workers=2) as pool:
        proofs = dict(zip(kinds, pool.map(prove, kinds)))
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Recovery guard sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=proofs, phase4_gate_complete=False,
        scope='Bounded seven-bit STOP/restart recovery with the minimum Fm+ START hold. '
              'Both guard subscribers are checked on every delimiter in those schedules.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
