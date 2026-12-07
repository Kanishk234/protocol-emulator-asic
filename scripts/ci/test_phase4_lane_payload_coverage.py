"""Reject incomplete lane observations, changed identities and false toggle credit."""
import copy
import pytest
from phase4_lane_payload_coverage import INPUTS, validate_collector, review
from phase4_lane_constant_review import SCOPES


def collector():
    return dict(host_checks=20, forwards=960, constants=1440,
        source_sha256={name:'0'*64 for name in INPUTS})


def key(signal, wildcard=False):
    f,h,page = SCOPES['lane']
    return tuple(sorted(dict(f=f,h='chip.*' if wildcard else h,page=page,t='toggle',o=signal+':0->1').items()))


def test_complete_observations(): validate_collector(collector())


@pytest.mark.parametrize('fault',['host','forward','constant','boolean','source'])
def test_incomplete_observations(fault):
    data = collector()
    if fault=='host': data['host_checks']=19
    elif fault=='forward': data['forwards']=959
    elif fault=='constant': data['constants']=1439
    elif fault=='boolean': data['host_checks']=True
    else: data['source_sha256'].pop(INPUTS[0])
    with pytest.raises(ValueError): validate_collector(data)


def test_disjoint_accounting_retains_original_counts():
    old = {key('regs[15]'):0, key('out_tok[35]'):0, key('load_full'):0, key('hit'):9}
    new = {key('regs[15]'):5, key('out_tok[35]'):0, key('load_full'):0, key('hit'):0}
    before=copy.deepcopy((old,new)); result=review(old,new)
    assert result['classifications']==dict(observed_payloads=1,unresolved=1,enabled_assertion_failure_diagnostic=1)
    assert result['baseline_zero_directions']==3 and (old,new)==before


def test_changed_counter_identity():
    with pytest.raises(ValueError,match='inventory'): review({key('a'):0},{key('b'):1})


def test_wildcard_is_rejected():
    data={key('regs[0]',wildcard=True):0}
    with pytest.raises(ValueError,match='Collapsed'): review(data,data)
