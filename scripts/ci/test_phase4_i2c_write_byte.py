import pytest
from phase4_i2c_write_byte import validate


def witness(pointer=7,byte=165):
    nxt=(pointer&248)|((pointer+1)%8)
    values=[(0,288),(288,0xc420),(32+pointer,255),(289,0xf100),
        (1,290),(290,0xdc20),(32+pointer,byte),(291,0x1c47),
        (292,0xd41),(293,0x1d47),(294,0x8cf8),(295,0x1803),
        (296,0x2002),(297,0xc420),(32+nxt,255),(298,0xf100)]
    times=[9,13,17,21]+list(range(33,78,4));takes=[0,4,8,28];rows=[]
    for i in range(82):
        stage=sum(t<i for t in takes)
        rows.append(dict(active=1,complete=int(i==81),pointer=pointer,write_byte=byte,
            pending=int(i in takes or 10<=i<28),memory_take=int(i in takes),stage=stage,
            rotation=i%4,memory_en=0,memory_we=0,memory_addr=0,memory_wdata=0,memory_data=0,
            debug_regs=0,debug_state=4,debug_flags=8 if 13<=i<28 else 0,
            debug_rpc=299,debug_rir_valid=0,written=int(i>41),stored=byte,queued_write=int(i>=14)))
    for k,(i,(address,value)) in enumerate(zip(times,values)):
        rows[i].update(memory_en=1,memory_we=int(k==6),memory_addr=address,memory_wdata=value)
        if k!=6:rows[i+1]['memory_data']=value
    rows[-1]['debug_regs']=(248<<48)|((nxt%8)<<32)|(255<<16)|nxt
    return rows


@pytest.mark.parametrize('pointer,expected',[(7,0),(6,7),(255,248)])
def test_independent_native_write_and_page_wrap(pointer,expected):
    result=validate(witness(pointer));assert result['next_pointer']==expected and result['writes']==1


def test_wrong_actual_write_data_rejected():
    rows=witness();rows[41]['memory_wdata']^=1
    with pytest.raises(ValueError,match='SRAM'):validate(rows)


def test_wrong_one_clock_read_return_rejected():
    rows=witness();rows[18]['memory_data']=0
    with pytest.raises(ValueError,match='SRAM'):validate(rows)


def test_second_write_rejected():
    rows=witness();rows[45]['memory_we']=1
    with pytest.raises(ValueError,match='write count'):validate(rows)


def test_wrong_page_endpoint_rejected():
    rows=witness();rows[-1]['debug_regs']|=8
    with pytest.raises(ValueError,match='endpoint'):validate(rows)


def test_queue_ghost_without_busy_native_evidence_rejected():
    rows=witness()
    for r in rows:r['debug_flags']=0
    with pytest.raises(ValueError,match='actual busy'):validate(rows)


def test_stage_cannot_advance_without_native_take():
    rows=witness();rows[8]['memory_take']=0
    with pytest.raises(ValueError,match='native consumption'):validate(rows)
