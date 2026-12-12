"""Guard the actual L1 connection and preserved controller/wire assertions."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_controller_response import prepare as reduced
from formal_i2c_native_controller import prepare


def test_native_controller_replaces_only_memory_boundary(tmp_path):
    old=tmp_path/'old';new=tmp_path/'new'
    image,_=reduced(old);actual,_=prepare(new)
    assert image==actual
    a=(old/'service.sv').read_text();b=(new/'service.sv').read_text()
    for expression in re.findall(r'assert\((.*?)\);',a,re.S):
        assert 'assert('+expression+');' in b
    assert 'memory_boundary(' not in b and 'assign memory_take=' not in b
    assert b.count('trw_lane memory_lane(')==1
    assert '.in_avail(available[3:2]),.in_head(heads[71:36])' in b
    assert '.in_take(memory_take),.out_all_taken(released[7:6])' in b
    assert '.out_valid(memory_valid),.out_seq(memory_seq),.out_load(memory_load),.out_tok(memory_token)' in b
    assert '.my_slot(tnow[1:0]==1)' in b
    assert 'memory_data<=initial_word(memory_addr);' in b
    assert 'assert(memory_debug_state==(controller_bit ? 0 : 6));' in b
    assert 'assert(memory_debug_state==2 && memory_debug_flags==0);' in b
    assert 'assert(want);' in b
    assert 'assert(memory_debug_rpc==0 && memory_pipeline[6:4]==0 && memory_pipeline[2:0]==0);' in b
    assert 'if(memory_pipeline[5]) assert(memory_operand==16\'h00ff);' in b
    assert '(* anyconst *) reg [7:0] address;' in b
    assert 'assert(controller_age<=20);' in b
    for name in ['trw_lane.v','trw_pin_unit.v','trw_fabric.v','memory_slots.hex','memory_regs.hex','memory_k.hex']:
        assert (old/name).read_bytes()==(new/name).read_bytes()


def test_native_controller_has_actual_fault_anchors_and_symbolic_safety(tmp_path):
    prepare(tmp_path);text=(tmp_path/'service.sv').read_text()
    assert text.count('.in_avail(available[3:2])')==1
    assert text.count('memory_data<=initial_word(memory_addr);')==1
    config=(tmp_path/'proof.sby').read_text()
    assert 'proof: mode prove' in config and 'proof: smtbmc z3' in config
    assert 'cover: depth 280' in config
