"""Run one guarded recovery boundary per solver."""
import argparse
import json
from pathlib import Path
import shutil

from formal_channels import ROOT, sha
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('delimiter', choices=('stop', 'restart'))
    parser.add_argument('--prefix', type=int, choices=range(1,8), default=7)
    args = parser.parse_args()
    base = ROOT/'build/formal-i2c-guarded-partial-recovery'
    config = dump_config('proof.sby',base/'native','safety')
    if (base/'safety/config.sby').read_text().strip()!=config.strip():
        raise ValueError('Guarded recovery configuration changed')
    inputs = snapshot_manifest(config,base/'native')
    if any(sha(base/'safety/src'/name)!=digest for name,digest in inputs.items()):
        raise ValueError('Guarded recovery generated sources changed')
    reports = ROOT/'docs/reports'
    stamp = {}
    for path in (reports/'phase4_i2c_write_profiles.json',
                 reports/'phase4_i2c_partial_rx_restart_bounded.json'):
        stamp.update(json.loads(path.read_text())['source_sha256'])
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT/name)!=digest for name,digest in stamp.items()):
        raise ValueError('Guarded recovery proof dependencies changed')
    for name in ('scripts/formal_i2c_guarded_partial_recovery.py',
                 str(Path(__file__).resolve().relative_to(ROOT))):
        stamp[name] = sha(ROOT/name)
    suffix = args.delimiter if args.prefix==7 else f'{args.delimiter}-{args.prefix}'
    out = ROOT/f'build/formal-i2c-guarded-recovery-{suffix}'
    native=out/'native'
    shutil.copytree(base/'native',native,dirs_exist_ok=True)
    path=native/'service.sv'
    text=path.read_text()
    text=replace_once(text,'(* anyconst *) reg [2:0] prefix_length;',
                      f"wire [2:0] prefix_length=3'd{args.prefix};")
    repeated=int(args.delimiter=='restart')
    text=replace_once(text,'(* anyconst *) reg repeated_start, unmatched;',
        f"wire repeated_start=1'b{repeated};\n    (* anyconst *) reg unmatched;")
    text='\n'.join(line for line in text.splitlines() if 'cover(' not in line)+'\n'
    path.write_text(text)
    proof=run_checkpoint('proof.sby',native,'safety',out/'safety','PASS','abc bmc3',
                         timeout_seconds=1800)
    if stamp!={name:sha(ROOT/name) for name in stamp}:
        raise ValueError('Guarded recovery source changed during the run')
    (out/'result.json').write_text(json.dumps(dict(phase4_gate_complete=False,proof=proof,
        source_sha256=stamp,
        delimiter=args.delimiter, prefix_bits=args.prefix, harness_sha256=sha(path),
        scope='Fixed prefix length and delimiter type with symbolic prefix data and '
              'address match. Compiled native pin, guard, fabric, and lane harness.'),
        indent=2)+'\n')


if __name__=='__main__':
    main()
