"""Native owner witness checks reject wrong ownership and broken routing."""
import pytest
from phase4_i2c_owner_witness import EXPECTED,validate_mux


def row():return dict(active=1,mux_owners=EXPECTED,mux_out=128,mux_oe=384,target_out=0,target_oe=1,target_low=1,guard_level=1,guard_oe=1,guard_pad=1)


def test_actual_owner_encoding_and_both_feedback_paths():
    result=validate_mux([row()]);assert result['sda_and_guard_routed'] and result['owner_map']==[[16,0],[15,1]]


@pytest.mark.parametrize('field,value',[('mux_owners',EXPECTED ^ (1<<24)),('mux_out',0),('mux_oe',128),('target_low',0),('guard_pad',0),('target_oe',None)])
def test_faulty_or_unknown_native_observation_rejected(field,value):
    data=row();data[field]=value
    with pytest.raises(ValueError):validate_mux([data])


def test_empty_and_missing_signals_rejected():
    with pytest.raises(ValueError):validate_mux([])
    data=row();data.pop('mux_out')
    with pytest.raises(ValueError):validate_mux([data])
