"""A negative control needs actual native write corruption, not a generic FAIL."""
import pytest
from phase4_generic_write_accept import bad_store


def witness(path,actual=5,enable=1):
    fields=['active','write_pointer','write_data','memory_en','memory_we','memory_addr','memory_wdata']
    values=[1,130,4,1,enable,162,actual]
    text='$scope module i2c_first_ack $end\n'
    text+=''.join(f'$var wire 16 n{i} {name} $end\n' for i,name in enumerate(fields))
    text+='$upscope $end\n$enddefinitions $end\n#4250\n'
    text+=''.join(f'b{value:b} n{i}\n' for i,value in enumerate(values))
    path.write_text(text)


def test_negative_control_decodes_actual_native_wrong_store(tmp_path):
    p=tmp_path/'trace.vcd';witness(p)
    assert bad_store(p)==[dict(clock=425,pointer=130,expected_data=4,actual_data=5,address=162)]


@pytest.mark.parametrize('actual,enable,error',[(4,1,'Wrong native store'),(5,0,'Missing actual wrong-store')])
def test_control_rejects_no_corruption_or_no_native_write(tmp_path,actual,enable,error):
    p=tmp_path/'trace.vcd';witness(p,actual,enable)
    with pytest.raises(ValueError,match=error):bad_store(p)


@pytest.mark.parametrize('transformation,error',[('unreviewed optimization','Unknown SMT transformation'),(None,'Incomplete generic-write source inventory')])
def test_acceptance_rejects_unknown_recipe_or_incomplete_sources(tmp_path,transformation,error):
    import json
    from phase4_generic_write_accept import main,ROOT
    from formal_i2c_native_inputs import context_inputs
    parent=json.loads((ROOT/'docs/reports/phase4_i2c_cold_interface.json').read_text())
    data=dict(source_sha256={},source_context=context_inputs(parent))
    if transformation is not None:data['transformation']=transformation
    for name in ['inputs.json','result.json']:(tmp_path/name).write_text(json.dumps(data))
    output=tmp_path/'accepted.json';output.write_text('{"stale":true}')
    with pytest.raises(ValueError,match=error):main(tmp_path,output)
    assert not output.exists()
