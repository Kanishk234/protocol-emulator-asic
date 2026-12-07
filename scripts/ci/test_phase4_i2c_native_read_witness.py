"""Reject native memory histories that only happen to show an FF wire byte."""
import pytest
from phase4_i2c_native_read_witness import READS,validate_native


def frames():
    rows=[]
    base=dict(active=1,done=0,memory_en=0,memory_we=0,memory_addr=0,memory_data=0,
        memory_debug_regs=0x000000ff00ff0001,memory_debug_state=7,memory_debug_flags=0,memory_debug_rpc=304,memory_debug_rir_valid=0)
    for address,value in READS:
        rows.append(dict(base,memory_en=1,memory_addr=address))
        rows.append(dict(base,memory_data=value))
    rows[-1]['done']=1
    return rows


def test_actual_read_routine_history():
    result=validate_native(frames());assert result['one_clock_returns'] and result['pointer']==1 and result['routine_returned']


@pytest.mark.parametrize('fault',['write','address','data','pointer','state','busy','rpc','rir'])
def test_wrong_native_history_or_unfinished_routine_rejected(fault):
    rows=frames()
    if fault=='write':rows[0]['memory_we']=1
    elif fault=='address':rows[0]['memory_addr']=0
    elif fault=='data':rows[1]['memory_data']=0
    elif fault=='pointer':rows[-1]['memory_debug_regs']^=1
    elif fault=='state':rows[-1]['memory_debug_state']=6
    elif fault=='busy':rows[-1]['memory_debug_flags']=8
    elif fault=='rpc':rows[-1]['memory_debug_rpc']=303
    else:rows[-1]['memory_debug_rir_valid']=1
    with pytest.raises(ValueError):validate_native(rows)


def test_no_complete_endpoint_rejected():
    rows=frames();rows[-1]['done']=0
    with pytest.raises(ValueError):validate_native(rows)
