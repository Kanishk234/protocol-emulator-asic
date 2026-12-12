"""Keep next-read hardware native and first-controller oracles intact."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_native_controller import prepare as first
from formal_i2c_next_read_command import prepare


def test_next_read_preserves_first_wire_oracles_and_native_service(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new';first(old);prepare(new)
    a=(old/'service.sv').read_text();b=(new/'service.sv').read_text()
    for expression in re.findall(r'assert\((.*?)\);',a,re.S):
        expression=re.sub(r'\brunning\b','first_controller_running',expression)
        assert 'assert('+expression+');' in b
    assert a.count('assume(')==b.count('assume(')
    assert b.count('.run(running)')==2 and '.live(running)' in b
    assert 'if(running) begin\n            assert(!memory);' in b
    assert 'wire running=active && !second_command_done && (!done || is_read);' in b
    assert 'wire controller_bit=1\'b0;' in b
    assert 'memory_boundary(' not in b and 'assign memory_take=' not in b
    assert b.count('.in_avail(available[1:0])')==1 and b.count('.in_head(heads[35:0])')==1
    assert 'next_command_word=={`TRW_TAG_DATA,16\'h70ff}' in b
    assert 'if(!controller_done) assert(!second_command_done);' in b
    for p in old.iterdir():
        if p.name!='service.sv' and p.is_file():assert p.read_bytes()==(new/p.name).read_bytes()
