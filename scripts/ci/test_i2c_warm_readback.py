"""Warm integration retains native hardware and confines cold observers by epoch."""
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_warm_readback import prepare,WARM,PROFILES,ROOT
from formal_i2c_generic_write import prepare as cold


def test_warm_extension_preserves_native_graph_and_cold_endpoint_obligations(tmp_path):
    old,new=tmp_path/'cold',tmp_path/'warm';image,report=cold(old)
    assert prepare(new)==(image,report)
    extra=WARM.replace('@ADDRESS@',f"8'd{image['lanes']['L0']['k'][1]&254}")
    for k,v in dict(HIGH=7,LOW=7,LAST_HIGH=12,SETUP=5,DEADLINE=1490).items():extra=extra.replace('@'+k+'@',str(v))
    text=(new/'service.sv').read_text().replace(extra+'\n','',1)
    for original,extended in [
        ('wire running=active && !write_done;','wire running=active && !warm_done;'),
        ('if(write_done) begin','if(write_done && !warm_started) begin'),
        ('if(running && command_take) begin','if(running && !write_done && command_take) begin'),
        ('if(running && memory_en) begin','if(running && !write_done && memory_en) begin'),
        ('wire raw_scl=write_started ? write_scl :','wire raw_scl=warm_started ? warm_scl : write_started ? write_scl :'),
        ('wire master_sda=write_started ? write_sda :','wire master_sda=warm_started ? warm_sda : write_started ? write_sda :')]:
        assert text.count(extended)==1;text=text.replace(extended,original,1)
    assert text==(old/'service.sv').read_text()
    for p in old.iterdir():
        if p.is_file() and p.name not in ['service.sv','proof.sby']:assert p.read_bytes()==(new/p.name).read_bytes()
    assert (new/'proof.sby').read_text()==(old/'proof.sby').read_text().replace('proof: depth 650','proof: depth 1500',1).replace('cover: depth 650','cover: depth 1500',1)


@pytest.mark.parametrize('profile,label,period',[('fast','fast_at_20ns',125),('fastplus','fast_plus_at_20ns',50)])
def test_warm_debug_profiles_match_declared_setup_and_exact_clock_rate(profile,label,period):
    declared=json.loads((ROOT/'programs/analysis/i2c_memory_linked_budget.json').read_text())['profiles'][label]
    actual=PROFILES[profile]
    assert actual['setup']==declared['required_setup']
    assert actual['high']>=declared['response_edge_min'] and actual['low']>=declared['sample_edge_min']
    assert actual['high']+actual['low']==period
