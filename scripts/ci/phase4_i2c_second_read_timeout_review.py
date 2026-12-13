"""Source-bind the timeout of the native two-byte read induction attempt."""
import argparse
import json
from pathlib import Path
import re
import shutil

from formal_channels import ROOT, sha
from formal_i2c_native_inputs import context_inputs, check_direct_graph
from formal_i2c_prefix_composition import replace_once
from formal_task_checkpoint import dump_config, snapshot_manifest


def main(artifact, output):
    artifact, output = Path(artifact), Path(output)
    inputs = json.loads((artifact/'inputs.json').read_text())
    parent = json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    context = context_inputs(parent)
    names = set(parent['source_sha256']) | {
        'scripts/formal_i2c_second_read_wire.py', 'scripts/ci/phase4_i2c_read_scope_smoke.py',
        'scripts/formal_i2c_next_read_command.py', 'scripts/formal_i2c_native_controller.py',
        'scripts/formal_i2c_controller_response.py', 'scripts/formal_i2c_first_ack.py',
        'scripts/formal_task_checkpoint.py', 'scripts/formal_task_runtime.py',
        '.github/workflows/i2c-second-read-wire.yaml',
        'docs/reports/phase4_i2c_cold_interface.json'}
    names.update(context['bound_input_paths'])
    if (inputs.get('stage') != 'induction' or inputs.get('accepted') is not False
            or not str(inputs.get('ci_run', '')).isdecimal()
            or not re.fullmatch(r'[0-9a-f]{40}', inputs.get('source_revision', ''))
            or inputs.get('source_context') != context
            or set(inputs.get('source_sha256', {})) != names):
        raise ValueError('Unexpected second-read induction source receipt')
    if any(sha(ROOT/name) != digest for name, digest in inputs['source_sha256'].items()):
        raise ValueError('Second-read timeout source differs from current checkout')

    run = str(inputs['ci_run'])
    native = ROOT/'build/i2c-second-read-timeout-review'/run/'native'
    shutil.rmtree(native.parent, ignore_errors=True)
    from formal_i2c_second_read_wire import prepare
    prepare(native)
    check_direct_graph(native, context)
    saved_native = artifact/'native'
    if {p.name for p in native.iterdir() if p.is_file()} != {p.name for p in saved_native.iterdir() if p.is_file()}:
        raise ValueError('Native graph file inventory differs')
    for path in native.iterdir():
        if path.is_file() and sha(path) != sha(saved_native/path.name):
            raise ValueError('Regenerated native graph differs: '+path.name)

    config = dump_config('proof.sby', native, 'safety')
    task = artifact/'safety'
    if (task/'config.sby').read_text().strip() != config.strip():
        raise ValueError('Saved timeout task config differs')
    snapshots = snapshot_manifest(config, native)
    if any(sha(task/'src'/name) != digest for name, digest in snapshots.items()):
        raise ValueError('Saved timeout task snapshot differs')
    timeout_path = artifact/'safety.timeout.json'
    timeout = json.loads(timeout_path.read_text())
    log_path = artifact/'safety.log'
    log = log_path.read_text()
    if (timeout.get('status') != 'TIMEOUT' or timeout.get('engine') != 'smtbmc z3'
            or timeout.get('timeout_seconds') != 1800
            or abs(timeout.get('seconds', 0)-1800) > 2
            or timeout.get('log_sha256') != sha(log_path)
            or 'Keyboard interrupt or external termination signal' not in log
            or re.search(r'DONE \((PASS|FAIL),', log)):
        raise ValueError('Artifact is not the exact 1800-second timeout')
    steps = re.findall(r'Trying induction in step (\d+)', log)
    if not steps or int(steps[-1]) != 0:
        raise ValueError('Expected induction progress through step zero is absent')
    if (artifact/'result.json').exists() or (artifact/'stage-induction.json').exists():
        raise ValueError('Unexpected completed result alongside timeout')
    output.write_text(json.dumps(dict(
        ci_run=run, source_revision=inputs['source_revision'], source_sha256=inputs['source_sha256'],
        source_context=context, inputs_sha256=sha(artifact/'inputs.json'),
        timeout_receipt_sha256=sha(timeout_path), timeout=timeout,
        log_sha256=sha(log_path), task_config_sha256=sha(task/'config.sby'),
        generated_inputs_sha256=snapshots, last_induction_step=0,
        reviewer_sha256=sha(Path(__file__)), accepted=False, phase4_gate_complete=False,
        scope='Exact source/config/snapshot-bound 1800-second induction TIMEOUT for the fixed cold two-byte read/NACK/STOP graph. Solver reached induction step zero but returned neither PASS nor FAIL. Not a counterexample, theorem, fault control or L5b acceptance.'), indent=2)+'\n')
    print('Verified native second-read induction TIMEOUT at1800s; no PASS or counterexample')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.artifact, args.output)
