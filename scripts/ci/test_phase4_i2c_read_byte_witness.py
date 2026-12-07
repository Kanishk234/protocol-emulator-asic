"""Reject wrong/partial wire data and native publication/release evidence."""
import copy
import pytest
from phase4_i2c_read_byte_witness import decode
from test_phase4_i2c_ack_witness import fixture as ack_fixture


def fixture():
    rows=ack_fixture(161)[:129]
    for row in rows:row['done']=0
    wave=[]
    for index in range(8):
        if index:wave.extend([0]*4)
        wave.extend([1]*4)
    wave.extend([0]*5)
    for scl in wave:
        row=rows[-1].copy();row.update(done=0,raw_scl=scl,raw_sda=1,master_sda=1,
            target_out=0,target_oe=0,target_low=0,command_take=0,rx_load=0,released=16,lane_seq=0,port_last=0)
        rows.append(row)
    rows[-1]['done']=1
    return rows


def test_full_cold_read():
    result=decode(fixture());assert result['read_byte']==255 and result['read_bits']==8 and result['rx_publications']==2


@pytest.mark.parametrize('address',[0,160])
def test_old_ack_endpoints_remain_scoped(address):assert decode(ack_fixture(address))['kind']=='ack_only'


@pytest.mark.parametrize('fault',['last_bit','own_read','missing_clock','wrong_command','release','unknown','incomplete','extra_start'])
def test_false_byte_evidence(fault):
    rows=copy.deepcopy(fixture())
    if fault=='last_bit':
        for row in rows[184:189]:row.update(raw_sda=0,target_low=1,target_oe=1)
    elif fault=='own_read':rows[188]['rx_load']=1
    elif fault=='missing_clock':
        for row in rows[185:189]:row['raw_scl']=0
    elif fault=='wrong_command':rows[120]['heads']=0x70fe<<72
    elif fault=='release':rows[121]['released']=0
    elif fault=='unknown':rows[140]['raw_sda']=None
    elif fault=='incomplete':rows[-1]['done']=0
    else:rows[146].update(raw_sda=0,master_sda=0)
    with pytest.raises(ValueError):decode(rows)


def test_recursive_cover_log_binding(tmp_path):
    from phase4_i2c_read_byte_witness import verify_record
    from phase4_coverage import sha
    base=tmp_path/'reachable';child=base/'read';child.mkdir(parents=True)
    child.with_suffix('.log').write_text('completed child log')
    base.with_suffix('.log').write_text('explicit aggregate manifest')
    record=dict(status='PASS',log_sha256=sha(base.with_suffix('.log')),witnesses_sha256={},
        subtasks=dict(read=dict(status='PASS',log_sha256=sha(child.with_suffix('.log')),witnesses_sha256={})))
    verify_record(base,record)
    child.with_suffix('.log').write_text('changed child')
    with pytest.raises(ValueError,match='log'):verify_record(base,record)


def test_recovered_snapshot_binding(tmp_path):
    from phase4_i2c_read_byte_witness import verify_record
    from phase4_coverage import sha
    base=tmp_path/'safety';(base/'src').mkdir(parents=True)
    for path,text in [(base/'src/service.sv','native'),(base/'config.sby','config'),(base/'status','PASS 0'),(base.with_suffix('.log'),'completed')]:path.write_text(text)
    record=dict(status='PASS',log_sha256=sha(base.with_suffix('.log')),witnesses_sha256={},
        generated_inputs_sha256={'service.sv':sha(base/'src/service.sv')},task_config_sha256=sha(base/'config.sby'),status_sha256=sha(base/'status'))
    verify_record(base,record)
    (base/'src/service.sv').write_text('changed native')
    with pytest.raises(ValueError,match='snapshot'):verify_record(base,record)
