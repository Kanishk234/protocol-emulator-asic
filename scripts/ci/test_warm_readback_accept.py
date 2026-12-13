"""A FAIL alone cannot establish the intended native warm SRAM fault."""
import json
import pytest
from phase4_warm_readback_accept import bad_readback,main,FIELDS,timeout_progress


def witness(path,actual=5,warm=1,address=162,stored=4,gap=1):
    names=sorted(FIELDS)
    row=dict(active=1,warm_started=warm,write_done=1,stored_valid=1,stored=stored,
        write_pointer=130,write_data=4,memory_en=1,memory_we=0,memory_addr=address,memory_data=255)
    text='$scope module i2c_first_ack $end\n'
    text+=''.join(f'$var wire 16 n{i} {name} $end\n' for i,name in enumerate(names))
    text+='$upscope $end\n$enddefinitions $end\n#9000\n'
    text+=''.join(f'b{row[name]:b} n{i}\n' for i,name in enumerate(names))
    text+=f'#{9000+10*gap}\nb{actual:b} n{names.index("memory_data")}\n'
    text+=f'b0 n{names.index("memory_en")}\n'
    path.write_text(text)


def test_decodes_actual_native_warm_return(tmp_path):
    p=tmp_path/'trace.vcd';witness(p)
    assert bad_readback(p)==[dict(request_clock=900,return_clock=901,pointer=130,address=162,expected_data=4,actual_data=5)]


@pytest.mark.parametrize('change,error',[
    ({'actual':4},'Wrong native readback'),({'warm':0},'Missing actual warm'),
    ({'address':163},'Missing actual warm'),({'stored':5},'Missing prior actual cold store'),
    ({'gap':2},'discontinuous warm SRAM')])
def test_rejects_unrelated_or_uncorrupted_failures(tmp_path,change,error):
    p=tmp_path/'trace.vcd';witness(p,**change)
    with pytest.raises(ValueError,match=error):bad_readback(p)


def test_missing_cloud_inventory_removes_stale_acceptance(tmp_path):
    data=dict(ci_run='123',source_revision='a'*40,source_sha256={})
    for name in ['inputs.json','result.json']:(tmp_path/name).write_text(json.dumps(data))
    output=tmp_path/'accepted.json';output.write_text('{"stale":true}')
    with pytest.raises(ValueError,match='Incomplete warm source inventory'):main(tmp_path,output)
    assert not output.exists()


@pytest.mark.parametrize('change,extra',[
    ({'accepted':True},''),({'status':'PASS'},''),({'log_sha256':'wrong'},''),
    ({'seconds':300},''),({},'DONE (PASS, rc=0)')])
def test_timeout_cannot_accept_a_pass_short_run_or_unbound_log(change,extra):
    record=dict(status='TIMEOUT',accepted=False,timeout_seconds=7200,seconds=7200.1,
        engine='smtbmc z3',log_sha256='actual')
    record.update(change)
    text='Checking assumptions in step 513..\nexternal termination signal\n'+extra
    with pytest.raises(ValueError,match='actual controlled warm timeout'):timeout_progress(record,text,'actual')


def test_timeout_preserves_actual_last_progress():
    record=dict(status='TIMEOUT',accepted=False,timeout_seconds=7200,seconds=7200.1,
        engine='smtbmc z3',log_sha256='actual')
    assert timeout_progress(record,'Checking assertions in step 512..\nChecking assumptions in step 513..\nexternal termination signal','actual')==dict(kind='assumptions',step=513)


@pytest.mark.parametrize('engine,recipe,error',[
    ('unreviewed',None,'Unknown warm proof engine'),
    ('abc bmc3','changed native graph or bound','Unknown warm ABC transformation')])
def test_warm_acceptance_rejects_unreviewed_engine_recipe(tmp_path,engine,recipe,error):
    data=dict(ci_run='123',source_revision='a'*40,source_sha256={},engine=engine,transformation=recipe)
    for name in ['inputs.json','result.json']:(tmp_path/name).write_text(json.dumps(data))
    output=tmp_path/'accepted.json';output.write_text('{"stale":true}')
    with pytest.raises(ValueError,match=error):main(tmp_path,output)
    assert not output.exists()
