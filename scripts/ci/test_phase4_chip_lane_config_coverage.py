"""Reject incomplete chip store observations and false aggregate coverage credit."""
import copy
import pytest
from phase4_chip_lane_config_coverage import inputs,validate_collector,review
from phase4_chip_state_review import GROUP,normalized


def collector():
    return dict(bursts=130,word_writes=520,checks=524,slot_bits=53,lanes=2,
        slots_per_lane=12,constants_per_lane=4,source_sha256={name:'0'*64 for name in inputs()})


def key(signal,h='tb_chip.u_chip.g_lane[*].u_lane'):
    return tuple(sorted(dict(f='src/trw_lane.v',h=h,page='v_toggle/trw_lane',t='toggle',o=signal+':0->1').items()))


def test_complete_observations():validate_collector(collector(),inputs())


@pytest.mark.parametrize('field',['bursts','word_writes','checks','slot_bits','lanes','slots_per_lane','constants_per_lane'])
def test_partial_or_wrong_parameter(field):
    d=collector();d[field]-=1
    with pytest.raises(ValueError):validate_collector(d,inputs())


def test_boolean_count():
    d=collector();d['lanes']=True
    with pytest.raises(ValueError):validate_collector(d,inputs())


def test_missing_source():
    d=collector();d['source_sha256'].pop(inputs()[0])
    with pytest.raises(ValueError):validate_collector(d,inputs())


def test_aggregate_counted_once_without_raw_changes():
    old={key(n):0 for n in ['a','b','c']}
    pin={key('a'):2,key('b'):0,key('c'):0};lane={key('a'):1,key('b'):3,key('c'):0}
    before=copy.deepcopy((old,pin,lane));r=review(old,pin,lane,set())
    assert r['observed_union']==2 and r['observed_lane_config_additional']==1
    assert r['remaining_unreviewed_zeros']==1 and (old,pin,lane)==before


def test_changed_native_identity():
    old={key('a'):0}
    with pytest.raises(ValueError,match='inventory'):review(old,old,{key('b'):1},set())


def test_observation_cannot_keep_zero_state_explanation():
    k=key('ct[0]',GROUP);old={k:0}
    with pytest.raises(ValueError,match='contradicts'):review(old,old,{k:1},{normalized(k)})
