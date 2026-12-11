import copy
import pytest
from phase4_i2c_controller_response import validate


def witness(bit=0):
    def row(scl=1,master=1,oe=0):
        return dict(active=1,controller_done=0,controller_bit=bit,raw_scl=scl,
            raw_sda=int(bool(master and not oe)),master_sda=master,target_out=0,
            target_oe=oe,target_low=oe,rx_load=0,rx_tag=0,rx_data=0,lane_take=0,
            memory_take=0,head0=0,head3=0,head4=0,received_controller=0,
            lane_state=6,command_take=0)
    rows=[row()]+[row(master=0) for _ in range(40)];rises=[];falls=[]
    bits=[int(b) for b in f'{161:08b}']+[0]+[1]*8+[bit]
    for index,value in enumerate(bits):
        master=1 if index==8 else value;oe=int(index==8)
        falls.append(len(rows));rows.extend(row(0,master,oe) for _ in range(4))
        rises.append(len(rows));rows.extend(row(1,master,oe) for _ in range(13 if index==7 else 4))
    rows.extend(row(0,bit) for _ in range(12))
    for i,tag,data in [(5,2,5),(rises[7]+3,0,161),(rises[17]+2,0,bit)]:
        rows[i].update(rx_load=1,rx_tag=tag,rx_data=data)
    for i,data in [(6,0x20000),(rises[7]+5,161),(rises[17]+3,bit)]:rows[i].update(lane_take=1,head0=data)
    for i,data in [(8,0x13009),(rises[7]+7,1),(rises[17]+5,bit)]:rows[i].update(memory_take=1,head3=data)
    rows[falls[8]].update(command_take=1,head4=0)
    rows[falls[9]].update(command_take=1,head4=0x70ff)
    for r in rows[rises[17]+5:]:r.update(lane_state=0 if bit else 4,received_controller=bit)
    rows[rises[17]+6]['controller_done']=1
    return rows


@pytest.mark.parametrize('bit',[0,1])
def test_actual_ack_and_nack_low_tail_are_accepted(bit):
    r=validate(witness(bit));assert r['controller_bit']==bit and r['delivery_clocks']==5


def test_wrong_delivered_memory_bit_rejected():
    rows=witness();next(r for r in reversed(rows) if r['memory_take'])['head3']=1
    with pytest.raises(ValueError,match='memory input'):validate(rows)


def test_wrong_native_rx_payload_rejected():
    rows=witness();next(r for r in reversed(rows) if r['rx_load'])['rx_data']=1
    with pytest.raises(ValueError,match='RX payload'):validate(rows)


def test_missing_lane_take_rejected():
    rows=witness();next(r for r in reversed(rows) if r['lane_take'])['lane_take']=0
    with pytest.raises(ValueError,match='lane input'):validate(rows)


def test_target_driving_ack_rejected():
    rows=witness();i=next(i for i,r in enumerate(rows) if r['controller_done'])-3
    rows[i].update(target_oe=1,target_low=1,raw_sda=0)
    with pytest.raises(ValueError,match='Target drove'):validate(rows)


def test_fake_endpoint_without_delivery_rejected():
    rows=witness();next(r for r in reversed(rows) if r['memory_take'])['memory_take']=0
    with pytest.raises(ValueError,match='memory input'):validate(rows)


def test_wrong_pipeline_order_rejected():
    rows=witness();old=next(i for i in reversed(range(len(rows))) if rows[i]['memory_take'])
    rows[old]['memory_take']=0;rows[old-3].update(memory_take=1,head3=0,lane_state=4)
    with pytest.raises(ValueError,match='pipeline order'):validate(rows)


def test_late_delivery_cannot_be_hidden_by_endpoint():
    rows=witness();old=next(i for i in reversed(range(len(rows))) if rows[i]['memory_take'])
    for r in rows:r['controller_done']=0
    rows[old]['memory_take']=0
    rows.extend(copy.deepcopy(rows[-1]) for _ in range(30))
    rows[old+20].update(memory_take=1,head3=0);rows[old+21]['controller_done']=1
    with pytest.raises(ValueError,match='exceeds20'):validate(rows)


def test_corrupt_ff_wire_bit_rejected():
    rows=witness();rises=[]
    for i in range(1,len(rows)):
        if rows[i]['raw_scl'] and not rows[i-1]['raw_scl']:rises.append(i)
    rows[rises[12]].update(raw_sda=0,master_sda=0)
    with pytest.raises(ValueError):validate(rows)


def test_address_ack_early_release_rejected():
    rows=witness();rises=[]
    for i in range(1,len(rows)):
        if rows[i]['raw_scl'] and not rows[i-1]['raw_scl']:rises.append(i)
    i=rises[8]+1
    while rows[i]['raw_scl']:
        rows[i].update(target_oe=0,target_low=0,raw_sda=1)
        i+=1
    with pytest.raises(ValueError,match='ACK setup/hold'):validate(rows)
