"""Reject incomplete lane evidence and preserve exact union identities."""
import copy
import pytest
from phase4_lane_slot_coverage import validate_collectors,review


def witness():
    action=dict(actions=1536,conditions=768,fired=192,blocked=576,source_sha256={'native':'hash'})
    routine=dict(cases=[dict(word=w,address=a,returned=True,stores=1,outputs=1,getk=w,ldih=65535,preemptions=1) for w,a in zip([65535,0,43690,21845],[320,448,256,384])],
        shifts=[dict(operation=o,encoded=e,result=r) for o,e,r in [('EXT',0,0),('EXT',255,1),('SHOR',0,42330),('SHOR',255,65535)]],reset_checked=True,source_sha256={'native':'hash'})
    return action,routine


def test_complete_checked_native_witness():validate_collectors(*witness(),{'native':'hash'})


@pytest.mark.parametrize('fault',['actions','conditions','fired','blocked','source','store','load','getk','ldih','preempt','reset','shift','boolean'])
def test_incomplete_or_wrong_outcomes_rejected(fault):
    action,routine=witness()
    if fault in action and fault!='source_sha256':action[fault]-=1
    elif fault=='source':routine['source_sha256']={}
    elif fault=='store':routine['cases'][0]['stores']=0
    elif fault=='load':routine['cases'][0]['outputs']=0
    elif fault=='getk':routine['cases'][0]['getk']=0
    elif fault=='ldih':routine['cases'][0]['ldih']=1023
    elif fault=='preempt':routine['cases'][0]['preemptions']=0
    elif fault=='reset':routine['reset_checked']=False
    elif fault=='shift':routine['shifts'][0]['result']=1
    elif fault=='boolean':action['fired']=True
    with pytest.raises(ValueError):validate_collectors(action,routine,{'native':'hash'})


def point(name):return tuple(sorted(dict(f='src/trw_lane.v',h='tb_lane.u_lane',l='1',n='1',t='toggle',page='v_toggle/trw_lane',o=name+':0->1').items()))


def test_union_additional_no_duplicate_and_retains_unknown():
    a,b,c=map(point,'abc');old=dict.fromkeys([a,b,c],0);saved=copy.deepcopy(old)
    result=review(old,{**old,a:2},{**old,a:3,b:1})
    assert result['observed_union']==2 and result['classifications']['observed_slot_fields_additional']==1
    assert result['remaining_unresolved']==1 and old==saved


def test_changed_native_identity_rejected():
    a,b=map(point,'ab')
    with pytest.raises(ValueError):review({a:0},{a:0},{b:1})
