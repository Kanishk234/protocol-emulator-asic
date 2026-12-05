import re

import pytest

import phase4_lean_constant_review as reviewer
from phase4_lean_constant_review import SCOPES, classify, rules


def metadata(scope, signal):
    source, hierarchy, page = SCOPES[scope]
    return dict(f=source, h=hierarchy, page=page, o=signal + ':0->1')


def test_reviewed_native_rules_have_exact_widths():
    row = rules()
    assert row['optional_widths']['carrier'] == 24
    assert row['no_bitsync_ties']['data_b'] == 16
    assert row['no_bitsync_ties']['tag_b'] == 2
    assert len(row['no_bitsync_ties']) == 15


def test_masked_fields_do_not_classify_core_or_out_of_range_bits():
    row = rules()
    assert classify(metadata('unit', 'carrier[23]'), row) == 'masked_optional_field'
    assert classify(metadata('tx', 'carrier[23]'), row) == 'masked_optional_field'
    for scope, signal in [('unit', 'carrier[24]'), ('unit', 'period[0]'),
                          ('tx', 'sjw[0]'), ('cfg', 'cfg[0]'), ('cfg', 'cfg[352]')]:
        assert classify(metadata(scope, signal), row) == 'unresolved'
    assert classify(metadata('cfg', 'cfg[208]'), row) == 'masked_configuration_bit'


def test_literal_outputs_and_cached_flags_are_separate():
    row = rules()
    assert classify(metadata('unit', 'data_b[15]'), row) == 'explicit_no_bitsync_output'
    assert classify(metadata('unit', 'data_b[16]'), row) == 'unresolved'
    assert classify(metadata('cfg', 'bitsync_active'), row) == 'disabled_cached_feature'
    assert classify(metadata('tx', 'carrier_active'), row) == 'disabled_cached_feature'


@pytest.mark.parametrize('field,value', [('h', 'chip.u_unit'), ('h', 'tb_pin.*'),
    ('page', 'v_toggle/trw_pin_unit__F1'), ('f', 'src/vendor/trw_pin_unit.v')])
def test_no_transfer_to_full_chip_other_parameters_or_wildcards(field, value):
    row = rules()
    meta = metadata('unit', 'carrier[0]')
    meta[field] = value
    assert classify(meta, row) == 'unresolved'


def test_dynamic_state_is_not_assumed_constant_because_feature_is_absent():
    row = rules()
    for scope in SCOPES:
        for signal in ['ct[0]', 'bt[0]', 'pt[0]', 'cph', 'sample_delta[0]', 'late', 'cfg[64]']:
            assert classify(metadata(scope, signal), row) == 'unresolved'


def test_mask_disagreement_fails_closed(tmp_path, monkeypatch):
    text = (reviewer.ROOT / 'src/trw_defs.vh').read_text()
    target = tmp_path / 'src/trw_defs.vh'
    target.parent.mkdir()
    target.write_text(re.sub(r"`define TRW_PC_MASK_CORE 352'h[0-9a-f]+", "`define TRW_PC_MASK_CORE 352'h0", text))
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match='core mask'):
        rules()


def test_changed_cfg_field_connection_is_not_accepted(tmp_path, monkeypatch):
    for name in ['src/trw_defs.vh', 'src/trw_pin_unit.v', 'src/trw_pin_cfg.v', 'test_internal/pin/tb_pin.v']:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((reviewer.ROOT / name).read_text())
    target = tmp_path / 'src/trw_pin_unit.v'
    text = target.read_text()
    anchor = 'cfg[`TRW_PC_CARRIER_MSB:`TRW_PC_CARRIER_LSB]'
    assert text.count(anchor) == 1
    target.write_text(text.replace(anchor, 'cfg[`TRW_PC_PERIOD_MSB:`TRW_PC_PERIOD_LSB]'))
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match='optional field connection'):
        rules()
