"""Reject incomplete or incomparable directed configuration coverage."""
import copy
import pytest
from phase4_pin_config_coverage import COMMON, EXTRA, validate_collector, merge_review


def collector(full=True):
    n=307 if full else 119
    return dict(full=full,writes=201,checks=1206,stored_bits=n,rising_bits=n,falling_bits=n,
                source_sha256={name:'0'*64 for name in COMMON+EXTRA})


@pytest.mark.parametrize('full',[False,True])
def test_complete_bounded_observations_are_accepted(full):
    validate_collector(collector(full),full)


@pytest.mark.parametrize('field',['writes','checks','stored_bits','rising_bits','falling_bits'])
@pytest.mark.parametrize('full',[False,True])
def test_partial_checked_vectors_are_rejected(field,full):
    data=collector(full);data[field]-=1
    with pytest.raises(ValueError,match='Incomplete checked'):validate_collector(data,full)


@pytest.mark.parametrize('defect',['missing','extra','wrong_parameter','boolean_count'])
def test_missing_bindings_or_wrong_parameters_fail_closed(defect):
    data=collector()
    if defect=='missing':data['source_sha256'].pop(COMMON[0])
    elif defect=='extra':data['source_sha256']['unreviewed.py']='0'*64
    elif defect=='wrong_parameter':data['full']=False
    else:data['writes']=True
    with pytest.raises(ValueError):validate_collector(data,True)


def identity(name='x',hierarchy='tb_pin.u_unit'):
    return tuple(sorted(dict(f='src/trw_pin_unit.v',h=hierarchy,page='v_toggle/unit',o=name+':0->1',t='toggle').items()))


def test_inventory_changes_cannot_receive_comparison_credit():
    with pytest.raises(ValueError,match='inventory'):
        merge_review({identity():0},{identity('other'):1},lambda _: 'unresolved')


def test_collapsed_instances_cannot_receive_component_credit():
    key=identity(hierarchy='tb_pin.g_unit[*]')
    with pytest.raises(ValueError,match='Collapsed'):
        merge_review({key:0},{key:1},lambda _: 'unresolved')


def test_observations_and_explanations_are_disjoint_and_inputs_preserved():
    old={identity('a'):0,identity('b'):0,identity('c'):0,identity('d'):4}
    new={identity('a'):1,identity('b'):0,identity('c'):0,identity('d'):0}
    saved=copy.deepcopy(old),copy.deepcopy(new)
    result=merge_review(old,new,lambda m:'constant' if m['o'].startswith(('a:','b:')) else 'unresolved')
    assert result['classifications']==dict(newly_observed=1,constant=1,unresolved=1)
    assert result['baseline_zero_directions']==3 and not result['baseline_zero_review_complete']
    assert old==saved[0] and new==saved[1]
