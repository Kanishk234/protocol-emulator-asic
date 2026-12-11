"""The deadline is an added native progress obligation, never an assumption."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_read_followup import prepare as followup
from formal_i2c_cache_deadline import DEADLINE,PROPERTY,prepare


def test_native_deadline_retains_original_oracles_and_requires_both_returns(tmp_path):
    a=tmp_path/'original';b=tmp_path/'deadline'
    followup(a);prepare(b)
    text=(b/'service.sv').read_text()
    restored=text.replace('cover(complete && completed_returns==2 && queued_ack','cover(complete && queued_ack').replace(PROPERTY+'\n','')
    assert restored==(a/'service.sv').read_text()
    assert f'if(return_pending) assert(service_age<={DEADLINE});' in text
    assert 'read_request=pending && memory_take[1]' in text
    assert 'if(read_request && return_pending) assert(native_return);' in text
    assert ".my_slot(rotation==1)" in text
    assert 'assume(service_age' not in text
    assert 'service_age<63' in text
