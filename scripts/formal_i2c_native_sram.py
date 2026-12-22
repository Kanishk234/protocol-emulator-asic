"""Run standalone source-bound I2C SRAM partitions in a clean checkout."""

import json
from pathlib import Path
import subprocess
import sys

from formal_channels import ROOT, sha


def main(current_source=False):
    if current_source:
        from ci import current_native_sram as current
        current.prepare(ROOT)
    out = ROOT / 'build/formal-i2c-native-sram'
    out.mkdir(parents=True, exist_ok=True)
    summary = out / 'result.json'
    summary.unlink(missing_ok=True)
    partitions = {}
    stages = (
        ('formal_i2c_native_cache_address.py', 'formal-i2c-native-cache-address'),
        ('formal_i2c_native_cache_cycle.py', 'formal-i2c-native-cache-cycle'),
        ('formal_i2c_native_pending_store.py', 'formal-i2c-native-pending-store'),
    )
    for script, folder in stages:
        for phase in range(4):
            subprocess.run([sys.executable, str(ROOT / 'scripts' / script), str(phase)],
                           cwd=ROOT, check=True)
            row = ROOT / 'build' / f'{folder}-{phase}' / 'result.json'
            receipt = json.loads(row.read_text())
            if any(receipt['proofs'][key]['status'] != 'PASS' for key in ('safety', 'reachable')):
                raise ValueError(f'Failed native SRAM partition: {folder} phase {phase}')
            if current_source:
                current.partition(ROOT,folder,phase)
            partitions[str(row.relative_to(ROOT))] = sha(row)
        if current_source and folder in current.AGGREGATES:
            current.aggregate(ROOT,folder,current.stage.identity())
    bridges = {}
    for stage in ('settle', 'retention'):
        script = ROOT / 'scripts' / f'formal_i2c_native_store_{stage}.py'
        subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)
        row = ROOT / 'build' / f'formal-i2c-native-store-{stage}' / 'result.json'
        if json.loads(row.read_text())['status'] != 'PASS':
            raise ValueError(f'Failed native store {stage}')
        if current_source:
            current.bridge(ROOT,stage)
        bridges[str(row.relative_to(ROOT))] = sha(row)
    prerequisites = {}
    if current_source:
        prerequisites = {
            'identity': current.stage.identity(),
            'orchestrator_sha256': sha(Path(current.__file__)),
            'staging_helper_sha256': sha(Path(current.stage.__file__)),
            'first_cached_reply_sha256': sha(current.stage.alias(ROOT,'first_cached_reply')),
            'warm_reply_sha256': sha(current.alias(ROOT,'warm_reply')),
            'native_cache_address_sha256': sha(current.alias(ROOT,'native_cache_address')),
            'native_pending_store_sha256': sha(current.alias(ROOT,'native_pending_store')),
        }
    summary.write_text(json.dumps(dict(
        status='PASS', runner_sha256=sha(Path(__file__)),
        partition_receipt_sha256=partitions, bridge_receipt_sha256=bridges,
        **({'current_source_prerequisites': prerequisites} if current_source else {}),
        phase4_gate_complete=False,
        scope='All four native grant phases for cache entry, steady read step and pending store recovery.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--current-source', action='store_true', help='Rebuild prerequisites in disposable CI checkout')
    main(parser.parse_args().current_source)
