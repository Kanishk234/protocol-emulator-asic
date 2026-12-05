import pytest

from phase4_toggle_gaps import classify, inventory
from test_phase4_toggle import record


def test_exact_structural_mask():
    assert classify('trw_alu.v', 'emask[0]') == 'constant_mask_lsb'
    assert classify('trw_alu.v', 'emask[1]') == 'unresolved'
    assert classify('other.v', 'emask[0]') == 'unresolved'


def test_status_padding_does_not_hide_status_bits():
    for bit in range(144):
        assert (classify('trw_host.v', f'port_status_words[{bit}]') != 'unresolved') == (bit % 16 >= 10)


def test_only_host_pad_bits_are_reserved():
    for bit in range(16):
        assert (classify('trw_pins.v', f'pad_oe[{bit}]') != 'unresolved') == (bit in (3, 6))
    for bit in range(48):
        assert (classify('trw_pins.v', f'own[{bit}]') != 'unresolved') == (bit // 3 in (3, 6))


def test_unknown_and_reset_points_remain_unresolved(tmp_path):
    row = inventory(record(tmp_path, 'a', '0->1', 0) + record(tmp_path, 'a', '1->0', 7), tmp_path)
    assert row['zero_directions'] == 1
    assert row['classifications'] == {'unresolved': 1}
    assert len(row['points']) == 1
    assert classify('trw_pins.v', 'rst_n') == 'unresolved'


def test_duplicates_are_rejected(tmp_path):
    text = record(tmp_path, 'a', '0->1', 0)
    with pytest.raises(ValueError, match='Duplicate'):
        inventory(text + text, tmp_path)
