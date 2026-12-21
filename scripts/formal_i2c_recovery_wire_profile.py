"""Prove guarded address recovery and ACK timing at a full wire profile."""

import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('delimiter', choices=('stop', 'restart'))
    parser.add_argument('profile', choices=('fast', 'fast-plus', 'fast-plus-even'))
    args = parser.parse_args()
    low, high, setup = {
        'fast': (65, 60, 5),
        'fast-plus': (37, 13, 3),
        'fast-plus-even': (25, 25, 3),
    }[args.profile]
    parent = ROOT / 'docs/reports/phase4_i2c_recovery_min_start.json'
    receipt = json.loads(parent.read_text())
    stamp = dict(receipt['source_sha256'])
    for path in (parent, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Recovery sources changed')

    base = ROOT / f'build/formal-i2c-recovery-min-start-{args.delimiter}/native'
    cfg = dump_config('proof.sby', base, 'safety')
    if snapshot_manifest(cfg, base) != receipt['proofs'][args.delimiter]['generated_inputs_sha256']:
        raise ValueError('Recovery model changed')
    out = ROOT / f'build/formal-i2c-recovery-wire-{args.delimiter}-{args.profile}'
    native = out / 'native'
    shutil.copytree(base, native, dirs_exist_ok=True)
    service = native / 'service.sv'
    text = service.read_text()
    text = replace_once(text, 'reg [5:0] age=0;', 'reg [6:0] age=0;')
    start = text.index('    wire [5:0] limit=')
    end = text.index(';', start)
    text = text[:start] + f"""    wire [6:0] limit=phase==1 || phase==5 || phase==4 ? 7'd{high-1} :
        raw_scl ? 7'd{high-1} : 7'd{low-1}""" + text[end:]
    # Keep the native design and protocol stimulus. Replace the synthetic
    # schedule's assertions with checks at the real wire sampling edges.
    text = re.sub(r'\bassert\s*\(.*?\)\s*;', 'begin end', text, flags=re.S)
    text = re.sub(r'\bbegin end([a-zA-Z_])', r'begin end \1', text)
    deadline = 20 + 17 * (low + high) + 4 * high
    monitor = f"""
    reg previous_raw_scl=1;
    reg previous_raw_sda=1;
    reg previous_master_sda=1;
    always @(posedge clk) begin
        previous_raw_scl<=raw_scl;
        previous_raw_sda<=raw_sda;
        previous_master_sda<=master_sda;
        if(active) begin
            assert(!rx_overrun && !rx_late && !guard_late);
            if(phase<=7) assert(raw_sda==master_sda && !target_oe);
            if((phase==8 && age>=7'd{low-setup}) || phase==9)
                assert(raw_sda==unmatched && target_oe==!unmatched);
            if(phase==10 && age>=3) assert(!target_oe);
            if(previous_raw_scl && raw_scl && previous_master_sda==master_sda)
                assert(previous_raw_sda==raw_sda);
            if(tnow=={deadline}) assert(phase==10 && age>=3);
        end
    end
"""
    service.write_text(replace_once(text, '\nendmodule', monitor+'\nendmodule'))
    config = native / 'proof.sby'
    config.write_text(replace_once(config.read_text(), 'proof: depth 325',
                                   f'proof: depth {deadline+16}'))
    proof = run_checkpoint('proof.sby', native, 'safety', out / 'safety',
                           'PASS', 'abc bmc3', timeout_seconds=720)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Recovery sources changed during proof')
    (out / 'result.json').write_text(json.dumps(dict(
        source_sha256=stamp, proof=proof, delimiter=args.delimiter, profile=args.profile,
        low_clocks=low, high_clocks=high, setup_clocks=setup, phase4_gate_complete=False,
        scope='Bounded compiled guarded recovery from one seven-bit address prefix. '
              'Symbolic prefix data and match decision. Fixed full-profile wire schedule, '
              'ACK/NACK setup, hold, release and high-phase SDA transitions.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
