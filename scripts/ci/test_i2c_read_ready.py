"""Readiness keeps native implementation and all prior safety oracles."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_read_followup import prepare as followup
from formal_i2c_read_ready import prepare,PROPERTY


def test_ready_proof_retains_prior_oracles_and_adds_late_ack_covers(tmp_path):
    a=tmp_path/'old';b=tmp_path/'ready';followup(a);prepare(b)
    original=(a/'service.sv').read_text();text=(b/'service.sv').read_text()
    for expression in re.findall(r'assert\((.*?)\);',original,re.S):
        assert 'assert('+expression+');' in text
    for name in ['trw_lane.v','trw_alu.v','memory_slots.hex','memory_regs.hex','memory_k.hex']:
        assert (a/name).read_bytes()==(b/name).read_bytes()
    assert text.count('cover(complete && queued_ack')==2
    assert text.count('cover(complete && saw_idle_ready')==2
    assert 'assume(' not in PROPERTY
    assert 'assert(native_return);' in PROPERTY and 'assert(memory_take[1]);' in PROPERTY
    assert '(pending ? token : unavailable_heads[35:18])' in text
