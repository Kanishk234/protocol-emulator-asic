"""Collect the unchanged chip/component coverage inventory on an exact checkout."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess


def collect(candidate, output):
    candidate, output = Path(candidate).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    result = output / 'combined-report.json'
    result.unlink(missing_ok=True)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=candidate, text=True).strip()
    if not re.fullmatch('[0-9a-f]{40}', revision):
        raise ValueError('Missing exact candidate revision')
    if subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=candidate, text=True):
        raise ValueError('Candidate has tracked changes')
    # Import the selected checkout's collector so its default source root and
    # expected test inventory describe the hardware actually being simulated.
    spec = importlib.util.spec_from_file_location('candidate_coverage', candidate / 'scripts/ci/phase4_coverage.py')
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    names = subprocess.check_output(['git', 'ls-files', '-z', 'src', 'macro', 'programs',
        'spec', 'tools', 'test_internal', 'scripts/ci', 'requirements-dev.txt'], cwd=candidate).decode().split('\0')
    inputs = {n: collector.sha(candidate / n) for n in names if n}
    manifest = dict(source_revision=revision, input_sha256=inputs)
    for name in ['inputs.json', 'blocks-inputs.json']:
        (output / name).write_text(json.dumps(manifest, indent=2) + '\n')
    env = dict(os.environ)
    for name in ['TESTCASE', 'COCOTB_TESTCASE', 'TRIPWIRE_SKIP_SIGROK', 'COCOTB_RESOLVE_X']:
        env.pop(name, None)
    env['PYTHONPATH'] = str(candidate / 'tools') + os.pathsep + str(candidate / 'scripts/ci')
    # An environment value lets each Makefile append its existing required
    # simulator flags. A command-line assignment would override those appends.
    env['EXTRA_ARGS'] = '--coverage'
    runs = {'chip': ('chip', collector.MODULES), **collector.BLOCKS}
    for name, (directory, modules) in runs.items():
        xml, database = output / (name + '.xml'), output / (name + '.dat')
        xml.unlink(missing_ok=True)
        database.unlink(missing_ok=True)
        args = ['make', '-C', str(candidate / 'test_internal' / directory), 'SIM=verilator',
            'COCOTB_TEST_MODULES=' + ','.join(modules),
            'SIM_BUILD=' + str(output / ('compile-' + name)),
            'COCOTB_RESULTS_FILE=' + str(xml),
            'SIM_ARGS=+verilator+coverage+file+' + str(database)]
        if name.startswith('pin-'):
            args.append('FULL=' + ('1' if name == 'pin-full' else '0'))
        with (output / (name + '.log')).open('w') as log:
            subprocess.run(args, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        expected = (collector.expected_cases() if name == 'chip' else
                    collector.case_inventory(candidate / 'test_internal' / directory, modules))
        collector.validate_xml(xml, expected)
        if not database.is_file():
            raise ValueError('Missing raw coverage database: ' + name)
        print(name + ': exact inventory passed, raw coverage retained', flush=True)
    if inputs != {n: collector.sha(candidate / n) for n in inputs}:
        raise ValueError('Candidate inputs changed during coverage collection')
    collector.report(output, blocks=True)
    provenance = dict(candidate_revision=revision, ci_run=os.environ.get('GITHUB_RUN_ID'),
        orchestration_revision=os.environ.get('GITHUB_SHA'),
        runner_sha256=collector.sha(Path(__file__)),
        workflow_sha256=collector.sha(Path(__file__).resolve().parents[2] / '.github/workflows/phase4-coverage.yaml'),
        collector_sha256=collector.sha(candidate / 'scripts/ci/phase4_coverage.py'),
        verilator_version=subprocess.check_output(['verilator', '--version'], text=True).strip(),
        report_sha256=collector.sha(result), phase4_gate_complete=False)
    (output / 'campaign.json').write_text(json.dumps(provenance, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', default='candidate')
    parser.add_argument('--output', default='build/phase4-fixed-coverage')
    args = parser.parse_args()
    collect(args.candidate, args.output)
