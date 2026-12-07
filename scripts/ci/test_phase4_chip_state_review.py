"""Keep chip proof explanations at exact aggregate-record scope."""
import copy
import pytest
import phase4_chip_state_review as review
from phase4_lean_state_review import classify
import phase4_lean_constant_review as lean


def identity(h=review.GROUP,page=lean.SCOPES['tx'][2],signal='ct[0]',line='149'):
    return tuple(sorted(dict(f='src/trw_pin_tx.v',h=h,page=page,o=signal+':0->1',l=line,n='17',t='toggle').items()))


def known():return {review.normalized(identity(h=lean.SCOPES['tx'][1]))}


def test_aggregate_record_is_counted_once():
    key=identity();old={key:0};new={key:0};saved=copy.deepcopy((old,new))
    result=review.explain(old,new,known())
    assert result['native_direction_points']==1 and result['aggregate_proof_explanations']==1
    assert result['remaining_unreviewed_zeros']==0 and (old,new)==saved


@pytest.mark.parametrize('key',[identity(h='tb_chip.u_chip.g_unit[1].u_unit.u_tx'),
    identity(h='other.*'),identity(page='v_toggle/trw_pin_tx__F1_U1'),
    identity(signal='bt[0]'),identity(line='150')])
def test_other_contexts_are_not_credited(key):
    assert review.explain({key:0},{key:0},known())['aggregate_proof_explanations']==0


def test_observed_state_is_not_silently_explained_as_zero():
    key=identity()
    with pytest.raises(ValueError,match='contradicts'):review.explain({key:0},{key:1},known())


@pytest.mark.parametrize('fault',['mask','frac','cache','bench','tx_default'])
def test_changed_parameter_mapping_is_rejected(tmp_path,monkeypatch,fault):
    files=['src/trw_defs.vh','src/trw_chip.v','src/trw_pin_unit.v','src/trw_pin_tx.v','test_internal/chip/tb_chip.v']
    for name in files:
        p=tmp_path/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes((review.ROOT/name).read_bytes())
    if fault=='mask':name,old,new='src/trw_defs.vh',"`define TRW_PC_UNITS_PULSE 4'b0001","`define TRW_PC_UNITS_PULSE 4'b0011"
    elif fault=='frac':name,old,new='src/trw_pin_unit.v','parameter FRAC = 8','parameter FRAC = 4'
    elif fault=='cache':name,old,new='src/trw_chip.v','.USE_MERGED_LEVEL(1), .USE_LEVEL_CACHE(1)','.USE_MERGED_LEVEL(1), .USE_LEVEL_CACHE(0)'
    elif fault=='bench':name,old,new='test_internal/chip/tb_chip.v','trw_chip u_chip (','trw_chip #(.NU(2)) u_chip ('
    else:name,old,new='src/trw_pin_tx.v','parameter FULL = 0,','parameter FULL = 1,'
    p=tmp_path/name;text=p.read_text();assert text.count(old)==1;p.write_text(text.replace(old,new))
    monkeypatch.setattr(review,'ROOT',tmp_path)
    with pytest.raises(ValueError):review.check_context()


def test_current_parameter_mapping():review.check_context()
