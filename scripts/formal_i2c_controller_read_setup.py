"""Prove sampled read data is stable before the controller's rising edge."""
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parent = ROOT / 'docs/reports/phase4_i2c_controller_pause.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Controller pause proof sources changed')
    base = ROOT / 'build/formal-i2c-controller-pause/native'
    if not (base / 'service.sv').exists():
        from formal_i2c_controller_pause import main as prepare
        prepare()
    if snapshot_manifest(dump_config('proof.sby', base, 'safety'), base) != (
        receipt['proofs']['safety']['generated_inputs_sha256']
    ):
        raise ValueError('Controller pause proof model changed')
    out = ROOT / 'build/formal-i2c-controller-read-setup'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    text = replace_once(service.read_text(), '    reg previous_seq=0;', '''
    reg [4:0] previous_sda=0;
    always @(posedge clk) begin
        previous_sda<={previous_sda[3:0],raw_sda};
        if(running && phase==3 && age==0 && index<8) begin
            assert(previous_sda=={5{payload[7-index]}});
            assert(raw_sda==payload[7-index]);
        end
    end
    reg previous_seq=0;''')
    service.write_text(text)
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety', 'PASS', 'abc pdr',
                           timeout_seconds=240)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Read setup proof inputs changed')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, phase4_gate_complete=False,
        scope='Five sampled core clocks of SDA setup on each of eight read-data bits. '
              'Uses the native single-byte controller-pause scope and its existing '
              'ACK/NACK endpoint witnesses. Command arrival remains a premise.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
