"""Budgeted native snapshot export and restricted buffer/antenna ECO proof.

This checks topology, not delay, arbitrary logic equivalence, or signoff. Input
databases and Liberty libraries must be isolated local artifacts. No network.
"""
import argparse
import json
import shutil
from pathlib import Path

from pdforge.adapters.native_image import NativeImage
from pdforge.core.evidence import ROOT, digest, sha, workspace, inside
from pdforge.core.ledger import Ledger, validate
from pdforge.core.refinement import SNAPSHOT_TCL, prove


def run(before, after, libraries, db, *, authorized=False):
    workspace()
    if not authorized:
        raise PermissionError('Native execution authorization required')
    paths = [Path(p).resolve() for p in [before, after, *libraries]]
    owned = ROOT / 'pdforge/.local'
    if not libraries or any(not p.is_relative_to(owned) or not p.is_file() for p in paths):
        raise ValueError('Supply isolated owned databases and Liberty models')
    before, after, *libraries = paths
    db = Path(db).absolute()
    if not db.is_relative_to(owned):
        raise ValueError('Ledger must remain in owned scratch')
    db = inside(ROOT, str(db.relative_to(ROOT)))
    db.parent.mkdir(parents=True, exist_ok=True)
    runtime = NativeImage()
    ledger = Ledger(db)
    if not ledger.db.execute('SELECT id FROM policy').fetchone():
        ledger.configure()
    inputs = {str(p): sha(p) for p in paths}
    proposal = dict(
        family='native-buffer-antenna-refinement',
        mechanism='Independent OpenDB topology export and Liberty identity collapse',
        expected_effect='Preserve every original cell, pin and port modulo identity buffers and passive antenna loads',
        falsifier='Changed original logic/connectivity, unsupported additions or missing native evidence',
        baseline=sha(before), patch_hash=sha(after), config_hash=digest(inputs),
        tool_hash=digest({'runtime': runtime.provenance, 'script': SNAPSHOT_TCL,
                          'checker': sha(ROOT / 'pdforge/core/refinement.py'),
                          'driver': sha(Path(__file__))}),
        checks=['native complete snapshots', 'original cells/pins/ports', 'Liberty refinement'],
        stage='global_route', rollback='No input is modified; unknown is rejection',
        evidence=list(inputs.values()), seed=0,
        cost=dict(wall_s=120, cpu_s=240, disk_bytes=150000000,
                  remote_minutes=0, agent_tokens=0, spend_usd=0, full_flows=0))
    previous = next((r for r in ledger.rows() if r['fingerprint'] == validate(proposal)), None)
    if previous:
        if previous['state'] not in ('completed', 'failed') or not previous['result']:
            raise ValueError('Existing operation needs reconciliation; refusing duplicate execution')
        saved = json.loads(previous['result'])
        for path, expected in saved.get('files', {}).items():
            if sha(Path(path)) != expected:
                raise ValueError('Cached proof evidence changed')
        return saved
    eid = ledger.reserve(proposal, 'native')
    root = owned / ('native-refinement-' + eid)
    root.mkdir()
    ledger.transition(eid, 'submitting')
    ledger.transition(eid, 'running', remote_id='refinement-' + eid)
    wall = cpu = 0
    unknown_cpu = False
    files = dict(inputs)
    result = {'status': 'fail', 'physical_qualified': False}
    try:
        for label, source in [('before', before), ('after', after)]:
            work = root / label
            work.mkdir()
            shutil.copyfile(source, work / 'input.odb')
            (work / 'operation.tcl').write_text(SNAPSHOT_TCL)
            native = runtime.command(work, ['openroad', '-exit', '/work/operation.tcl'],
                                     wall_s=60, cpu_s=120, threads=2, disk_bytes=75000000)
            wall += native['wall_s']
            receipt = work / 'native-result.json'
            receipt.write_text(json.dumps(native, indent=2) + '\n')
            files[str(receipt)] = sha(receipt)
            if native.get('cpu_s') is None:
                unknown_cpu = True
                raise ValueError('Native CPU accounting unavailable: ' + native['log'][-1000:])
            cpu += native['cpu_s']
            if native['status'] != 'completed' or 'PDFORGE_TOPOLOGY_COMPLETE' not in native['log']:
                raise ValueError('Native snapshot export failed: ' + label)
            files[str(work / 'topology.tsv')] = sha(work / 'topology.tsv')
        result = prove(root / 'before/topology.tsv', root / 'after/topology.tsv', libraries)
    except Exception as error:
        result['failure'] = str(error)
    result['files'] = files
    result['experiment'] = eid
    (root / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    ledger.transition(eid, 'completed' if result['status'] == 'pass' else 'failed', result=result)
    ledger.record_usage(eid, {'wall_s': wall, **({} if unknown_cpu else {'cpu_s': cpu})})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before')
    parser.add_argument('after')
    parser.add_argument('--liberty', action='append', required=True)
    parser.add_argument('--db', default=str(ROOT / 'pdforge/.local/native-refinement.sqlite'))
    parser.add_argument('--authorize-native', action='store_true')
    args = parser.parse_args()
    result = run(args.before, args.after, args.liberty, args.db, authorized=args.authorize_native)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
