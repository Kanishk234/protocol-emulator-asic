"""Preserve exact native long-period evidence and disjoint coverage unions."""
import pytest
from phase4_long_period_coverage import validate_collector,extend


def witness():return dict(full=False,period=0xffffff,checks=270,takes=[[10,0,3]],source_sha256={'native':'hash'})


def test_complete_prefix_observation():validate_collector(witness(),False,0xffffff,{'native':'hash'})


@pytest.mark.parametrize('field,value',[('full',True),('period',0),('checks',269),('checks',True),('takes',[[11,0,3]]),('source_sha256',{}),('period',True)])
def test_wrong_parameter_command_checks_or_sources_rejected(field,value):
    data=witness();data[field]=value
    with pytest.raises(ValueError):validate_collector(data,False,0xffffff,{'native':'hash'})


def point(name):return tuple(sorted(dict(f='src/trw_pin_tx.v',h='native',o=name+':0->1',l='1',n='1',t='toggle',page='native').items()))


def test_union_does_not_duplicate_or_rewrite():
    a,b,c=map(point,'abc');old=dict.fromkeys([a,b,c],0);saved=old.copy()
    result=extend(old,{**old,a:3},{**old,a:4,b:1})
    assert result['additional_observations']==1 and result['observed_union']==2 and old==saved


def test_changed_native_metadata_rejected():
    a,b=map(point,'ab')
    with pytest.raises(ValueError):extend({a:0},{a:0},{b:1})
