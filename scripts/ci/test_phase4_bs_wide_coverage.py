"""Fail closed on incomplete frame words, verdicts, clocks and native metadata."""
import pytest
from phase4_bs_wide_coverage import expected,validate_collector,review


def witness():return dict(expected(2047,0,1),source_sha256={'native':'hash'})


def test_complete_long_frame_witness():validate_collector(witness(),2047,0,1,{'native':'hash'})


@pytest.mark.parametrize('fault',['length','encoded','order','bits','word','verdict','clock','takes','source','boolean'])
def test_wrong_native_outcomes_rejected(fault):
    data=witness()
    if fault in ['length','encoded','order']:data[fault]^=1
    elif fault=='bits':data['bits'][5]^=1
    elif fault=='word':data['publications'][0][2]^=1
    elif fault=='verdict':data['publications'][-1][1]=0
    elif fault=='clock':data['publications'][0][0]+=1
    elif fault=='takes':data['takes'].pop()
    elif fault=='source':data['source_sha256']={}
    else:data['order']=True
    with pytest.raises(ValueError):validate_collector(data,2047,0,1,{'native':'hash'})


def point(name):return tuple(sorted(dict(f='src/trw_pin_bs.v',h='native',l='1',n='1',t='toggle',page='native',o=name+':0->1').items()))


def test_disjoint_union_retains_raw_unknown():
    a,b,c=map(point,'abc');old=dict.fromkeys([a,b,c],0);saved=old.copy()
    r=review(old,{**old,a:1},{**old,a:3,b:2},lambda m:'unresolved')
    assert r['classifications']['observed_wide_frames_additional']==1 and r['remaining_unresolved']==1 and old==saved


def test_contradictory_source_explanation_rejected():
    a=point('a')
    with pytest.raises(ValueError):review({a:0},{a:0},{a:1},lambda m:'constant')


def test_changed_native_metadata_rejected():
    a,b=map(point,'ab')
    with pytest.raises(ValueError):review({a:0},{a:0},{b:1},lambda m:'unresolved')
