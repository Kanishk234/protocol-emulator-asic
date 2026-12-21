"""Run standalone source-bound I2C SRAM partitions in a clean checkout."""

import json
from pathlib import Path
import subprocess
import sys

from formal_channels import ROOT, sha


def main():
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
            partitions[str(row.relative_to(ROOT))] = sha(row)
    bridges = {}
    for stage in ('settle', 'retention'):
        script = ROOT / 'scripts' / f'formal_i2c_native_store_{stage}.py'
        subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)
        row = ROOT / 'build' / f'formal-i2c-native-store-{stage}' / 'result.json'
        if json.loads(row.read_text())['status'] != 'PASS':
            raise ValueError(f'Failed native store {stage}')
        bridges[str(row.relative_to(ROOT))] = sha(row)
    summary.write_text(json.dumps(dict(
        status='PASS', runner_sha256=sha(Path(__file__)),
        partition_receipt_sha256=partitions, bridge_receipt_sha256=bridges,
        phase4_gate_complete=False,
        scope='All four native grant phases for cache entry, steady read step and pending store recovery.',
    ), indent=2)+'\n')


if __name__ == '__main__':
    main()
