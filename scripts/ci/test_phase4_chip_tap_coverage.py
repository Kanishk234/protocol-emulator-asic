"""Reject incomplete tap witnesses and coverage identity/explanation conflicts."""
import copy
import pytest
from phase4_chip_tap_coverage import EXPECTED,validate_collector,review


@pytest.mark.parametrize('field',list(EXPECTED))
def test_missing_native_observation_rejected(field):
    data=copy.deepcopy(EXPECTED);data['source_sha256']={'native':'hash'};data.pop(field)
    with pytest.raises(ValueError):validate_collector(data,{'native':'hash'})


def test_boolean_counter_and_changed_sources_rejected():
    data=copy.deepcopy(EXPECTED);data['source_sha256']={};data['steps']=True
    with pytest.raises(ValueError):validate_collector(data,{})
    data['steps']=257
    with pytest.raises(ValueError):validate_collector(data,{'native':'hash'})


def test_complete_native_observations_accepted():
    data=copy.deepcopy(EXPECTED);data['source_sha256']={'native':'hash'}
    validate_collector(data,{'native':'hash'})


def point(name):return tuple(sorted(dict(f='src/trw_chip.v',h='tb_chip.u_chip',page='v_toggle/trw_chip',o=name+':0->1',l='1',n='1',t='toggle').items()))


def test_union_disjoint_no_double_count_or_raw_mutation():
    a,b,c,d,e=[point(x) for x in 'abcde'];old=dict.fromkeys([a,b,c,d,e],0);saved=old.copy()
    pin={**old,a:3};lane={**old,a:5,b:1};tap={**old,a:9,c:2}
    result=review(old,pin,lane,tap,{d},{e})
    assert result['observed_union']==3 and result['observed_tap_additional']==1
    assert result['remaining_unreviewed_zeros']==0 and old==saved


@pytest.mark.parametrize('kind',['identity','source','proof','overlap'])
def test_stale_identity_and_contradictory_explanation_rejected(kind):
    a,b=point('a'),point('b');old={a:0,b:0};tap={a:1,b:0}
    source,proof=set(),set()
    if kind=='identity':tap={a:1,point('other'):0}
    elif kind=='source':source={a}
    elif kind=='proof':proof={a}
    else:source=proof={b}
    with pytest.raises(ValueError):review(old,old,old,tap,source,proof)
