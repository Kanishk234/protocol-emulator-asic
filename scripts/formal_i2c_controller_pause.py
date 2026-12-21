"""Prove native I2C read-bit safety under arbitrary legal clock pauses."""
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_controller_bit.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Controller-bit proof sources changed')
    base = ROOT / 'build/formal-i2c-controller-bit/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_controller_bit import main as prepare
        prepare()
    if snapshot_manifest(dump_config('proof.sby', base, 'safety'), base) != (
        receipt['proofs']['safety']['generated_inputs_sha256']
    ):
        raise ValueError('Controller-bit proof model changed')
    out = ROOT / 'build/formal-i2c-controller-pause'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    text = service.read_text()
    for before, after in (
        ('    (* anyconst *) reg [1:0] extra_low,extra_high;', '    (* anyseq *) reg advance;'),
        ('    reg [3:0] age=0,index=0;', '    reg [4:0] age=0;\n    reg [3:0] index=0;'),
        ('            age<=age+1;', "            if(age!=31) age<=age+1'b1;"),
        ('age==5+extra_low', 'age>=24 && advance'),
        ('age==5+extra_high', 'age>=12 && advance'),
    ):
        text = replace_once(text, before, after)
    service.write_text(text)
    cfg = native / 'proof.sby'
    text = replace_once(cfg.read_text(), 'proof: mode bmc\nproof: depth 190', 'proof: mode prove')
    text = replace_once(text, 'proof: smtbmc z3', 'proof: abc pdr')
    text = replace_once(text, 'cover: depth 190', 'cover: depth 380\ncover: skip 345')
    cfg.write_text(text)
    safety = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                            'PASS', 'abc pdr', timeout_seconds=240)
    witness = out / 'minimum-phase-witness'
    shutil.copytree(native, witness, dirs_exist_ok=True)
    service = witness / 'service.sv'
    service.write_text(replace_once(service.read_text(), '(* anyseq *) reg advance;',
                                    "wire advance=1'b1;"))
    cfg = witness / 'proof.sby'
    cfg.write_text(replace_once(cfg.read_text(), 'cover: skip 345', 'cover: skip 360'))
    reachable = run_checkpoint('proof.sby', witness, 'reachable', out / 'minimum-phase-cover',
                               'PASS', 'smtbmc z3', timeout_seconds=180)
    proofs = dict(safety=safety, reachable=reachable)
    if len(proofs['reachable']['cover_steps']) != 2:
        raise ValueError('Missing read/ACK or read/NACK endpoint')
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Controller pause proof inputs changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=proofs, phase4_gate_complete=False,
        scope='One native read byte and ninth-clock controller response. Fixed selection, '
              'ready TX command and drained RX producer. SCL lows are at least 25 clocks '
              'and highs at least 13, with independently unbounded pauses.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
