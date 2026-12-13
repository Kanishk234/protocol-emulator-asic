"""The diagnostic must reproduce the missed synchronized edge and control."""
from copy import deepcopy
import pytest
from phase4_arbitration_wait_diagnostic import trace,validate


def test_actual_period50_stall_and_accepted_period124_control():
    rows=[trace(50),trace(124)];validate(rows)
    assert rows[0]['first_scl_rise']==149 and rows[0]['first_scl_wait_armed']==160
    assert rows[1]['first_scl_wait_armed']==170 and rows[1]['first_scl_rise']==171
    for field,value in [('arm_previous_synced_scl',0),('rival_falls',2),('final_wait',None)]:
        bad=deepcopy(rows);bad[0][field]=value
        with pytest.raises(ValueError,match='missed-edge diagnosis'):validate(bad)
