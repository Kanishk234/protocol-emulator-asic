"""Keep chip lean explanations exact and distinct from exercised/proved state."""
import copy
import pytest
from phase4_chip_lean_constant_review import CONTEXTS,lookup,review,context
from phase4_chip_state_review import normalized
import phase4_lean_constant_review as lean


def point(scope='unit',signal='carrier[0]',h=None,page=None,**extra):
    group=next(h for h,(name,_) in CONTEXTS.items() if name==scope)
    m=dict(f=lean.SCOPES[scope][0],h=h or group,page=page or CONTEXTS[group][1],l='100',n='17',o=signal+':0->1',t='toggle')
    m.update(extra);return tuple(sorted(m.items()))


def known_for(key):
    m=dict(key);scope=CONTEXTS[m['h']][0];m['h']=lean.SCOPES[scope][1];m['page']=lean.SCOPES[scope][2]
    return {tuple(sorted(m.items())):'masked_optional_field'}


@pytest.mark.parametrize('scope',['cfg','unit','tx'])
def test_only_reviewed_specializations_map(scope):
    key=point(scope);assert lookup(key,known_for(key))=='masked_optional_field'


@pytest.mark.parametrize('fault',['full','hierarchy','page','line','column','signal','direction','source'])
def test_other_metadata_never_inherits_explanation(fault):
    key=point();known=known_for(key);m=dict(key)
    if fault=='full':m['h']='tb_chip.u_chip.g_unit[0].u_unit'
    elif fault=='hierarchy':m['h']='other_chip.g_unit[*].u_unit'
    elif fault=='page':m['page']='v_toggle/trw_pin_unit__pi1'
    elif fault=='line':m['l']='101'
    elif fault=='column':m['n']='18'
    elif fault=='signal':m['o']='carrier[1]:0->1'
    elif fault=='direction':m['o']='carrier[0]:1->0'
    else:m['f']='src/other.v'
    assert lookup(tuple(sorted(m.items())),known) is None


def test_aggregate_once_no_raw_rewrite():
    key=point();old={key:0};saved=copy.deepcopy(old)
    result=review(old,old,old,known_for(key),set())
    assert result['aggregate_constant_explanations']==1 and result['remaining_unreviewed_zeros']==0
    assert old==saved and result['observed_union']==0


@pytest.mark.parametrize('run',[0,1,2])
def test_exercised_point_cannot_be_explained_as_zero(run):
    key=point();runs=[{key:0} for _ in range(3)];runs[run][key]=1
    with pytest.raises(ValueError,match='contradicts'):review(*runs,known_for(key),set())


def test_proof_state_never_double_counted_as_source():
    key=point('tx','ct[0]');old={key:0}
    with pytest.raises(ValueError,match='Overlapping'):review(old,old,old,known_for(key),{normalized(key)})


def test_changed_inventory():
    key=point();other=point(signal='carrier[1]')
    with pytest.raises(ValueError,match='inventory'):review({key:0},{key:0},{other:0},known_for(key),set())


def test_current_native_wiring_review():assert context()['core_mask']>0
