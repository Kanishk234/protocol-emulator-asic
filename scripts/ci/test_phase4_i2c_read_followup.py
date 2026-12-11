"""Reject corrupt, unqueued and unfinished read-followup evidence."""
import pytest
from phase4_i2c_read_followup import FIELDS,READS,frames,validate


def witness():
    rows=[]
    def add(**values):
        r=dict(active=1,complete=0,memory_en=0,memory_we=0,memory_addr=0,memory_data=0,
            rotation=(len(rows)+1)%4,stage=2,pending=1,memory_take=0,debug_flags=8,
            queued_ack=1,memory_valid=1,memory_seq=1,memory_token=255,expected_replies=1)
        r.update(values);rows.append(r)
    add(stage=0,memory_take=1,memory_valid=0,memory_seq=0,queued_ack=0)
    add(stage=1,memory_take=1,memory_valid=0,memory_seq=0,queued_ack=0)
    add();add()
    for index,(address,data) in enumerate(READS):
        if index==7:
            add(memory_take=1,debug_flags=0)
            for _ in range(3):add(stage=3,pending=0,memory_seq=0,expected_replies=2)
        extra={} if index<7 else dict(stage=3,pending=0,memory_seq=0,expected_replies=2)
        add(memory_en=1,memory_addr=address,**extra)
        add(memory_data=data,**extra)
        add(**extra);add(**extra)
    add(stage=3,memory_take=1,memory_seq=0,expected_replies=2,debug_flags=0)
    add(stage=4,pending=0,complete=1,debug_regs=0x000000ff00ff0002,debug_state=0,
        debug_flags=0,debug_rpc=304,debug_rir_valid=0,memory_seq=0,expected_replies=2,release_mask=0)
    return rows


def test_two_native_replies_and_nack_return_are_accepted():
    assert validate(witness())['pointer']==2


@pytest.mark.parametrize('fault',['unfinished','no_busy_queue','pointer','nack','pending',
    'data','address','write','rotation','input_without_take','reply'])
def test_invalid_followup_is_rejected(fault):
    rows=witness()
    if fault=='unfinished':rows[-1]['complete']=0
    elif fault=='no_busy_queue':
        for r in rows:r['debug_flags']=0
    elif fault=='pointer':rows[-1]['debug_regs']^=1
    elif fault=='nack':rows[-1]['debug_state']=7
    elif fault=='pending':rows[-1]['debug_rir_valid']=1
    elif fault=='data':rows[5]['memory_data']^=1
    elif fault=='address':rows[4]['memory_addr']=3
    elif fault=='write':rows[4]['memory_we']=1
    elif fault=='rotation':rows[4]['rotation']=0
    elif fault=='input_without_take':rows[0]['memory_take']=0
    else:rows[4]['memory_token']=254
    with pytest.raises(ValueError):validate(rows)


@pytest.mark.parametrize('take,expected',[('0',0),('10',1),('x0',None)])
def test_vcd_observes_i1_and_only_used_o0_payload(tmp_path,take,expected):
    names={name:'n'+str(i) for i,name in enumerate(sorted(FIELDS))}
    text='$scope module first_cached_reply $end\n'
    for name,code in names.items():
        width=36 if name=='memory_token' else 2 if name=='memory_take' else 1
        text+=f'$var wire {width} {code} {name} $end\n'
    text+='$upscope $end\n$enddefinitions $end\n#0\n'
    for name,code in names.items():
        bits=('x'*18+f'{255:018b}') if name=='memory_token' else take if name=='memory_take' else '0'
        text+=f'b{bits} {code}\n'
    path=tmp_path/'trace.vcd';path.write_text(text)
    row=frames(path)[0]
    assert row['memory_token']==255
    assert row['memory_take']==expected
