"""Check the guard and both multicast subscribers on a native write/readback."""

import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_i2c_recovery_guard_delivery import MONITOR
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_readback_wire_37_13.json'
    prior = json.loads(parent.read_text())
    stamp = dict(prior['source_sha256'])
    for path in (parent, Path(__file__).resolve(),
                 ROOT / 'scripts/formal_i2c_recovery_guard_delivery.py'):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native guard inputs changed')

    base = ROOT / 'build/formal-i2c-readback-wire-37-13/native'
    cfg = dump_config('proof.sby', base, 'safety')
    inputs = snapshot_manifest(cfg, base)
    if inputs != prior['proof']['generated_inputs_sha256']:
        raise ValueError('Readback fixture changed')
    out = ROOT / 'build/formal-i2c-readback-guard-delivery'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())
    (native / 'proof.sby').write_bytes((base / 'proof.sby').read_bytes())
    monitor = MONITOR + '''
    reg [2:0] publications_checked=0;
    reg [2:0] releases_checked=0;
    always @(posedge clk) if(active) begin
        if(loaded && lane_token[35:34]==2'd1) begin
            assert(publications_checked<5);
            publications_checked<=publications_checked+1'b1;
        end
        if(release_due) begin
            assert(releases_checked<5);
            releases_checked<=releases_checked+1'b1;
        end
        if(tnow==3610)
            assert(publications_checked==5 && releases_checked==5);
    end
'''
    service = native / 'service.sv'
    service.write_text(replace_once(service.read_text(), '\nendmodule',
                                     monitor+'\nendmodule'))
    config = native / 'proof.sby'
    config.write_text(replace_once(config.read_text(), 'proof: btor btormc',
                                   'proof: btor btormc --checkall'))
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc --checkall', timeout_seconds=1800)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Native guard inputs changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, profile='fast-plus',
        phase4_gate_complete=False,
        scope='Native one-byte write/readback with arbitrary data at the 37/13 wire '
              'schedule. Checks producer readiness, both multicast subscriber takes, '
              'and release for all five delimiter publications.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
