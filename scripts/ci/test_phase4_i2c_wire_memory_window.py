import pytest
from phase4_i2c_wire_memory_window import validate


def witness():
    return [dict(active=1,running=int(i<54),done=int(i==54),memory_take=int(i<2),
        heads=0x13009 if i==0 else 1,available=int(i<2),released=1,memory_seq=0,
        direction_age=max(0,i-2),ctrl_seen=int(i>0),direction_seen=int(i>1),
        delivered_inputs=min(i,2),is_read=1) for i in range(55)]


def test_actual_delivery_and_elapsed_window():
    r=validate(witness());assert r['delivered_tokens']==[0x13009,1] and r['direction_to_done_clocks']==53


def test_wrong_actual_ctrl_rejected():
    rows=witness();rows[0]['heads']=0x13002
    with pytest.raises(ValueError,match='delivery'):validate(rows)


def test_extra_available_input_rejected_without_take():
    rows=witness();rows[30]['available']=1
    with pytest.raises(ValueError,match='Extra'):validate(rows)


def test_false_timer_cannot_hide_short_actual_window():
    rows=witness()[:35];rows[-1].update(done=1,running=0,direction_age=100)
    with pytest.raises(ValueError,match='Short actual'):validate(rows)


def test_wrong_elapsed_timer_rejected():
    rows=witness();rows[30]['direction_age']=100
    with pytest.raises(ValueError,match='elapsed observer'):validate(rows)


def test_release_cannot_fall_without_sequence_change():
    rows=witness();rows[30]['released']=0
    with pytest.raises(ValueError,match='Nonmonotone'):validate(rows)


def test_sequence_change_permits_release_reset():
    rows=witness()
    for r in rows[30:]:r['memory_seq']=1
    rows[30]['released']=0
    assert validate(rows)['monotone_release']


def test_unknown_release_not_accepted():
    rows=witness();rows[30]['released']=None
    with pytest.raises(ValueError,match='Unknown'):validate(rows)
