"""Universal state facts map only to the checked native U0 BS identity."""
import pytest
from phase4_chip_bs_bound_review import INSTANCE,classify


@pytest.mark.parametrize('signal,expected',[
    ('w[15]:0->1','proved_retained_bitsync_word_bound'),('wn[4]:1->0','proved_retained_bitsync_word_bound'),
    ('q_clash:1->0','proved_native_queue_load_dequeue_exclusion'),('w1[15]:0->1',None),
    ('wn1[4]:0->1',None),('st_clash:0->1',None)])
def test_exact_bs_source_state_and_chip_scope(signal,expected):
    f,h,page=INSTANCE;meta=dict(f=f,h=h,page=page,o=signal)
    assert classify(meta)==expected
    for other in [h.replace('[0]','[*]'),h.replace('[0]','[1]'),'tb_pin.u_unit.g_bs.u_bs']:
        meta['h']=other;assert classify(meta) is None
