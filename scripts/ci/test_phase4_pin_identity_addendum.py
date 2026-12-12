"""Keep source explanations bounded to exact identities and constant directions."""
from pathlib import Path
import shutil
import pytest
import phase4_pin_identity_addendum as review
from phase4_coverage import ROOT


def point(group, name):
    scope=review.lean.SCOPES['tx'] if group=='pin-lean' else ('src/trw_pin_tx.v','tb_pin.u_unit.u_tx','v_toggle/trw_pin_tx__F1_U1')
    return dict(zip(['f','h','page'],scope),o=name)


@pytest.mark.parametrize('group',['pin-full','pin-lean'])
def test_subtract_identity_does_not_explain_variable_or_opposite_directions(group):
    assert review.classify(group,point(group,'q_sub_m1[12]:1->0'))=='unsigned_subtract_constant_one'
    for name in ['q_sub_m1[11]:1->0','q_sub_m1[17]:1->0','q_sub_m1[12]:0->1']:
        assert review.classify(group,point(group,name)) is None
    wrong=point(group,'q_sub_m1[12]:1->0');wrong['h']='tb_pin.*'
    assert review.classify(group,wrong) is None


def test_full_carrier_state_is_not_explained_by_lean_fixture():
    assert review.classify('pin-full',point('pin-full','carrier_active_q:0->1')) is None
    assert review.classify('pin-lean',point('pin-lean','carrier_active_q:0->1'))=='masked_carrier_state_after_reset'


def test_changed_delay_width_refuses_original_identity(tmp_path):
    for folder in ['src','test_internal/pin']:
        (tmp_path/folder).mkdir(parents=True,exist_ok=True)
    for name in ['trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_pin_cfg.v']:
        shutil.copyfile(ROOT/'src'/name,tmp_path/'src'/name)
    shutil.copyfile(ROOT/'test_internal/pin/tb_pin.v',tmp_path/'test_internal/pin/tb_pin.v')
    review.rules(tmp_path)
    p=tmp_path/'src/trw_pin_tx.v';s=p.read_text();assert 'wire [11:0] h_d' in s
    p.write_text(s.replace('wire [11:0] h_d','wire [12:0] h_d'))
    with pytest.raises(ValueError,match='changed pin identity anchor'):review.rules(tmp_path)
