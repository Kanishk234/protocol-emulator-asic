"""Reject incomplete timer observations and duplicate native coverage credit."""
import copy
import pytest
from phase4_full_timer_coverage import INPUTS,validate_collector,review
from test_phase4_rx_word_coverage import key


def collector(kind='carrier',value=512):
    return dict(kind='carrier' if kind=='carrier' else 'pulse_prefix_restart',
        **({'carrier':value,'checks':56,'takes':[[10,1,6144],[11,1,4128]]} if kind=='carrier' else {'ticks':value,'checks':50,'takes':[[10,0,0]]}),
        source_sha256={name:'0'*64 for name in INPUTS})


@pytest.mark.parametrize('kind,value',[('carrier',512),('pulse',4095)])
def test_complete(kind,value):validate_collector(collector(kind,value),kind,value)


@pytest.mark.parametrize('fault',['checks','setting','boolean_setting','tag','boolean_take','source','kind'])
def test_wrong_or_partial(fault):
    d=collector()
    if fault=='checks':d['checks']=55
    elif fault=='setting':d['carrier']=1024
    elif fault=='boolean_setting':d['carrier']=True
    elif fault=='tag':d['takes'][0][1]=0
    elif fault=='boolean_take':d['takes'][0][1]=True
    elif fault=='source':d['source_sha256'].pop(INPUTS[0])
    else:d['kind']='unrecognized'
    with pytest.raises(ValueError):validate_collector(d,'carrier',512)


def test_union_preserves_counts_and_prevents_overlap():
    old={key(n):0 for n in ['a','b','c','d','e','constant','z']}
    runs=[{k:int(dict(k)['o'].startswith(prefix)) for k in old} for prefix in [('a:',),('b:',),('c:',),('d:',),('a:','e:')]]
    before=copy.deepcopy((old,runs))
    result=review(old,*runs,lambda m:'constant' if m['o'].startswith('constant:') else 'unresolved')
    assert result['observed_union']==5 and result['remaining_unresolved']==1
    assert result['classifications']['observed_timers_additional']==1
    assert (old,runs)==before


def test_changed_inventory():
    old={key('a'):0}
    with pytest.raises(ValueError,match='inventory'):review(old,old,old,old,old,{key('b'):1},lambda _:'unresolved')


def test_wildcard_component_credit_is_rejected():
    old={key('ct[0]',hierarchy='chip.g_unit[*]'):0}
    with pytest.raises(ValueError,match='Collapsed'):review(old,old,old,old,old,old,lambda _:'unresolved')
