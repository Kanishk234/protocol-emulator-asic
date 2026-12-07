"""Reject false RX-word coverage credit and retain disjoint native accounting."""
import copy
import pytest
from phase4_rx_word_coverage import INPUTS,WORDS,validate_collector,classify_union
import phase4_lean_constant_review as lean


def collector(full=True,order=0):
    return dict(full=full,order=order,words=8,bits=128,payloads=WORDS.copy(),
        publications=[[146+128*i,0,w] for i,w in enumerate(WORDS)],
        source_sha256={n:'0'*64 for n in INPUTS})


@pytest.mark.parametrize('full',[False,True])
@pytest.mark.parametrize('order',[0,1])
def test_complete_checked_words(full,order):validate_collector(collector(full,order),full,order)


@pytest.mark.parametrize('fault',['partial','order','full','clock','data','tag','payload','missing_source','extra_source','bool_payload','bool_tag'])
def test_incomplete_or_wrong_observations(fault):
    d=collector()
    if fault=='partial':d['words']=7
    elif fault=='order':d['order']=True
    elif fault=='full':d['full']=1
    elif fault=='clock':d['publications'][0][0]+=1
    elif fault=='data':d['publications'][0][2]^=1
    elif fault=='tag':d['publications'][0][1]=2
    elif fault=='payload':d['payloads'].pop()
    elif fault=='missing_source':d['source_sha256'].pop(INPUTS[0])
    elif fault=='extra_source':d['source_sha256']['unknown.v']='0'*64
    elif fault=='bool_payload':d['payloads'][1]=False
    else:d['publications'][0][1]=False
    with pytest.raises(ValueError):validate_collector(d,True,0)


def key(signal,hierarchy=None):
    f,h,page=lean.SCOPES['tx']
    return tuple(sorted(dict(f=f,h=hierarchy or h,page=page,o=signal+':0->1',t='toggle').items()))


def test_union_explanations_are_disjoint_and_raw_counts_unchanged():
    old={key(n):v for n,v in [('a',0),('b',0),('constant',0),('ct[0]',0),('z',0),('hit',99)]}
    config={k:int(dict(k)['o'].startswith('a:')) for k in old}
    rx={k:int(dict(k)['o'].startswith(('a:','b:'))) for k in old}
    saved=copy.deepcopy((old,config,rx))
    result=classify_union(old,config,rx,lambda m:'constant' if m['o'].startswith('constant:') else 'unresolved',True)
    assert result['classifications']==dict(observed_config=1,observed_rx_additional=1,
        source_explanation=1,proved_disabled_state=1,unresolved=1)
    assert result['observed_union']==2 and result['remaining_unresolved']==1
    assert (old,config,rx)==saved


def test_inventory_mismatch_is_rejected():
    with pytest.raises(ValueError,match='inventory'):
        classify_union({key('a'):0},{key('a'):0},{key('b'):1},lambda _: 'unresolved',True)


def test_wildcard_component_cannot_receive_credit():
    k=key('ct[0]',hierarchy='chip.g_unit[*]')
    with pytest.raises(ValueError,match='Collapsed'):
        classify_union({k:0},{k:0},{k:0},lambda _: 'unresolved',True)
