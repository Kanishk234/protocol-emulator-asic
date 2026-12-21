"""Generalize native full-profile recovery to variable prefixes and addresses."""

import argparse
import json
from pathlib import Path
import re

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest
from formal_i2c_wire_btor import PROFILES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('delimiter', choices=('stop', 'restart'))
    parser.add_argument('profile', choices=PROFILES)
    parser.add_argument('--prefix', required=True, type=int, choices=range(1, 8))
    args = parser.parse_args()
    variant = f'{args.delimiter}-{args.profile}'
    parent = ROOT / f'docs/reports/phase4_i2c_recovery_wire_{variant.replace("-", "_")}.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Recovery inputs changed')

    base = ROOT / f'build/formal-i2c-recovery-wire-{variant}/btor-trial'
    config = dump_config('btor.sby', base, 'safety')
    inputs = snapshot_manifest(config, base)
    if inputs != receipt['proof']['generated_inputs_sha256']:
        raise ValueError('Recovery model differs from the accepted receipt')
    out = ROOT / f'build/formal-i2c-recovery-symbolic-{variant}-{args.prefix}'
    native = out / 'native'
    native.mkdir(parents=True, exist_ok=True)
    for name in inputs:
        (native / name).write_bytes((base / name).read_bytes())
    (native / 'proof.sby').write_bytes((base / 'btor.sby').read_bytes())
    service = native / 'service.sv'
    text = replace_once(service.read_text(), "wire [2:0] prefix_length=3'd7;",
                        f"wire [2:0] prefix_length=3'd{args.prefix};")
    text = replace_once(text, '(* anyconst *) reg unmatched;',
                        'wire unmatched=address[7:1]!=7\'h50;')
    text = replace_once(text, "wire [7:0] address=unmatched ? 8'ha2 : 8'ha0;",
                        '(* anyconst *) reg [7:0] address;')
    low, high = map(int, PROFILES[args.profile].split('-'))
    # After STOP, hold the bus free for a full low-phase duration. For all
    # three declared schedules this spans the minimum bus-free interval.
    text = replace_once(text, "wire [6:0] limit=phase==1", f"wire [6:0] limit="
                        f"phase==4 && !repeated_start ? 7'd{low-1} : phase==1")
    [old_deadline] = map(int, re.findall(r'if\(tnow==(\d+)\) assert\(phase==10', text))
    deadline = old_deadline - (7-args.prefix)*(low+high) + (low-high)
    text = replace_once(text, f'if(tnow=={old_deadline})', f'if(tnow=={deadline})')
    path = native / 'proof.sby'
    path.write_text(replace_once(path.read_text(), f'proof: depth {old_deadline+16}',
                                 f'proof: depth {deadline+16}'))
    service.write_text(text)
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'btor btormc', timeout_seconds=1500)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Recovery inputs changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, delimiter=args.delimiter,
        profile=args.profile, prefix_bits=args.prefix, phase4_gate_complete=False,
        scope='Native full-profile guarded address recovery with symbolic prefix '
              'data and any subsequent address/direction byte. Data-bit '
              'cadence and delimiter hold times are fixed to the selected profile.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
