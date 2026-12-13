"""Independently accept the native BITSYNC three-source exclusion artifact."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_channels import ROOT, sha
from formal_bs_status_exclusion import RTL, prepare
from formal_task_checkpoint import dump_config, recover


EXPECTED_SOURCES = {
    'src/' + name for name in RTL
} | {
    'scripts/formal_bs_status_exclusion.py', 'scripts/formal_channels.py',
    'scripts/formal_i2c_prefix_composition.py', 'scripts/formal_task_checkpoint.py',
    'scripts/formal_task_runtime.py', '.github/workflows/bs-status-exclusion.yaml',
}
PROPERTY = ('st_third (simultaneous readback, sync and refused-listen status events) '
            'is unreachable after reset under arbitrary static native configuration '
            'and arbitrary operational inputs')


def main(artifacts, output):
    artifacts, output = Path(artifacts), Path(output)
    output.unlink(missing_ok=True)
    inputs = json.loads((artifacts / 'inputs.json').read_text())
    result = json.loads((artifacts / 'result.json').read_text())
    if set(inputs.get('source_sha256', {})) != EXPECTED_SOURCES:
        raise ValueError('Incomplete or unexpected formal source inventory')
    if any(result.get(key) != value for key, value in inputs.items()):
        raise ValueError('Formal result does not preserve its input receipt')
    if inputs.get('property') != PROPERTY or not inputs.get('native_functional_text_unchanged'):
        raise ValueError('Unexpected property or changed native functional text')
    if not inputs.get('ci_run') or not inputs.get('source_revision'):
        raise ValueError('Missing cloud run/source revision binding')
    for name, digest in inputs['source_sha256'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Changed proof dependency: ' + name)

    scratch = ROOT / 'build/bs-status-independent-review'
    native = scratch / 'native'
    shutil.rmtree(scratch, ignore_errors=True)
    prepare(native)
    actual = {path.name for path in native.iterdir() if path.is_file()}
    saved = {path.name for path in (artifacts / 'native').iterdir() if path.is_file()}
    if actual != saved:
        raise ValueError('Generated native file inventory differs')
    for name in actual:
        if sha(native / name) != sha(artifacts / 'native' / name):
            raise ValueError('Generated native graph differs: ' + name)

    config = dump_config('proof.sby', native, 'safety')
    proof = recover(config, native, artifacts / 'safety', 'PASS', 'abc pdr')
    saved_proof = result.get('proof', {})
    for key in ['status', 'engine', 'log_sha256', 'generated_inputs_sha256',
                'task_config_sha256', 'status_sha256']:
        if proof.get(key) != saved_proof.get(key):
            raise ValueError('Proof evidence does not reproduce: ' + key)
    if proof.get('cover_steps') or proof.get('witnesses_sha256'):
        raise ValueError('Unexpected cover or counterexample artifacts')

    receipt = dict(ci_run=inputs['ci_run'], source_revision=inputs['source_revision'],
        source_sha256=inputs['source_sha256'], input_receipt_sha256=sha(artifacts / 'inputs.json'),
        result_sha256=sha(artifacts / 'result.json'), proof=proof,
        property=PROPERTY, accepted=True, phase4_gate_complete=False,
        scope='Unbounded ABC PDR proves native st_third unreachable after reset for arbitrary static configuration and arbitrary operational inputs. Does not prove st_second unreachable, protocol behavior, or whole-chip correctness; counter mapping is a separate review.')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2) + '\n')
    print('Accepted native BITSYNC st_third exclusion; source/counter mapping remains separate')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifacts', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    main(args.artifacts, args.output)
