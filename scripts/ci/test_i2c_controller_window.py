"""Keep controller-window premises asserted and preserve original wire oracles."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_controller_response import prepare as controller
from formal_i2c_controller_window import prepare


def test_controller_window_preserves_native_graph_and_existing_assertions(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new';controller(old);prepare(new)
    a=(old/'service.sv').read_text();b=(new/'service.sv').read_text()
    for expression in re.findall(r'assert\((.*?)\);',a,re.S):
        assert 'assert('+expression+');' in b
    assert a.count('assume(')==b.count('assume(')
    assert 'assert(direction_age>=48 && input_gap>=2 && released[6]);' in b
    assert 'if(phase>=2) assert(start_age==31);' in b
    assert 'if(prefix_running && memory_take[1])' in b
    assert 'if(running && done && memory_take[1])' in b
    assert 'assert(!available[2] && heads[71:54]' in b
    for p in old.iterdir():
        if p.name!='service.sv' and p.is_file():assert p.read_bytes()==(new/p.name).read_bytes()
