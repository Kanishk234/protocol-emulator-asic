"""Prove the first native I2C data byte with a variable command arrival."""
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_controller_read_setup.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read setup sources changed')
    base = ROOT / 'build/formal-i2c-controller-read-setup/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_controller_read_setup import main as prepare
        prepare()
    if snapshot_manifest(dump_config('proof.sby', base, 'safety'), base) != (
        receipt['proof']['generated_inputs_sha256']
    ):
        raise ValueError('Read setup proof model changed')
    out = ROOT / 'build/formal-i2c-read-command-slack'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    text = replace_once(service.read_text(), '    wire offered=running && phase==1 && !sent;', """
    (* anyconst *) reg [2:0] command_delay;
    wire offered=running && !sent &&
                 ((phase==1 && age>={2'd0,command_delay}) ||
                  (phase==2 && index==0 && {1'b0,age}+6'd6>={3'd0,command_delay}));""")
    service.write_text(text)
    safety = run_checkpoint('proof.sby', native, 'safety', out / 'safety', 'PASS', 'abc pdr',
                            timeout_seconds=240)
    witness = out / 'witness'
    shutil.copytree(native, witness, dirs_exist_ok=True)
    service = witness / 'service.sv'
    text = replace_once(service.read_text(), '(* anyseq *) reg advance;', "wire advance=1'b1;")
    service.write_text(replace_once(text, '(* anyconst *) reg [2:0] command_delay;',
                                    "localparam [2:0] command_delay=7;"))
    config = witness / 'proof.sby'
    config.write_text(replace_once(config.read_text(), 'cover: skip 345', 'cover: skip 360'))
    reachable = run_checkpoint('proof.sby', witness, 'reachable', out / 'reachable',
                               'PASS', 'smtbmc z3', timeout_seconds=120)
    if len(reachable['cover_steps']) != 2:
        raise ValueError('Missing latest command ACK/NACK witnesses')
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read command sources changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proofs=dict(safety=safety, reachable=reachable),
        phase4_gate_complete=False,
        scope='Native single-byte read and response with five-clock sampled SDA setup. '
              'The command is offered zero through seven clocks after START, '
              'including one clock after the first falling edge.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
