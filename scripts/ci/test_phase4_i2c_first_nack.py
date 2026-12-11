"""Reject incorrect native first-NACK access, reply and admission evidence."""
import pytest
from phase4_i2c_first_nack import validate
from test_phase4_i2c_read_followup import witness as followup


def witness(late=False,released=False):
    rows=followup()[:33]
    ready=dict(debug_regs=0x000000ff00ff0001,debug_state=7,debug_flags=0,debug_rpc=304,debug_rir_valid=0)
    rows[32].update(ready)
    if late:
        for r in rows:
            if r['stage']==2 and not r['memory_take']:r['pending']=0
        rows[32:32]=[dict(rows[32],pending=0,memory_take=0) for _ in range(4)]
    rows.append(dict(rows[-1],stage=3,pending=0,memory_take=0,complete=1,debug_state=0))
    first_ready=32
    for i,r in enumerate(rows):
        r.update(rotation=(i+1)%4,release_mask=int(released),queued_nack=int(not late and i>=2),
            expected_reply=int(i>=2),token=0x13009 if r['stage']==0 else 1,memory_load=0)
    extra=[dict(smt_step=i,model_state_present=True,rotation=r['rotation'],first_returned=int(i>=first_ready),
        saw_idle_ready=int(late and i>32),saw_ready_take=int(late and r['stage']==3),
        saw_unused_head=int(late and i>=3)) for i,r in enumerate(rows)]
    return rows,extra


@pytest.mark.parametrize('late',[False,True])
@pytest.mark.parametrize('released',[False,True])
def test_native_nack_admission_is_independent_of_reply_release(late,released):
    r,e=witness(late,released);d=validate(r,e)
    assert d['pointer']==1 and d['replies']==[255]
    assert d['actual_busy_queue']!=late and d['released_at_cover']==released


@pytest.mark.parametrize('fault',['extra_read','extra_reply_load','wrong_nack','wrong_data','write',
    'wrong_pointer','not_idle','ready_stall','missing_take','fake_queue'])
def test_incorrect_native_nack_evidence_is_rejected(fault):
    r,e=witness(True)
    if fault=='extra_read':r[-1]['memory_en']=1
    elif fault=='extra_reply_load':r[-1]['memory_load']=1
    elif fault=='wrong_nack':r[-2]['token']=0
    elif fault=='wrong_data':r[5]['memory_data']^=1
    elif fault=='write':r[4]['memory_we']=1
    elif fault=='wrong_pointer':r[-1]['debug_regs']^=1
    elif fault=='not_idle':r[-1]['debug_state']=7
    elif fault=='ready_stall':r[-2]['memory_take']=0
    elif fault=='missing_take':r[0]['memory_take']=0
    else:r[-1]['queued_nack']=1
    with pytest.raises(ValueError):validate(r,e)
