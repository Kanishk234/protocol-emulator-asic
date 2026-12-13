"""Retained-state bounds must not classify emitted words or other instances."""
import pytest
from phase4_bs_bound_review import classify
from phase4_full_pin_constant_review import SCOPES


@pytest.mark.parametrize('signal,reason',[
    ('w[15]:0->1','proved_retained_bitsync_word_bound'),('wn[4]:1->0','proved_retained_bitsync_word_bound'),
    ('q_clash:0->1','proved_native_queue_load_dequeue_exclusion'),('w1[15]:0->1',None),
    ('wn1[4]:0->1',None),('st_clash:0->1',None)])
def test_exact_retained_state_and_queue_scope(signal,reason):
    f,h,page=SCOPES['bs'];meta=dict(f=f,h=h,page=page,o=signal)
    assert classify(meta)==reason
    meta['h']='tb_chip.u_chip.g_unit[*].u_unit.g_bs.u_bs'
    assert classify(meta) is None
