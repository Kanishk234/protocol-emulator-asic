import copy

import pytest

from phase4_compiler_premises import reconcile_query, window_coverage


def test_original_eight_clock_window_is_insufficient():
    assert window_coverage(3, 6, 8) == dict(required_command_availability_clocks=9,
        proved_command_window_clocks=8, covered=False)
    assert window_coverage(3, 6, 9)['covered']


@pytest.mark.parametrize('value', [-1, True, 1.5])
def test_invalid_clock_bounds_are_rejected(value):
    with pytest.raises(ValueError):
        window_coverage(value, 6, 9)


def fixture():
    query = dict(status='bounded', bound_clocks=4, cases=[dict(status='bounded')], assumptions=['entry is supplied'])
    native = dict(bound_clocks=4, safety=dict(status='PASS'), reachable=dict(status='PASS'),
                  wrong_response=dict(status='FAIL', witnesses_sha256={'trace.vcd': 'witness'}))
    return query, native


def test_equal_numbers_preserve_premise_caveat():
    query, native = fixture()
    row = reconcile_query(query, native)
    assert row['bound_clocks'] == 4
    assert 'subset' in row['caveat']


def test_protocol_claim_cannot_be_inferred_from_lane_bound():
    query, native = fixture()
    query['pin_to_pin_bound'] = True
    with pytest.raises(ValueError, match='protocol'):
        reconcile_query(query, native)


def test_mismatched_bound_and_missing_fault_witness_are_rejected():
    query, native = fixture()
    wrong = copy.deepcopy(native)
    wrong['bound_clocks'] = 5
    with pytest.raises(ValueError, match='bounds'):
        reconcile_query(query, wrong)
    native['wrong_response']['witnesses_sha256'] = {}
    with pytest.raises(ValueError, match='control'):
        reconcile_query(query, native)
