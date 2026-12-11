"""Reject invalid extended wire/service interface facts."""
import pytest
from phase4_i2c_controller_window import validate_cut
from test_phase4_i2c_controller_response import witness as controller


def witness(bit):
    wire=controller(bit);takes=[i for i,r in enumerate(wire) if r['memory_take']]
    first,direction,last=takes
    # First wire byte ends in the low tail before the controller sample.
    first_done=last-6
    window=[];extra=[]
    for i,r in enumerate(wire):
        window.append(dict(active=1,running=int(not r['controller_done']),done=int(i>=first_done),
            memory_take=r['memory_take'],heads=r['head3'],available=r['memory_take'],released=1,
            memory_seq=int(i>direction+1),direction_age=max(0,min(127,i-direction-1)),
            direction_seen=int(i>direction),delivered_inputs=2 if i>direction else int(i>first),is_read=1))
        extra.append(dict(input_gap=3 if i>first+2 else 0,available=r['memory_take']<<3))
    return window,wire,extra


@pytest.mark.parametrize('bit',[0,1])
def test_controller_cut_both_choices(bit):
    w,c,e=witness(bit);r=validate_cut(w,c,e)
    assert r['ctrl_direction_gap']>=2 and r['observer_age_at_controller_take']>=48


@pytest.mark.parametrize('fault',['memory_i0','spacing','age','release','extra_input'])
def test_false_cut_facts_rejected(fault):
    w,c,e=witness(0);takes=[i for i,r in enumerate(w) if r['memory_take']]
    if fault=='memory_i0':e[30]['available']|=4
    elif fault=='spacing':e[takes[-1]]['input_gap']=0
    elif fault=='age':w[takes[-1]]['direction_age']=0
    elif fault=='release':w[takes[-1]]['released']=0
    else:w[takes[1]+5]['available']=1
    with pytest.raises(ValueError):validate_cut(w,c,e)
