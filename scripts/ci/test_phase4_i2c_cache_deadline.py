"""A service deadline needs actual returned state within the observed clocks."""
import copy
import pytest
from phase4_i2c_cache_deadline import validate
from test_phase4_i2c_read_followup import witness as followup


def witness():
    rows=followup()
    returns=[i for i,r in enumerate(rows) if r['stage'] in [2,3] and r['memory_take']==1]
    assert len(returns)==2
    for number,index in enumerate(returns,1):
        rows[index].update(debug_regs=0x000000ff00ff0000+number,debug_state=7,
                           debug_rpc=304,debug_rir_valid=0,debug_flags=0)
    return rows


def test_independent_deadline_uses_real_take_and_return_clocks():
    assert validate(witness())['observed_return_latencies_clocks']==[31,32]


def test_short_budget_is_rejected():
    with pytest.raises(ValueError,match='exceeds'):validate(witness(),30)


def test_missing_first_return_is_rejected():
    rows=witness();rows[32]['debug_rpc']=303
    with pytest.raises(ValueError,match='Missing actual'):validate(rows)


def test_late_return_cannot_be_hidden_by_final_endpoint():
    rows=witness();extra=[]
    for i in range(12):
        row=copy.deepcopy(rows[31]);row['rotation']=(i+1)%4;extra.append(row)
    rows[32:32]=extra
    with pytest.raises(ValueError,match='exceeds'):validate(rows)
