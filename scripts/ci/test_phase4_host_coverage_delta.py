import pytest

from phase4_host_coverage_delta import compare, counters, shared_sources
from test_phase4_toggle import record


def test_exact_direction_gets_credit(tmp_path):
    old = counters(record(tmp_path, 'a', '0->1', 0) + record(tmp_path, 'a', '1->0', 4), tmp_path)
    new = counters(record(tmp_path, 'a', '0->1', 3) + record(tmp_path, 'a', '1->0', 0), tmp_path)
    row = compare(old, new)
    assert row['baseline_zero_directions'] == 1
    assert row['previously_zero_now_observed'] == 1
    assert row['still_zero_in_both'] == 0


def test_another_instance_cannot_fill_a_gap(tmp_path):
    old = counters(record(tmp_path, 'a', '0->1', 0), tmp_path)
    new = counters(record(tmp_path, 'b', '0->1', 8), tmp_path)
    with pytest.raises(ValueError, match='inventory'):
        compare(old, new)


def test_unknown_gap_remains(tmp_path):
    points = counters(record(tmp_path, 'a', '0->1', 0), tmp_path)
    assert compare(points, points)['still_zero_in_both'] == 1


def test_duplicate_native_point_is_rejected(tmp_path):
    text = record(tmp_path, 'a', '0->1', 0)
    with pytest.raises(ValueError, match='Duplicate'):
        counters(text + text, tmp_path)


def test_unrelated_firmware_does_not_change_host_component_identity():
    assert shared_sources({'host': 'same', 'firmware': 'old'},
                          {'host': 'same', 'firmware': 'new'}, ['host']) == {'host': 'same'}


def test_missing_or_changed_host_dependency_is_rejected():
    for directed in ({}, {'host': 'changed'}):
        with pytest.raises(ValueError, match='dependency'):
            shared_sources({'host': 'same'}, directed, ['host'])
