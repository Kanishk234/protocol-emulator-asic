"""Reject incomplete passive pad evidence and false component coverage credit."""
import copy
import pytest
from phase4_pad_input_coverage import INPUTS, PATTERNS, validate_collector, classify_union
from test_phase4_rx_word_coverage import key


def collector(full=True):
    return dict(full=full, observations=[[9+6*i, v] for i, v in enumerate(PATTERNS)],
        source_sha256={name: '0'*64 for name in INPUTS})


@pytest.mark.parametrize('full', [False, True])
def test_complete_observations(full):
    validate_collector(collector(full), full)


@pytest.mark.parametrize('fault', ['partial', 'pad', 'clock', 'boolean', 'parameter', 'source', 'extra'])
def test_wrong_observations(fault):
    data = collector()
    if fault == 'partial': data['observations'].pop()
    elif fault == 'pad': data['observations'][0][1] ^= 2
    elif fault == 'clock': data['observations'][0][0] += 1
    elif fault == 'boolean': data['observations'][1][1] = False
    elif fault == 'parameter': data['full'] = 1
    elif fault == 'source': data['source_sha256'].pop(INPUTS[0])
    else: data['source_sha256']['unknown.v'] = '0'*64
    with pytest.raises(ValueError): validate_collector(data, True)


def test_disjoint_accounting_preserves_raw_counts():
    old = {key(n): v for n, v in [('a',0),('b',0),('c',0),('constant',0),('ct[0]',0),('z',0),('hit',7)]}
    config = {k: int(dict(k)['o'].startswith('a:')) for k in old}
    rx = {k: int(dict(k)['o'].startswith(('a:', 'b:'))) for k in old}
    pads = {k: int(dict(k)['o'].startswith(('a:', 'b:', 'c:'))) for k in old}
    saved = copy.deepcopy((old, config, rx, pads))
    result = classify_union(old, config, rx, pads, lambda m: 'constant' if m['o'].startswith('constant:') else 'unresolved', True)
    assert result['classifications'] == dict(observed_config=1, observed_rx_additional=1,
        observed_pad_additional=1, source_explanation=1, proved_disabled_state=1, unresolved=1)
    assert result['observed_union'] == 3
    assert (old, config, rx, pads) == saved


@pytest.mark.parametrize('index', [0, 1, 2])
def test_mismatched_inventory(index):
    old = {key('a'): 0}; runs = [old.copy() for _ in range(3)]
    runs[index] = {key('b'): 1}
    with pytest.raises(ValueError, match='inventory'):
        classify_union(old, *runs, lambda _: 'unresolved', True)


def test_wildcard_instance_is_rejected():
    old = {key('pads[0]', hierarchy='chip.g_unit[*]'): 0}
    with pytest.raises(ValueError, match='Collapsed'):
        classify_union(old, old, old, old, lambda _: 'unresolved', True)
