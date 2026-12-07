"""Make the independent ACK witness checker reject concrete false evidence."""
import copy
import pytest
from phase4_i2c_ack_witness import FIELDS, decode, snapshots


def fixture(address):
    want=(address&254)==160
    bus=[(1,1)]*4+[(1,0)]*40
    for bit in range(7,-1,-1):
        value=(address>>bit)&1
        bus += [(0,value)]*4+[(1,value)]*(13 if bit==0 else 4)
    bus += [(0,1)]*4+[(1,1)]*4+[(0,1)]*5
    rows=[]
    for clock,(scl,master) in enumerate(bus):
        low=int(want and 120<=clock<128)
        read=want and address&1
        seq=int(want and clock>=109 and not (read and clock>=116))
        last=int(want and clock>=112 and not (read and clock>=121))
        command=want and (clock==111 or (read and clock==120))
        word=0x70ff if read and clock==120 else 0
        released=int(not want or clock<109 or 112<=clock<116 or (not read and clock>=112) or clock>=121)
        rows.append(dict(active=1,done=int(clock==len(bus)-1),address=address,
            raw_scl=scl,raw_sda=int(master and not low),master_sda=master,
            target_out=0,target_oe=low,target_low=low,command_take=int(bool(command)),
            heads=word<<72,released=released<<4,lane_seq=seq,port_last=last<<4,
            rx_load=int(clock in ([6,106] if want else [6,106,123]))))
    return rows


@pytest.mark.parametrize('address',[0,160,161])
def test_valid_wire_and_native_observations(address):
    result=decode(fixture(address),160)
    assert result['decoded_address']==address and result['ack_bit']==int(address==0)


@pytest.mark.parametrize('fault',['nack','bad_command','release','own_ack','missing_clock','unknown'])
def test_false_evidence_is_rejected(fault):
    rows=copy.deepcopy(fixture(160))
    if fault=='nack':
        for row in rows[121:125]:row.update(target_oe=0,target_low=0,raw_sda=1)
    elif fault=='bad_command':rows[111]['heads']=1<<72
    elif fault=='release':rows[112]['released']=0
    elif fault=='own_ack':rows[123]['rx_load']=1
    elif fault=='missing_clock':
        for row in rows[121:125]:row['raw_scl']=0
    else:rows[111]['heads']=None
    with pytest.raises(ValueError):decode(rows,160)


def test_driver_only_vcd_cannot_be_accepted(tmp_path):
    path=tmp_path/'trace.vcd'
    path.write_text('$scope module i2c_first_ack $end\n$var wire 1 a done $end\n$upscope $end\n#0\nb1 a\n#10\n')
    with pytest.raises(ValueError,match='Missing native'):snapshots(path)


def test_incomplete_endpoint_is_rejected():
    rows=fixture(160);rows[-1]['done']=0
    with pytest.raises(ValueError,match='Incomplete endpoint'):decode(rows,160)
