"""Check that the bounded wire assertion catches an ACK lost at the pad."""

import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_write_wire_37_13.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Write proof dependencies changed')
    base = ROOT / 'build/formal-i2c-write-wire-37-13/btor-trial'
    inputs = snapshot_manifest(dump_config('btor.sby', base, 'safety'), base)
    if inputs != receipt['proof']['generated_inputs_sha256']:
        raise ValueError('Write model differs from the accepted proof')
    out = ROOT / 'build/formal-i2c-write-wire-fault'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())
    cfg = (base / 'btor.sby').read_text()
    (native / 'proof.sby').write_text(replace_once(cfg, 'proof: depth 1570', 'proof: depth 600'))
    service = native / 'service.sv'
    service.write_text(replace_once(service.read_text(), '    wire target_low=mux_oe[8] && !mux_out[8];',
                                   '    wire target_low=phase!=5 && mux_oe[8] && !mux_out[8];'))
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'FAIL', 'btor btormc', timeout_seconds=420)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Write proof dependencies changed during run')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, phase4_gate_complete=False,
        scope='Deliberately suppress observed SDA low on the first address ACK '
              'high phase. The unmodified native design and 1 MHz stimulus '
              'remain in the model. Expected assertion failure with a witness.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
