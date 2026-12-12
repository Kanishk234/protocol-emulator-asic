"""Refuse unqualified hardware changes and changed abstraction premises."""
import hashlib
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import formal_i2c_native_inputs as inputs


def test_unchanged_context_keeps_original_source_binding(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, 'ROOT', tmp_path)
    p = tmp_path/'unchanged';p.write_text('original')
    result = inputs.context_inputs({'source_sha256': {'unchanged': hashlib.sha256(p.read_bytes()).hexdigest()}})
    assert result['historical_context_differences'] == [] and not result['fresh_qualified_bs_proof']


def test_unknown_source_delta_is_rejected_before_any_refresh(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, 'ROOT', tmp_path)
    p = tmp_path/'changed';p.write_text('new')
    with pytest.raises(ValueError, match='beyond qualified BS'):
        inputs.context_inputs({'source_sha256': {'changed': 'old'}})


def test_bs_delta_without_projection_and_qualification_is_not_allowed(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, 'ROOT', tmp_path)
    (tmp_path/'src').mkdir();(tmp_path/'src/trw_pin_bs.v').write_text('changed')
    with pytest.raises(FileNotFoundError):
        inputs.context_inputs({'source_sha256': {'src/trw_pin_bs.v': 'old'}})


def test_changed_projection_input_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(inputs, 'ROOT', tmp_path)
    (tmp_path/'src').mkdir();(tmp_path/'src/trw_pin_bs.v').write_text('changed')
    (tmp_path/'changed_projection').write_text('new')
    (tmp_path/'docs/reports').mkdir(parents=True)
    (tmp_path/'docs/reports/phase4_i2c_event_projection.json').write_text(json.dumps(
        {'source_sha256': {'changed_projection': 'old'}}))
    with pytest.raises(ValueError, match='EVENT abstraction'):
        inputs.context_inputs({'source_sha256': {'src/trw_pin_bs.v': 'old'}})


@pytest.mark.parametrize('fault', ['memory_boundary(', 'assign memory_take=', 'assume(supplied_ready);'])
def test_supplied_native_boundaries_cannot_enter_qualified_refresh(tmp_path, fault):
    text = "trw_lane memory_lane( .in_take(memory_take) .USE_BITSYNC_ACTIVE(1) .bitsync_active(1'b0) .bitsync_next(1'b0) assume(advance);"
    (tmp_path/'service.sv').write_text(text+fault)
    with pytest.raises(ValueError, match='supplied boundary or extra premise'):
        inputs.check_direct_graph(tmp_path, {'fresh_qualified_bs_proof': True})
