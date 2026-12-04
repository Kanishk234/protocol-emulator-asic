"""Run and count source-bound L2 shards; only the complete campaign passes."""

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SHARDS = 20
CLOCKS = 5_000_000
SEED_BASE = 0x400000
INPUTS = ['src', 'macro', 'tools', 'spec', 'info.yaml', 'test_internal/l2',
          'requirements-dev.txt', 'pyproject.toml',
          'scripts/ci/phase4_lockstep.py', '.github/workflows/phase4-lockstep.yaml']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inventory(root):
    names = subprocess.check_output(
        ['git', 'ls-files', '--', *INPUTS], cwd=root, text=True).splitlines()
    # Include new local harness files in smoke receipts before publication.
    names += subprocess.check_output(
        ['git', 'ls-files', '--others', '--exclude-standard', '--', *INPUTS],
        cwd=root, text=True).splitlines()
    return {name: sha(root / name) for name in sorted(set(names))}


def validate_result(folder, cycles, seed):
    cases = list(ET.parse(folder / 'results.xml').getroot().iter('testcase'))
    if len(cases) != 1 or cases[0].get('name') != 'test_l2_lockstep':
        raise ValueError('Wrong or incomplete lockstep testcase inventory')
    case = cases[0]
    if any(case.find(tag) is not None for tag in ['failure', 'error', 'skipped']):
        raise ValueError('Failed or skipped lockstep testcase')
    sim_time = float(case.get('sim_time_ns', '0'))
    if not math.isfinite(sim_time) or sim_time <= 0:
        raise ValueError('No lockstep simulation time')
    log = (folder / 'run.log').read_text()
    counts = re.findall(r'L2 candidate .*?: compared (\d+) clocks, zero divergences', log)
    seeds = re.findall(r'L2 stimulus seed=(\d+)', log)
    if counts != [str(cycles)] or seeds != [str(seed)]:
        raise ValueError('Actual clock count or stimulus seed differs')


def run_shard(root, output, shard, cycles, require_clean=False):
    if not 0 <= shard < SHARDS or cycles <= 0:
        raise ValueError('Invalid shard or clock count')
    before = inventory(root)
    clean = not subprocess.check_output(
        ['git', 'status', '--porcelain', '--', *INPUTS], cwd=root, text=True).strip()
    if require_clean and not clean:
        raise ValueError('Campaign inputs must match the committed source')
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    version = subprocess.check_output(['verilator', '--version'], text=True).strip()
    folder = output / ('shard-' + str(shard))
    folder.mkdir(parents=True, exist_ok=False)
    seed = SEED_BASE + shard
    env = dict(os.environ)
    for name in ['TESTCASE', 'COCOTB_TESTCASE', 'COCOTB_TEST_FILTER', 'L2_SCENARIO']:
        env.pop(name, None)
    env.update(L2_CYCLES=str(cycles), L2_STIMULUS_SEED=str(seed),
               RTL_DIR=str(root / 'src'), RTL_REV=revision, TRIPSIM_FIRE_PERIOD='1')
    with (folder / 'run.log').open('w') as log:
        subprocess.run(['make', '-C', str(root / 'test_internal/l2'), 'SIM=verilator',
                        'SIM_BUILD=' + str(folder / 'sim'),
                        'COCOTB_RESULTS_FILE=' + str(folder / 'results.xml')],
                       cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    validate_result(folder, cycles, seed)
    if inventory(root) != before:
        raise ValueError('Lockstep source changed during execution')
    row = dict(shard=shard, seed=seed, clocks_compared=cycles, divergences=0,
               inputs_match_commit=clean,
               identity=dict(revision=revision, inputs_sha256=before, verilator=version,
                             python=platform.python_version(),
                             cocotb=importlib.metadata.version('cocotb')),
               xml_sha256=sha(folder / 'results.xml'), log_sha256=sha(folder / 'run.log'))
    (folder / 'receipt.json').write_text(json.dumps(row, indent=2) + '\n')
    print(f'Shard {shard}: {cycles} compared clocks, zero divergences', flush=True)
    return row


def aggregate(results, output):
    paths = sorted(results.rglob('receipt.json'))
    if len(paths) != SHARDS:
        raise ValueError('Expected exactly twenty completed lockstep shards')
    rows = []
    for path in paths:
        row = json.loads(path.read_text())
        shard = row['shard']
        if (type(shard) is not int or not 0 <= shard < SHARDS or
                any(type(row[name]) is not int for name in
                    ['seed', 'clocks_compared', 'divergences']) or
                row['seed'] != SEED_BASE + shard or row['clocks_compared'] != CLOCKS or
                row['divergences'] != 0 or row['inputs_match_commit'] is not True):
            raise ValueError('Incomplete, dirty, failed or wrong-seed lockstep shard')
        if (sha(path.parent / 'results.xml') != row['xml_sha256'] or
                sha(path.parent / 'run.log') != row['log_sha256']):
            raise ValueError('Lockstep receipt differs from actual XML/log')
        validate_result(path.parent, CLOCKS, row['seed'])
        rows.append(row)
    if {row['shard'] for row in rows} != set(range(SHARDS)):
        raise ValueError('Missing or repeated shard')
    identity = rows[0]['identity']
    if (not re.fullmatch(r'[0-9a-f]{40}', identity['revision']) or
            not identity['inputs_sha256'] or not identity['verilator'] or
            not identity['python'] or not identity['cocotb'] or
            any(row['identity'] != identity for row in rows)):
        raise ValueError('Lockstep source/tool identities differ')
    total = sum(row['clocks_compared'] for row in rows)
    if total != 100_000_000:
        raise ValueError('Incomplete hundred-million-clock campaign')
    result = dict(passed=True, clocks_compared=total, divergences=0,
                  shards=SHARDS, clocks_per_shard=CLOCKS, identity=identity,
                  scope='Twenty independent seeded RX-priority workloads, five million clocks each; '
                        'not a single continuous hundred-million-clock trace, random-program '
                        'verification, functional coverage closure or a whole-chip proof.',
                  receipt_sha256={str(row['shard']): sha(path)
                                  for path, row in zip(paths, rows)})
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + '\n')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['run', 'aggregate'])
    parser.add_argument('--shard', type=int)
    parser.add_argument('--cycles', type=int, default=CLOCKS)
    parser.add_argument('--require-clean', action='store_true')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/phase4-lockstep')
    parser.add_argument('--results', type=Path, default=ROOT / 'build/phase4-results')
    args = parser.parse_args()
    if args.stage == 'run':
        if args.shard is None:
            parser.error('--shard is required')
        run_shard(ROOT, args.output.resolve(), args.shard, args.cycles, args.require_clean)
    else:
        print(json.dumps(aggregate(args.results, args.output / 'summary.json'), indent=2))
