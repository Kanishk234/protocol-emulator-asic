import pytest

import phase4_full_pin_constant_review as reviewer


def metadata(scope, signal):
    source, hierarchy, page = reviewer.SCOPES[scope]
    return dict(f=source, h=hierarchy, page=page, o=signal + ':0->1')


def test_literal_status_bits_retain_dynamic_selector_bits():
    row = reviewer.rules()
    assert row['status_constant_mask'] == 0xafff
    for bit in range(16):
        expected = 'unresolved' if bit in {12, 14} else 'constant_status_encoding'
        assert reviewer.classify(metadata('bs', f'st_second_data[{bit}]'), row) == expected
    for name in ['st_nd', 'st_wait_data']:
        assert reviewer.classify(metadata('bs', name + '[15]'), row) == 'constant_status_encoding'
        assert reviewer.classify(metadata('bs', name + '[14]'), row) == 'unresolved'
    assert reviewer.classify(metadata('bs', 'st_second_data[16]'), row) == 'unresolved'


def test_ordinary_rx_tag_bit_is_not_transferred_to_bitsync_or_final_mux():
    row = reviewer.rules()
    for scope, name in [('rx', 'rx_tag'), ('unit', 'tag_h')]:
        assert reviewer.classify(metadata(scope, name + '[0]'), row) == 'ordinary_rx_tag_zero_bit'
        assert reviewer.classify(metadata(scope, name + '[1]'), row) == 'unresolved'
    assert reviewer.classify(metadata('bs', 'rx_tag[0]'), row) == 'unresolved'
    assert reviewer.classify(metadata('unit', 'rx_tag[0]'), row) == 'unresolved'


def test_boolean_diagnostics_are_not_state_exclusions():
    row = reviewer.rules()
    for name in ['od_drives_high', 'load_not_free']:
        assert reviewer.classify(metadata('unit', name), row) == 'boolean_diagnostic'
        assert reviewer.classify(metadata('unit', name + '[1]'), row) == 'unresolved'
    for scope in reviewer.SCOPES:
        for name in ['fc[4]', 'st_d[15]', 'st_overflow', 'ovr_set', 'q_clash',
                     'ct[20]', 'tb[24]', 'crc[15]', 'wlen_o[4]', 'q_uf']:
            assert reviewer.classify(metadata(scope, name), row) == 'unresolved'


@pytest.mark.parametrize('field,value', [('h', 'chip.u_unit.g_bs.u_bs'),
    ('h', 'tb_pin.*'), ('page', 'v_toggle/trw_pin_bs__U1'),
    ('f', 'src/vendor/trw_pin_bs.v')])
def test_review_does_not_escape_exact_native_full_pin_context(field, value):
    row = reviewer.rules()
    meta = metadata('bs', 'st_second_data[0]')
    meta[field] = value
    assert reviewer.classify(meta, row) == 'unresolved'


@pytest.mark.parametrize('source,old,new,diagnostic', [
    ('src/trw_pin_bs.v', "16'h9001 : 16'hc001;", "16'h9001 : 16'hc003;", 'BITSYNC'),
    ('src/trw_pin_bs.v', "rb_ev ? {1'b1, a_in,", "rb_ev ? {1'b0, a_in,", 'BITSYNC'),
    ('src/trw_pin_bs.v', 'reg  [10:0] lcnt;', 'reg  [11:0] lcnt;', 'BITSYNC'),
    ('src/trw_pin_bs.v', 'ld_stn ? st_second_data : st_nd;', 'ld_stn ? st_second_data : w1;', 'BITSYNC'),
    ('src/trw_pin_bs.v', '!fr_want && st_v && rx_free;', '!fr_want && st_v;', 'BITSYNC'),
    ('src/trw_pin_rx.v', 'ev ? `TRW_TAG_EVENT : `TRW_TAG_DATA;',
     'ev ? `TRW_TAG_EVENT : `TRW_TAG_ERR;', 'ordinary RX'),
    ('src/trw_pin_rx.v', 'live && want && rx_free;', 'live && want;', 'ordinary RX'),
    ('src/trw_pin_unit.v', ".rx_free (rx_free && !load_h)", ".rx_free (1'b1)", 'unit Boolean'),
    ('src/trw_pin_unit.v', "assign a_out = od ? 1'b0 : lvl;",
     "assign a_out = lvl;", 'unit Boolean'),
])
def test_changed_identity_source_fails_closed(tmp_path, monkeypatch, source, old, new, diagnostic):
    for name in ['src/trw_pin_bs.v', 'src/trw_pin_rx.v', 'src/trw_pin_unit.v']:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((reviewer.ROOT / name).read_text())
    target = tmp_path / source
    text = target.read_text()
    # Two status expressions intentionally use the same literal alternatives.
    # Both are changed to test refusal of a new encoding, not a parse failure.
    assert old in text
    target.write_text(text.replace(old, new))
    monkeypatch.setattr(reviewer, 'ROOT', tmp_path)
    with pytest.raises(ValueError, match=diagnostic):
        reviewer.rules()


def test_changed_tag_definitions_cannot_supply_constant_tag_bit(monkeypatch):
    monkeypatch.setitem(reviewer.S.TAGS, 'DATA', 1)
    with pytest.raises(ValueError, match='tag encodings'):
        reviewer.rules()
