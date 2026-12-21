"""Bind completed terminal-query wire checks to the prepared native sources."""

import json
from pathlib import Path

from formal_channels import ROOT, sha
from formal_task_checkpoint import snapshot_manifest


def main():
    reports = ROOT / 'docs/reports'
    parent = reports / 'phase4_i2c_readback_profiles.json'
    runner = ROOT / 'scripts/formal_i2c_btor_sticky.py'
    for case in ('readback-wire', 'read-continue-wire'):
        builder = ROOT / 'scripts' / ('formal_i2c_readback_wire_profile.py'
                                     if case == 'readback-wire'
                                     else 'formal_i2c_read_continue_wire.py')
        for profile, low, high, setup in (('fast_at_20ns', 65, 60, 5),
                                          ('fast_plus_at_20ns', 37, 13, 3),
                                          ('fast_plus_at_20ns', 25, 25, 3)):
            folder = ROOT / f'build/formal-i2c-{case}-{low}-{high}'
            safety = folder / 'safety'
            result = safety / 'sticky/result.json'
            if not result.is_file():
                continue
            proof = json.loads(result.read_text())
            config = safety / 'config.sby'
            bindings = {
                'runner_sha256': runner,
                'model_sha256': safety / 'model/design_btor_single.btor',
                'accumulated_model_sha256': safety / 'sticky/model.btor',
                'config_sha256': config,
                'log_sha256': safety / 'sticky/solver.log',
            }
            if (proof['status'] != 'PASS'
                    or any(proof[key] != sha(path) for key, path in bindings.items())
                    or proof['generated_inputs_sha256'] != snapshot_manifest(
                        config.read_text(), folder / 'native')):
                raise ValueError(f'Invalid or stale result: {result}')
            source_hashes = dict(json.loads(parent.read_text())['source_sha256'])
            for path in (parent, builder, runner, Path(__file__).resolve()):
                source_hashes[str(path.relative_to(ROOT))] = sha(path)
            if any(sha(ROOT / path) != expected for path, expected in source_hashes.items()):
                raise ValueError('Stale source input')
            receipt = dict(source_sha256=source_hashes, proof=proof, profile=profile,
                           low_clocks=low, high_clocks=high, setup_clocks=setup,
                           phase4_gate_complete=False,
                           scope=('Bounded native symbolic-byte write and readback at fixed '
                                  'address and fixed wire cadence. The controller NACKs '
                                  + ('after the prefetched second byte.'
                                     if case == 'read-continue-wire' else 'after one byte.')))
            name = f'{case}-{low}-{high}'.replace('-', '_')
            (reports / f'phase4_i2c_{name}.json').write_text(json.dumps(receipt, indent=2) + '\n')
            print(f'{name}: PASS through frame {proof["bound"]}')


if __name__ == '__main__':
    main()
