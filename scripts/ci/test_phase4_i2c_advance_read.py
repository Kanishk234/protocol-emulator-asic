"""Reject incomplete or corrupted native advance-read witnesses."""
import copy
import pytest
from phase4_i2c_advance_read import READS,validate


def witness():
    rows=[]
    for address,data in READS:
        rows.append(dict(active=1,complete=0,memory_en=1,memory_we=0,
                         memory_addr=address,memory_data=0,rotation=1))
        rows.append(dict(active=1,complete=0,memory_en=0,memory_we=0,
                         memory_addr=0,memory_data=data,rotation=2))
        for phase in [3,0]:rows.append(dict(active=1,complete=0,memory_en=0,memory_we=0,rotation=phase))
    rows.append(dict(active=1,complete=1,memory_en=0,memory_we=0,rotation=1,
        debug_regs=0x000000ff00ff0001,debug_state=7,debug_flags=0,debug_rpc=304,debug_rir_valid=0,release_mask=0))
    return rows


def test_exact_native_return_history_is_accepted():
    assert validate(witness())['routine_returned']


@pytest.mark.parametrize('fault',['empty','unfinished','data','address','write','grant','pointer','rpc','pending','release'])
def test_wrong_native_read_cannot_be_accepted(fault):
    rows=copy.deepcopy(witness())
    if fault=='empty':rows=[]
    elif fault=='unfinished':rows[-1]['complete']=0
    elif fault=='data':rows[1]['memory_data']^=1
    elif fault=='address':rows[0]['memory_addr']=3
    elif fault=='write':rows[0]['memory_we']=1
    elif fault=='grant':rows[0]['rotation']=0
    elif fault=='pointer':rows[-1]['debug_regs']^=1
    elif fault=='rpc':rows[-1]['debug_rpc']=303
    elif fault=='pending':rows[-1]['debug_rir_valid']=1
    else:rows[-1]['release_mask']=None
    with pytest.raises(ValueError):validate(rows)
