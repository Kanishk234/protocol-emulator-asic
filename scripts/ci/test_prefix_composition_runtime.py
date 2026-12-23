"""Verify the guard runtime allowance without changing solver obligations."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import formal_i2c_prefix_composition as prefix
import formal_task_runtime as runtime


def test_only_guard_safety_has_longer_budget(tmp_path, monkeypatch):
    calls = []
    def old(*args, **kwargs):
        calls.append(('old', args, kwargs))
        return 'old'
    def long(*args, **kwargs):
        calls.append(('long', args, kwargs))
        return 'long'
    monkeypatch.setattr(prefix, 'run', old)
    monkeypatch.setattr(runtime, 'run_task', long)
    folder, out = tmp_path / 'input', tmp_path / 'out'
    assert prefix.positive(folder, out, 'memory') == {'safety': 'old', 'reachable': 'old'}
    assert prefix.positive(folder, out, 'guard') == {'safety': 'long', 'reachable': 'old'}
    assert calls == [
        ('old', ('proof.sby', folder, 'safety', out / 'memory-safety', 'PASS', 'abc pdr'), {}),
        ('old', ('proof.sby', folder, 'reachable', out / 'memory-reachable', 'PASS', 'smtbmc z3'), {}),
        ('long', ('proof.sby', folder, 'safety', out / 'guard-safety', 'PASS', 'abc pdr'),
         {'timeout_seconds': 600}),
        ('old', ('proof.sby', folder, 'reachable', out / 'guard-reachable', 'PASS', 'smtbmc z3'), {}),
    ]


def test_guard_timeout_is_fail_closed(tmp_path, monkeypatch):
    def timeout(*args, **kwargs):
        raise RuntimeError('TIMEOUT; no acceptance')
    monkeypatch.setattr(runtime, 'run_task', timeout)
    monkeypatch.setattr(prefix, 'run', lambda *a, **k: pytest.fail('Cover ran after timeout'))
    with pytest.raises(RuntimeError, match='TIMEOUT'):
        prefix.positive(tmp_path, tmp_path / 'out', 'guard')


def test_main_removes_old_result_before_proof(tmp_path, monkeypatch):
    # Fail at the first source hash, before any solver can start.
    receipt = tmp_path / 'build/formal_i2c_prefix_composition/result.json'
    receipt.parent.mkdir(parents=True)
    receipt.write_text('stale')
    monkeypatch.setattr(prefix, 'ROOT', tmp_path)
    def fail(path):
        assert not receipt.exists()
        raise RuntimeError('unavailable input')
    monkeypatch.setattr(prefix, 'sha', fail)
    with pytest.raises(RuntimeError, match='unavailable input'):
        prefix.main()
    assert not receipt.exists()

def test_runtime_source_required_by_stager_and_first_address(monkeypatch):
    sys.path.insert(0, str(ROOT / 'scripts/ci'))
    import current_proof_prerequisites as staging
    import formal_i2c_first_address as first_address
    helper = 'scripts/formal_task_runtime.py'
    expected = set(staging.expected_sources(ROOT, 'prefix_composition'))
    assert helper in expected
    # Synthetic source inventory only; no actual proof receipt modified.
    names = set(staging.STATIC_INPUTS['prefix_composition'])
    for package in ['tripc', 'tripsim']:
        names.update(str(p.relative_to(ROOT)) for p in (ROOT/'tools'/package).rglob('*.py'))
    monkeypatch.setattr(first_address, 'compiled_image_hash', lambda _: 'image')
    monkeypatch.setattr(first_address, 'sha', lambda _: 'current')
    receipt = {'compiled_image_sha256': 'image',
               'source_sha256': {name: 'current' for name in names if name != helper}}
    with pytest.raises(ValueError, match='Incomplete memory-lemma source inventory'):
        first_address.memory_dependency({}, receipt)
    receipt['source_sha256'][helper] = 'stale'
    with pytest.raises(ValueError, match='Changed memory-lemma source: scripts/formal_task_runtime.py'):
        first_address.memory_dependency({}, receipt)
