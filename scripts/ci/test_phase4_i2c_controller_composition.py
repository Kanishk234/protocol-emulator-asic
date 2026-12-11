"""Reject incompatible native/controller composition connections and clocks."""
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_native_controller import prepare as actual_prepare
from formal_i2c_read_ready import prepare as component_prepare
from phase4_i2c_controller_composition import mapping


@pytest.fixture
def contexts(tmp_path):
    actual=tmp_path/'actual';native=tmp_path/'native'
    actual_prepare(actual);component_prepare(native)
    return (actual/'service.sv').read_text(),(native/'service.sv').read_text()


def test_checked_matching_read_cut(contexts):
    r=mapping(*contexts)
    assert r['functional_ports']==24 and r['run_equal_on_matching_read_until_controller_take']


@pytest.mark.parametrize('fault',['grant','release','head','time','run','rom','return','phase'])
def test_changed_cut_inputs_are_rejected(contexts,fault):
    a,b=contexts
    if fault=='grant':a=a.replace('.my_slot(tnow[1:0]==1)',".my_slot(1'b1)")
    elif fault=='release':a=a.replace('.out_all_taken(released[7:6])','.out_all_taken(released[6:5])')
    elif fault=='head':a=a.replace('.in_head(heads[71:36])','.in_head(heads[70:35])')
    elif fault=='time':a=a.replace('.time_now(tnow)',".time_now(16'd0)")
    elif fault=='run':a=a.replace('!controller_done && (!done || is_read)','!controller_done')
    elif fault=='rom':a=a.replace("9'd0: initial_word=16'h0120;","9'd0: initial_word=16'h0121;")
    elif fault=='return':a=a.replace('memory_data<=initial_word(memory_addr);',"memory_data<=16'd0;")
    else:b=b.replace('assert(actual_wire_time[1:0]==rotation);','')
    with pytest.raises(ValueError):mapping(a,b)
