import copy
import pytest
from phase4_i2c_memory_refinement import validate
from test_phase4_i2c_advance_read import witness as native_witness


def witness():
    native=[dict(active=1,complete=0,memory_en=0,memory_we=0,rotation=(i+1)%4) for i in range(8)]+native_witness()
    native.append(dict(native[-1],rotation=2))
    interface=[dict(active=1,complete=r['complete'],stage=sum(t<i for t in [1,4]),
        pending=int(i in [1,4]),memory_take=int(i in [1,4]),memory_valid=int(i>=6),
        memory_seq=int(i>=6),bridge_returned=int(i==len(native)-1)) for i,r in enumerate(native)]
    return native,interface


def test_actual_native_refinement_endpoint():
    n,i=witness();r=validate(n,i);assert r['native_return_clocks']==32 and r['first_response_latency_clocks']==2


def test_release_alternative_is_checked_at_actual_cover():
    n,i=witness();n[-1]['release_mask']=1
    r=validate(n,i);assert r['released'] is False and r['released_at_cover'] is True


def test_wrong_reply_sequence_rejected():
    n,i=witness();i[10]['memory_seq']=0
    with pytest.raises(ValueError,match='response timing'):validate(n,i)


def test_late_first_reply_rejected():
    n,i=witness();i[6]['memory_valid']=0
    with pytest.raises(ValueError,match='response timing'):validate(n,i)


def test_wrong_sram_return_rejected():
    n,i=witness();n[9]['memory_data']^=1
    with pytest.raises(ValueError,match='SRAM'):validate(n,i)


def test_missing_return_cover_rejected():
    n,i=witness();i[-1]['bridge_returned']=0
    with pytest.raises(ValueError,match='completed refinement'):validate(n,i)


def test_stage_cannot_advance_without_take():
    n,i=witness();i[3]['stage']=2
    with pytest.raises(ValueError,match='native take'):validate(n,i)


def test_late_native_return_rejected():
    n,i=witness();nr=[];ir=[]
    for k in range(12):
        r=copy.deepcopy(n[35]);r['rotation']=(k+1)%4;nr.append(r)
        ir.append(copy.deepcopy(i[35]))
    n[36:36]=nr;i[36:36]=ir
    with pytest.raises(ValueError,match='within40'):validate(n,i)
