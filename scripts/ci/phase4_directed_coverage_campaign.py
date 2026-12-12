"""Refresh existing directed coverage tests on an exact fixed-hardware checkout."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess

PIN = ['test_pin_config_boundaries', 'test_pin_rx_words', 'test_pin_pad_inputs',
       'test_pin_rx_lengths', 'test_pin_long_periods', 'test_pin_clock_boundaries',
       'test_pin_wide_cursor', 'test_pin_event_phase_reset']
RUNS = {
    'host': ('host', ['test_readback_extremes', 'test_transactions']),
    'pins': ('pins', ['test_reset_recovery']),
    'lane': ('lane', ['test_lane_slot_fields', 'test_lane_payloads']),
    'pin-full': ('pin', PIN + ['test_pin_timer_boundaries', 'test_pin_bs_wide_frames',
                              'test_pin_bs_flag_boundary']),
    'pin-lean': ('pin', PIN),
    'chip': ('chip', ['test_chip_config_boundaries', 'test_chip_lane_config',
                      'test_chip_tap_saturation']),
}


def collect(candidate, output, group):
    candidate, output = Path(candidate).resolve(), Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    result = output/'campaign.json'
    result.unlink(missing_ok=True)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=candidate, text=True).strip()
    if subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=candidate):
        raise ValueError('Candidate has tracked changes')
    spec = importlib.util.spec_from_file_location('candidate_coverage', candidate/'scripts/ci/phase4_coverage.py')
    collector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(collector)
    names = subprocess.check_output(['git', 'ls-files', '-z', 'src', 'macro', 'programs',
        'spec', 'tools', 'test_internal', 'scripts/ci', 'requirements-dev.txt'], cwd=candidate).decode().split('\0')
    inputs = {n: collector.sha(candidate/n) for n in names if n}
    (output/'inputs.json').write_text(json.dumps(dict(source_revision=revision, input_sha256=inputs), indent=2)+'\n')
    directory, modules = RUNS[group]
    # The existing collector handles literal scalar parameters. The unchanged
    # wide-frame test uses four tuple cases, named by cocotb's case indices.
    ordinary = [n for n in modules if n != 'test_pin_bs_wide_frames']
    expected = collector.case_inventory(candidate/'test_internal'/directory, ordinary)
    if 'test_pin_bs_wide_frames' in modules:
        import ast
        tree = ast.parse((candidate/'test_internal/pin/test_pin_bs_wide_frames.py').read_text())
        cases = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                 and any(isinstance(t, ast.Name) and t.id == 'CASES' for t in n.targets)]
        if cases != [[(2047, 0), (1365, 5), (682, 10), (31, 31)]]:
            raise ValueError('Review changed wide-frame parameter inventory')
        expected |= {('test_pin_bs_wide_frames',
            f'test_long_frame_setn_words_verdict/case={i}/order={order}')
            for i in range(4) for order in [0, 1]}
    env = dict(os.environ)
    for name in ['TESTCASE', 'COCOTB_TESTCASE', 'TRIPWIRE_SKIP_SIGROK', 'COCOTB_RESOLVE_X']:
        env.pop(name, None)
    env['EXTRA_ARGS'] = '--coverage'
    env['PYTHONPATH'] = str(candidate/'tools')+os.pathsep+str(candidate/'scripts/ci')
    for name in ['HOST_EXTREMES', 'HOST_TRANSACTIONS', 'LANE_PAYLOAD', 'LANE_SLOT', 'PIN_CONFIG', 'PAD_INPUT',
                 'RX_WORD', 'RX_LENGTH', 'LONG_PERIOD', 'CLOCK_BOUNDARY', 'CURSOR',
                 'TIMER', 'BS_WIDE', 'BS_QUEUE', 'CHIP_CONFIG', 'CHIP_LANE_CONFIG', 'TAP_SATURATION']:
        env['TRIPWIRE_'+name+'_RESULT'] = str(output/name.lower())+('.json' if name in
            ['HOST_EXTREMES', 'HOST_TRANSACTIONS', 'LANE_PAYLOAD', 'LANE_SLOT', 'PIN_CONFIG', 'PAD_INPUT',
             'CHIP_CONFIG', 'CHIP_LANE_CONFIG', 'TAP_SATURATION'] else '')
    xml, database = output/'results.xml', output/'coverage.dat'
    xml.unlink(missing_ok=True)
    database.unlink(missing_ok=True)
    args = ['make', '-C', str(candidate/'test_internal'/directory), 'SIM=verilator',
            'COCOTB_TEST_MODULES='+','.join(modules), 'SIM_BUILD='+str(output/'compile'),
            'COCOTB_RESULTS_FILE='+str(xml), 'SIM_ARGS=+verilator+coverage+file+'+str(database)]
    if group.startswith('pin-'):
        args.append('FULL='+('1' if group == 'pin-full' else '0'))
    with (output/'simulation.log').open('w') as log:
        subprocess.run(args, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
    tests = collector.validate_xml(xml, expected)
    if not database.is_file() or inputs != {n: collector.sha(candidate/n) for n in inputs}:
        raise ValueError('Missing coverage or changed candidate inputs')
    artifacts = {p.name: collector.sha(p) for p in output.iterdir()
                 if p.is_file() and p != result}
    record = dict(candidate_revision=revision, ci_run=os.environ.get('GITHUB_RUN_ID'),
        orchestration_revision=os.environ.get('GITHUB_SHA'), group=group, modules=modules,
        expected_tests=sorted(expected), tests=tests, failures=0, skips=0,
        artifact_sha256=artifacts, runner_sha256=collector.sha(Path(__file__)),
        verilator_version=subprocess.check_output(['verilator', '--version'], text=True).strip(),
        scope='Fresh existing directed tests; raw native counters retained for exact-identity comparison. No historical counter credit or coverage gate acceptance.',
        phase4_gate_complete=False)
    result.write_text(json.dumps(record, indent=2)+'\n')
    print(f'{group}: {tests} exact directed tests passed; raw counters retained')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--candidate', type=Path, default=Path('candidate'))
    p.add_argument('--group', choices=RUNS, required=True)
    args = p.parse_args()
    collect(args.candidate, Path('build/phase4-fixed-directed')/args.group, args.group)
