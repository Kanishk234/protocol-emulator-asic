"""Reject missing evidence and scope leakage in the pin coverage review."""
import copy
import pytest
import phase4_fixed_pin_review as review


def meta(scope,signal,direction='0->1'):
    return dict(zip(('f','h','page'),scope),o=signal+':'+direction)


def test_exact_scope_and_storage_width():
    point=meta(review.full.SCOPES['rx'],'fw[15]')
    assert review.extra_reason(point,'pin-full')=='proved_rx_storage_bound'
    for field in ['f','h','page']:
        changed=dict(point);changed[field]+='other'
        assert review.extra_reason(changed,'pin-full') is None
    assert review.extra_reason(meta(review.full.SCOPES['rx'],'fw[14]'),'pin-full') is None
    assert review.extra_reason(meta(review.full.SCOPES['rx'],'fc[3]'),'pin-full') is None


def test_lean_only_explanation_does_not_transfer_to_full():
    point=meta(review.lean.SCOPES['unit'],'rx_tag[0]')
    assert review.extra_reason(point,'pin-lean')=='lean_merged_tag_lsb'
    assert review.extra_reason(point,'pin-full') is None


def test_unsigned_extension_explains_only_the_added_bit_in_exact_bs_scope():
    point=meta(review.full.SCOPES['bs'],'per[24]')
    assert review.extra_reason(point,'pin-full')=='explicit_unsigned_extension'
    assert review.extra_reason(point,'pin-lean') is None
    assert review.extra_reason(meta(review.full.SCOPES['bs'],'per[23]'),'pin-full') is None
    changed=dict(point);changed['h']='tb_chip.u_unit.g_bs.u_bs'
    assert review.extra_reason(changed,'pin-full') is None


def test_raw_direction_totals_retained():
    key=tuple(sorted(meta(('example.v','tb.unit','v_toggle/unit'),'x').items()))
    result=review.review({key:0},[{key:1}],'pin-full',lambda _: 'unresolved')
    assert result['native_direction_points']==result['baseline_zero_directions']==1
    assert result['classifications']=={'observed_directed':1}
    assert result['remaining_unresolved']==0


@pytest.mark.parametrize('fault',['inventory','wildcard','contradiction','no_data'])
def test_invalid_raw_evidence_rejected(fault):
    point=meta(review.full.SCOPES['rx'],'fw[15]')
    if fault=='wildcard':point['h']='tb.*'
    key=tuple(sorted(point.items()));data={key:0}
    if fault=='contradiction':data[key]=1
    if fault=='inventory':data={}
    with pytest.raises(ValueError):
        review.review({key:0},[] if fault=='no_data' else [data],'pin-full',lambda _: 'unresolved')


def collectors():
    return [dict(case=case,full=False,simulator='Verilator',source_sha256={'a':'hash'})
            for case in sorted(review.COMPLETION_CASES)]


def test_completion_inventory_and_bindings():
    checked=[]
    review.validate_collectors(collectors(),0,'verilator',checked.append)
    assert checked==[{'a':'hash'}]*10


@pytest.mark.parametrize('fault',['missing','duplicate','wrong_case','wrong_unit','wrong_simulator','missing_binding'])
def test_completion_evidence_rejected(fault):
    rows=copy.deepcopy(collectors())
    if fault=='missing':rows.pop()
    if fault=='duplicate':rows[0]=copy.deepcopy(rows[1])
    if fault=='wrong_case':rows[0]['case']='invented'
    if fault=='wrong_unit':rows[0]['full']=True
    if fault=='wrong_simulator':rows[0]['simulator']='Icarus Verilog'
    if fault=='missing_binding':rows[0]['source_sha256']={}
    with pytest.raises(ValueError):review.validate_collectors(rows,0,'verilator',lambda _: None)


def test_source_binding_rejection_propagates():
    def changed(_):raise ValueError('Changed source')
    with pytest.raises(ValueError,match='Changed source'):
        review.validate_collectors(collectors(),0,'verilator',changed)
