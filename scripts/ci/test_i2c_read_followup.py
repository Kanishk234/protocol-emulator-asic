"""Check the queued-token proof fixture keeps native execution and backpressure."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_read_followup import READS,prepare


def test_native_followup_queues_ack_without_assuming_immediate_take(tmp_path):
    prepare(tmp_path/'native')
    text=(tmp_path/'native/service.sv').read_text()
    assert 'trw_lane memory_lane(' in text
    assert 'if(pending && memory_take[1]) begin' in text
    assert 'if(pending && stage<2) assert(memory_take[1]);' in text
    assert 'if(pending) begin\n                    assert(memory_take[1]);' not in text
    assert 'stage==4 && reads==14 && debug_state==0' in text
    assert 'cover(complete && queued_ack && expected_replies==2' in text
    assert 'pending && stage==2 && !memory_take[1] && debug_flags[3]' in text
    assert READS[:7]==[2,299,300,301,302,33,303]
    assert READS[7:]==[2,299,300,301,302,34,303]
    assert 'assume(memory_take' not in text
    assert 'proof: mode prove' in (tmp_path/'native/proof.sby').read_text()
