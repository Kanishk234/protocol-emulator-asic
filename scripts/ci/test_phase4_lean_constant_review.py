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


def test_derived_feature_expressions_have_bounded_widths_and_values():
    row = rules()
    assert row['derived_constants']['tx']['p_t2one'] == dict(width=1, value=1)
    for scope, signal in [('tx', 'm_pulse'), ('tx', 'car_out_on'),
                          ('tx', 'g_level_cache.cph_next'), ('tx', 'p_t1[11]'),
                          ('tx', 'p_t2[11]'), ('tx', 'p_tn[11]'),
                          ('tx', 'p_t2one'), ('tx', 'pb_end'),
                          ('unit', 'bs_on'), ('unit', 'se0'), ('unit', 'bitsync_next')]:
        assert classify(metadata(scope, signal), row) == 'disabled_feature_expression'
    for scope, signal in [('tx', 'p_t1[12]'), ('tx', 'p_t2one[1]'),
                          ('tx', 'other.cph_next'), ('unit', 'p_t1[0]'),
                          ('cfg', 'bitsync_next'), ('unit', 'bitsync_next[1]')]:
        assert classify(metadata(scope, signal), row) == 'unresolved'


@pytest.mark.parametrize('field,value', [('h', 'chip.u_unit.u_tx'), ('h', 'tb_pin.*'),
    ('page', 'v_toggle/trw_pin_tx__F1_U1'), ('f', 'src/vendor/trw_pin_tx.v')])
def test_derived_constants_do_not_escape_reviewed_lean_context(field, value):
    row = rules()
    meta = metadata('tx', 'm_pulse')
    meta[field] = value
    assert classify(meta, row) == 'unresolved'


@pytest.mark.parametrize('source,old,new,diagnostic', [
    ('src/trw_pin_tx.v', 'parameter FULL = 0,', 'parameter FULL = 1,', 'combinational TX'),
    ('src/trw_pin_tx.v', '(FULL != 0) && carrier_active;', 'carrier_active;', 'combinational TX'),
    ('src/trw_pin_tx.v', '(FULL != 0) && carrier_active_q;', 'carrier_active_q;', 'combinational TX'),
    ('src/trw_pin_tx.v', 'p_bit ? sym1_t1 : sym0_t1;', 'p_bit ? sym1_t1 : presc;', 'combinational TX'),
    ('src/trw_pin_tx.v', '!car_on || !nlvx[0] || !lvx', 'car_on || !nlvx[0] || !lvx', 'combinational TX'),
    ('src/trw_pin_tx.v', 'wire pb2    = m_pulse && fire && pl_ph;',
     'wire pb2    = fire && pl_ph;', 'combinational TX'),
    ('src/trw_pin_unit.v', 'wire se0 = bs_on && se0_b;', 'wire se0 = se0_b;', 'combinational unit'),
    ('test_internal/pin/tb_pin.v', 'wire bitsync_next = (FULL != 0) &&',
     "wire bitsync_next = 1'b1 &&", 'next-mode connection'),
])
def test_changed_feature_expression_fails_closed(tmp_path, monkeypatch, source, old, new, diagnostic):
    for name in ['src/trw_defs.vh', 'src/trw_pin_unit.v', 'src/trw_pin_cfg.v',
                 'src/trw_pin_tx.v', 'test_internal/pin/tb_pin.v']:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((reviewer.ROOT / name).read_text())
    target = tmp_path / source
    text = target.read_text()
    assert text.count(old) == 1
    target.write_text(text.replace(old, new))
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match=diagnostic):
        rules()


@pytest.mark.parametrize('source,old,new', [
    ('test_internal/pin/tb_pin.v', 'parameter EXTRA_SLOT = 0,', 'parameter EXTRA_SLOT = 1,'),
    ('test_internal/pin/tb_pin.v', 'parameter RX_EVENT_TX_FENCE = 0', 'parameter RX_EVENT_TX_FENCE = 1'),
    ('src/trw_pin_unit.v', 'parameter RX_EVENT_TX_FENCE = 0,', 'parameter RX_EVENT_TX_FENCE = 1,'),
    ('test_internal/pin/tb_pin.v', 'assign free = !p_valid || all_taken;', 'assign free = !p_valid;'),
])
def test_default_opt_in_controls_fail_closed(tmp_path, monkeypatch, source, old, new):
    for name in ['src/trw_defs.vh', 'src/trw_pin_unit.v', 'src/trw_pin_cfg.v',
                 'src/trw_pin_tx.v', 'test_internal/pin/tb_pin.v']:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((reviewer.ROOT / name).read_text())
    target = tmp_path / source
    text = target.read_text()
    assert text.count(old) == 1
    target.write_text(text.replace(old, new))
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match='default lean harness opt-in'):
        rules()
