"""Reject incorrect finite native L1/SRAM/controller observations."""
import pytest
from phase4_i2c_native_controller import validate_native
from phase4_i2c_advance_read import READS


def witness(bit):
    wire=[dict(active=1,controller_bit=bit) for _ in range(31)]
    native=[]
    for i in range(31):
        native.append(dict(done=int(i>=28),controller_done=int(i==30),memory_en=0,memory_we=0,
            memory_addr=0,memory_data=0,tnow=i+1,memory_debug_regs=0x000000ff00ff0001,
            memory_debug_state=(0 if bit else 6) if i==30 else 7,memory_debug_flags=0,
            memory_debug_pending=0,memory_debug_rpc=304,memory_debug_rir_valid=0))
    for i,(address,data) in enumerate(READS):
        native[i*4].update(memory_en=1,memory_addr=address)
        native[i*4+1]['memory_data']=data
    return wire,native


@pytest.mark.parametrize('bit',[0,1])
def test_real_native_controller_endpoint_alternatives(bit):
    w,n=witness(bit);r=validate_native(w,n)
    assert r['state']==('M_IDLE' if bit else 'M_ADVANCE') and len(r['reads'])==7


@pytest.mark.parametrize('fault',['write','grant','data','missing_access','not_ready','pointer','state','pending','rpc'])
def test_native_controller_corruption_rejected(fault):
    w,n=witness(1)
    if fault=='write':n[0]['memory_we']=1
    elif fault=='grant':n[0]['tnow']=2
    elif fault=='data':n[1]['memory_data']^=1
    elif fault=='missing_access':n[0]['memory_en']=0
    elif fault=='not_ready':n[28]['memory_debug_state']=6
    elif fault=='pointer':n[-1]['memory_debug_regs']^=1
    elif fault=='state':n[-1]['memory_debug_state']=6
    elif fault=='pending':n[-1]['memory_debug_pending']=1
    else:n[-1]['memory_debug_rpc']=303
    with pytest.raises(ValueError):validate_native(w,n)
