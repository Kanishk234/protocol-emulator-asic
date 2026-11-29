"""Isolated, budgeted two-state combinational equivalence for experimental units.

The native checker is independent of the physical engine. It proves the stated
module only; it does not qualify temporal behavior, four-state semantics or GDS.
"""
import json
import os
from pathlib import Path
import re
import subprocess

from pdforge.core.evidence import ROOT, digest, inside, load, sha
from pdforge.core.executor import supervise
from pdforge.core.ledger import validate

BWRAP_SHA256 = 'e318903862396f96de3df57264e0158682b952fd3fb53ac23d876413e7b30f71'


def tools():
    bwrap = ROOT / 'pdforge/.local/toolchain/bubblewrap/usr/bin/bwrap'
    suite = Path(os.environ.get('PDFORGE_OSS_CAD_SUITE', str(Path.home() / 'oss-cad-suite'))).resolve()
    yosys = suite / 'bin/yosys'
    if not bwrap.is_file() or sha(bwrap) != BWRAP_SHA256:
        raise ValueError('Pinned local bubblewrap unavailable; use an isolated cloud checker')
    if not yosys.is_file():
        raise ValueError('Optional native Yosys unavailable; use an isolated cloud checker')
    version = subprocess.check_output([str(yosys), '-V'], text=True, timeout=10).strip()
    return {'bwrap': str(bwrap), 'bwrap_sha256': sha(bwrap), 'suite': str(suite),
            'yosys_sha256': sha(yosys), 'yosys_version': version}


def sandbox_command(scratch, command, tool_receipt):
    scratch = Path(scratch).resolve()
    if not scratch.is_relative_to(ROOT / 'pdforge/.local'):
        raise ValueError('Native checker scratch must stay isolated')
    if not isinstance(command, list) or not command or command[0] not in ('/tools/bin/yosys', '/usr/bin/python3', '/usr/bin/true'):
        raise ValueError('Unreviewed native checker executable')
    args = [tool_receipt['bwrap'], '--unshare-all', '--new-session', '--die-with-parent',
            '--cap-drop', 'ALL', '--clearenv', '--ro-bind', '/usr', '/usr',
            '--ro-bind', '/lib', '/lib', '--ro-bind', '/lib64', '/lib64',
            '--ro-bind', tool_receipt['suite'], '/tools', '--bind', str(scratch), '/work',
            '--proc', '/proc', '--dev', '/dev', '--chdir', '/work',
            '--setenv', 'HOME', '/work', '--setenv', 'PATH', '/tools/bin:/usr/bin',
            '--setenv', 'LANG', 'C']
    return args + ['--'] + command


def proof_script(top):
    if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*', top):
        raise ValueError('Invalid proof module name')
    commands = []
    for name, design in [('golden', 'gold'), ('candidate', 'gate')]:
        commands += [f'read_verilog {name}.v', f'prep -top {top} -flatten',
                     'memory_map', 'opt_clean',
                     'select -assert-none t:$*ff* t:$*latch* t:$mem*',
                     f'rename {top} {design}', f'design -stash {design}_design']
    commands += ['design -reset', 'design -copy-from gold_design -as gold gold',
                 'design -copy-from gate_design -as gate gate',
                 'equiv_make gold gate equiv', 'hierarchy -top equiv',
                 'equiv_simple', 'equiv_status -assert']
    return '; '.join(commands)


def prepare(baseline, candidate, top):
    receipt = tools()
    script = proof_script(top)
    inputs = {}
    for label, path in [('baseline', baseline), ('candidate', candidate)]:
        p = Path(path).resolve()
        if not p.is_file() or p.stat().st_size > 1_000_000:
            raise ValueError('Unit source missing or larger than checker limit')
        inputs[label] = {'path': str(p), 'sha256': sha(p)}
    return {'schema': 1, 'top': top, 'inputs': inputs, 'tool_receipt': receipt,
            'script': script, 'checker_sha256': sha(__file__)}


def proposal(job):
    return {'family': 'formal-' + job['top'], 'mechanism': 'independent two-state combinational equivalence',
            'expected_effect': 'Reject any changed output for arbitrary two-state unit inputs',
            'falsifier': 'Unproven equivalence point, sequential state, tool failure or input mutation',
            'baseline': job['inputs']['baseline']['sha256'],
            'patch_hash': job['inputs']['candidate']['sha256'],
            'config_hash': digest({'top': job['top'], 'script': job['script'], 'checker': job['checker_sha256']}),
            'tool_hash': digest(job['tool_receipt']), 'seed': 0, 'stage': 'formal',
            'checks': ['all module equivalence points proven', 'no sequential state', 'sandbox isolation'],
            'cost': {'wall_s': 90, 'cpu_s': 90, 'disk_bytes': 100_000_000,
                     'remote_minutes': 0, 'agent_tokens': 0, 'spend_usd': 0, 'full_flows': 0},
            'rollback': 'Retain counterexample/failure log; discard isolated candidate',
            'evidence': [digest(job)]}


def execute(ledger, job):
    if job != prepare(job['inputs']['baseline']['path'], job['inputs']['candidate']['path'], job['top']):
        raise ValueError('Checker job/input/tool provenance changed')
    p = proposal(job)
    fingerprint = validate(p)
    old = next((r for r in ledger.rows() if r['fingerprint'] == fingerprint), None)
    if old:
        if old['state'] == 'completed':
            stored = json.loads(old['result'])
            if sha(stored['log_path']) != stored['log_sha256']:
                raise ValueError('Cached proof log changed')
            return stored
        raise ValueError('Proof already attempted; retain failure and re-diagnose')
    eid = ledger.reserve(p, 'native')
    scratch = ROOT / 'pdforge/.local' / ('proof-' + eid)
    scratch.mkdir(parents=True)
    for label, filename in [('baseline', 'golden.v'), ('candidate', 'candidate.v')]:
        source = job['inputs'][label]
        data = Path(source['path']).read_bytes()
        (scratch / filename).write_bytes(data)
        if sha(scratch / filename) != source['sha256']:
            raise ValueError('Proof source changed during copy')
    ledger.prepare_dispatch(eid, {'job_identity': digest(job), 'scope': 'unit equivalence'})
    ledger.transition(eid, 'running', remote_id='native-proof-' + eid)
    argv = sandbox_command(scratch, ['/tools/bin/yosys', '-Q', '-T', '-p', job['script']], job['tool_receipt'])
    run = supervise(argv, scratch, 90, 90, max_log_bytes=1_000_000,
                    file_limit_bytes=10_000_000, disk_limit_bytes=100_000_000)
    path = scratch / 'proof-result.json'
    path.write_text(json.dumps(run, indent=2) + '\n')
    unchanged = all(sha(source['path']) == source['sha256'] for source in job['inputs'].values())
    passed = run['status'] == 'completed' and 'Equivalence successfully proven!' in run['log'] and unchanged
    result = {'status': 'pass' if passed else 'fail', 'evidence': digest(run),
              'job_identity': digest(job), 'log_path': str(path), 'log_sha256': sha(path),
              'property': 'two-state combinational unit equivalence', 'top': job['top'],
              'scope': 'stated unit only; no four-state or chip-wide temporal qualification',
              'tool_receipt': job['tool_receipt'], 'baseline_unchanged': unchanged,
              'physical_qualified': False, 'wall_s': run['wall_s'], 'cpu_s': run['cpu_s']}
    ledger.record_usage(eid, {'wall_s': run['wall_s'], 'cpu_s': run['cpu_s']})
    ledger.transition(eid, 'completed' if passed else 'failed', result=result)
    return result
