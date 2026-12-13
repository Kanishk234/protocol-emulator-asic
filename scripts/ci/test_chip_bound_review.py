"""Chip source explanations must preserve exact aggregate and full/lean scope."""
import pytest
from phase4_chip_bound_review import ALIASES,classify
import phase4_full_pin_constant_review as full


def point(alias,signal):
    source,hierarchy,page=alias
    return dict(f=source,h=hierarchy,page=page,o=signal)


@pytest.mark.parametrize('kind,signal,expected',[
    ('full_unit','rx_tag[0]:0->1',None), # BITSYNC ERR remains possible.
    ('lean_unit','rx_tag[0]:0->1','ordinary_or_no_bitsync_tag_zero_bit'),
    ('full_tx','pl_zero:1->0',None), # PULSE state is enabled here.
    ('lean_tx','pl_zero:1->0','proved_pt_ps_zero_implies_pl_zero_one'),
    ('full_tx','q_sub_m1[12]:1->0','unsigned_subtract_constant_one'),
    ('full_tx','q_sub_m1[12]:0->1',None),
    ('rx','fw[15]:0->1','proved_native_retained_framing_bound'),
    ('rx','fw[14]:0->1',None)])
def test_exact_bit_direction_and_feature_scope(kind,signal,expected):
    names={('pin-full','unit'):'full_unit',('pin-lean','unit'):'lean_unit',
           ('pin-full','tx'):'full_tx',('pin-lean','tx'):'lean_tx',('pin-full','rx'):'rx'}
    alias=next(k for k,v in ALIASES.items() if names.get(v)==kind)
    assert classify(point(alias,signal),full.rules())==expected


def test_shared_rx_record_is_not_expanded_to_individual_units():
    alias=next(k for k,v in ALIASES.items() if v==('pin-full','rx'))
    meta=point(alias,'fc[4]:1->0');meta['h']=meta['h'].replace('[*]','[1]')
    assert classify(meta,full.rules()) is None
    meta=point(alias,'fc[4]:1->0');meta['page']='unreviewed_page'
    assert classify(meta,full.rules()) is None
