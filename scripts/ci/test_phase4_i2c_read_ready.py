import copy
import pytest
from phase4_i2c_read_ready import validate,cover_goals
from test_phase4_i2c_read_followup import witness as followup


def witness(late=False,released=False):
    rows=followup()
    ready=dict(debug_regs=0x000000ff00ff0001,debug_state=7,debug_flags=0,debug_rpc=304,debug_rir_valid=0)
    rows[32].update(ready)
    first=32;ack=32
    if late:
        for r in rows:
            r['queued_ack']=0
            if r['stage']==2 and not r['memory_take']:r['pending']=0
        rows[31].update(ready)
        extra=[dict(rows[31],rotation=(i+1)%4) for i in range(32,36)]
        rows[32:32]=extra;first=31;ack=36
    for r in rows:r['release_mask']=int(released or r['expected_replies']<2)
    extra=[dict(smt_step=i,model_state_present=True,rotation=r['rotation'],first_returned=int(i>first),
        saw_idle_ready=int(late and i>=33),saw_ready_take=int(late and i>ack),
        saw_unused_head=int(late and i>=3)) for i,r in enumerate(rows)]
    return rows,extra


@pytest.mark.parametrize('late',[False,True])
@pytest.mark.parametrize('released',[False,True])
def test_distinct_native_ready_and_busy_scenarios(late,released):
    r,e=witness(late,released);d=validate(r,e)
    assert d['actual_idle_ready_wait']==late and d['actual_busy_queue']!=late and d['released_at_cover']==released


def test_return_cannot_change_during_idle_ready_wait():
    r,e=witness(True);r[33]['debug_rpc']=303
    with pytest.raises(ValueError,match='did not persist'):validate(r,e)


def test_free_ready_ack_cannot_stall():
    r,e=witness(True);r[36]['memory_take']=0
    with pytest.raises(ValueError,match='not taken immediately'):validate(r,e)


def test_idle_marker_without_actual_free_idle_is_rejected():
    r,e=witness(True)
    for i in range(32,36):r[i]['release_mask']=0
    with pytest.raises(ValueError,match='distinct'):validate(r,e)


def test_fake_first_return_marker_is_rejected():
    r,e=witness();e[5]['first_returned']=1
    with pytest.raises(ValueError,match='did not persist'):validate(r,e)


def test_changed_sram_return_rejected():
    r,e=witness(True);r[5]['memory_data']^=1
    with pytest.raises(ValueError,match='history'):validate(r,e)


def test_clock_only_footer_is_excluded_without_changing_counters():
    r,e=witness(True);r.append(copy.deepcopy(r[-1]));e.append(dict(e[-1],smt_step=len(e),model_state_present=False))
    assert validate(r,e)['actual_idle_ready_wait']


def test_missing_model_values_in_middle_rejected():
    r,e=witness(True);e[20]['model_state_present']=False
    with pytest.raises(ValueError,match='before footer'):validate(r,e)


def test_sampled_cover_release_precedes_later_release_change():
    r,e=witness(True);goal=e[-1]['smt_step']
    r.append(dict(r[-1],rotation=(r[-1]['rotation']+1)%4,release_mask=1))
    e.append(dict(e[-1],rotation=r[-1]['rotation'],smt_step=goal+1))
    assert validate(r,e,goal,False,False)['released_at_cover'] is False
    with pytest.raises(ValueError,match='sampled cover release'):validate(r,e,goal,False,True)


def test_cover_log_maps_goal_source_and_sampled_state():
    source='\n'.join(['cover(complete && queued_ack && !release_mask[0]);',
        'cover(complete && queued_ack && release_mask[0]);',
        'cover(complete && saw_idle_ready && !release_mask[0]);',
        'cover(complete && saw_idle_ready && release_mask[0]);'])
    log='\n'.join(f'Reached cover statement in step 9 at first_cached_reply: service.sv:{i+1}.1-{i+1}.80\nWriting trace to VCD file: engine_0/trace{i}.vcd' for i in range(4))
    goals=cover_goals(log,source)
    assert goals['engine_0/trace0.vcd']==dict(sample_step=8,busy=True,released=False)
    with pytest.raises(ValueError,match='Unknown'):cover_goals(log,source.replace('saw_idle_ready','unreviewed_goal'))
