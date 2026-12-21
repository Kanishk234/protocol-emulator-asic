"""Run the prepared full-wire assertion model with the BTOR bit-vector engine."""

import argparse
import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_task_checkpoint import dump_config, run_checkpoint, snapshot_manifest


PROFILES = {'fast': '65-60', 'fast-plus': '37-13', 'fast-plus-even': '25-25'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=('stop', 'restart', 'write'))
    parser.add_argument('profile', choices=PROFILES)
    args = parser.parse_args()
    if args.case == 'write':
        name = f'write-wire-{PROFILES[args.profile]}'
        parent = 'phase4_i2c_write_profiles.json'
        generator = 'formal_i2c_write_wire_profiles.py'
    else:
        name = f'recovery-wire-{args.case}-{args.profile}'
        parent = 'phase4_i2c_recovery_min_start.json'
        generator = 'formal_i2c_recovery_wire_profile.py'
    parent_path = ROOT / 'docs/reports' / parent
    stamp = dict(json.loads(parent_path.read_text())['source_sha256'])
    for path in (parent_path, ROOT / 'scripts' / generator, Path(__file__).resolve()):
        stamp[str(path.relative_to(ROOT))] = sha(path)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Wire proof sources changed')

    root = ROOT / f'build/formal-i2c-{name}'
    native = root / 'native'
    trial = root / 'btor-trial'
    trial.mkdir(exist_ok=True)
    config = dump_config('proof.sby', native, 'safety')
    inputs = snapshot_manifest(config, native)
    abc_snapshot = root / 'safety' / 'src'
    if any(sha(abc_snapshot / name) != digest for name, digest in inputs.items()):
        raise ValueError('Prepared inputs differ from the original ABC job snapshot')
    for name in inputs:
        path = trial / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((abc_snapshot / name).read_bytes())
    abc_source = (native / 'proof.sby').read_text()
    btor_source = abc_source.replace('proof: abc bmc3', 'proof: btor btormc')
    btor_source = btor_source.replace('\ntechmap\n', '\n').replace('\nopt -fast\n', '\n')
    (trial / 'btor.sby').write_text(btor_source)
    if snapshot_manifest(dump_config('btor.sby', trial, 'safety'), trial) != inputs:
        raise ValueError('BTOR model inputs differ from ABC')

    log = trial / 'result.log'
    if not log.exists() and (trial / 'run.log').exists():
        log.write_bytes((trial / 'run.log').read_bytes())
    proof = run_checkpoint('btor.sby', trial, 'safety', trial / 'result',
                           'PASS', 'btor btormc', timeout_seconds=1200)
    if any(sha(ROOT / name) != digest for name, digest in stamp.items()):
        raise ValueError('Wire proof sources changed during run')
    (trial / 'receipt.json').write_text(json.dumps(dict(
        source_sha256=stamp, case=args.case, profile=args.profile,
        phase4_gate_complete=False, proof=proof,
        scope='Identical compiled wire harness and bounded assertions as the '
              'prepared ABC model, translated to BTOR without bit-blasting. '
              'Uses the declared fixed schedule for the selected case.',
    ), indent=2) + '\n')


if __name__ == '__main__':
    main()
