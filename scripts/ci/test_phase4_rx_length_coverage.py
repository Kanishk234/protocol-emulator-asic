"""Reject incomplete RX SETN evidence and overlapping coverage credit."""
import copy
import pytest
from phase4_rx_length_coverage import INPUTS, expected_cases, validate_collector, classify_union
from test_phase4_rx_word_coverage import key


def collector(full=True, order=0):
    return dict(full=full, order=order, cases=expected_cases(), source_sha256={name:'0'*64 for name in INPUTS})


@pytest.mark.parametrize('full', [False, True])
@pytest.mark.parametrize('order', [0, 1])
def test_all_encodings(full, order): validate_collector(collector(full, order), full, order)


@pytest.mark.parametrize('fault', ['partial', 'length', 'word', 'clock', 'boolean', 'order', 'full', 'source'])
def test_corrupt_observations(fault):
    d = collector()
    if fault == 'partial': d['cases'].pop()
    elif fault == 'length': d['cases'][17]['length'] = 17
    elif fault == 'word': d['cases'][0]['publications'][0][2] ^= 1
    elif fault == 'clock': d['cases'][0]['command_clock'] += 1
    elif fault == 'boolean': d['cases'][0]['encoded'] = False
    elif fault == 'order': d['order'] = True
    elif fault == 'full': d['full'] = 1
    else: d['source_sha256'].pop(INPUTS[0])
    with pytest.raises(ValueError): validate_collector(d, True, 0)


def test_union_retains_explanations_and_no_double_credit():
    old = {key(n):0 for n in ['a','b','c','d','constant','ct[0]','z']}
    runs = [{k:int(dict(k)['o'].startswith(prefix)) for k in old} for prefix in [('a:',),('a:','b:'),('c:',),('b:','d:')]]
    before = copy.deepcopy((old, runs))
    result = classify_union(old, *runs, lambda m: 'constant' if m['o'].startswith('constant:') else 'unresolved', True)
    assert result['observed_union'] == 4 and result['remaining_unresolved'] == 1
    assert result['classifications']['observed_lengths_additional'] == 1
    assert result['classifications']['proved_disabled_state'] == 1
    assert (old, runs) == before


def test_changed_inventory():
    old = {key('a'):0}
    with pytest.raises(ValueError, match='inventory'):
        classify_union(old, old, old, old, {key('b'):1}, lambda _: 'unresolved', True)
