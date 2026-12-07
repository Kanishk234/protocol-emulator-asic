"""Reject incomplete native cursor observations and overlapping accounting."""
import pytest
from phase4_wide_cursor_coverage import expected,validate_collector,review


def witness():
    delay,takes=expected('level',0)
    return dict(full=False,kind='level',pattern=0,delay=delay,checks=300,takes=takes,source_sha256={'native':'hash'})


def test_complete_native_cursor_observations():validate_collector(witness(),False,'level',0,{'native':'hash'})


@pytest.mark.parametrize('field,value',[('full',True),('kind','gap'),('pattern',1),('pattern',False),('delay',0),('checks',299),('takes',[]),('source_sha256',{})])
def test_wrong_or_incomplete_outcomes_rejected(field,value):
    data=witness();data[field]=value
    with pytest.raises(ValueError):validate_collector(data,False,'level',0,{'native':'hash'})


def point(name):return tuple(sorted(dict(f='native',h='native',l='1',n='1',t='toggle',page='native',o=name+':0->1').items()))


def test_union_once_and_retains_unresolved():
    a,b,c=map(point,'abc');old=dict.fromkeys([a,b,c],0)
    result=review(old,{**old,a:1},{**old,a:3,b:2},lambda m:'unresolved',lambda m:False)
    assert result['observed_union']==2 and result['remaining_unresolved']==1 and old==dict.fromkeys([a,b,c],0)


@pytest.mark.parametrize('fault',['identity','source','proof','overlap'])
def test_wrong_identity_or_contradictory_explanation_rejected(fault):
    a,b=map(point,'ab');old={a:0};new={a:1};source=lambda m:'unresolved';proof=lambda m:False
    if fault=='identity':new={b:1}
    elif fault=='source':source=lambda m:'constant'
    elif fault=='proof':proof=lambda m:True
    else:source=lambda m:'constant';proof=lambda m:True
    with pytest.raises(ValueError):review(old,old,new,source,proof)
