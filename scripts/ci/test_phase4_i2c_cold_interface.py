from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_native_read import prepare as actual_prepare
from formal_i2c_cold_interface import prepare_native
from phase4_i2c_cold_interface import validate_mapping,rom_words,lane_ports


@pytest.fixture
def contexts(tmp_path):
    a=tmp_path/'actual';b=tmp_path/'component';actual_prepare(a);prepare_native(b)
    return (a/'service.sv').read_text(),(b/'service.sv').read_text()


def test_same_native_cut_and_literal_memory(contexts):
    a,b=contexts;r=validate_mapping(a,b)
    assert r['literal_512_word_sram_equal'] and r['grant_phase_asserted']
    assert lane_ports(a)['host_wdata']=="memory_regs[(boot-4'd4)&3]"


@pytest.mark.parametrize('old,new,error',[
    ('.my_slot(rotation==1)', '.my_slot(rotation==2)', 'cut connection'),
    ('.out_all_taken(release_mask)', '.out_all_taken(2\'b11)', 'cut connection'),
    ('.host_wdata(memory_regs[(boot-4\'d4)&3])', '.host_wdata(16\'d0)', 'common native connection'),
    ("actual_wire_time<=actual_wire_time+1'b1;", "actual_wire_time<=actual_wire_time+2;", 'clock comparison'),
    ("9'd33: initial_word=16'h00ff;", "9'd33: initial_word=16'h00fe;", 'SRAM images')])
def test_changed_native_cut_is_rejected(contexts,old,new,error):
    a,b=contexts;assert old in b
    with pytest.raises(ValueError,match=error):validate_mapping(a,b.replace(old,new))


def test_duplicate_rom_entry_rejected(contexts):
    a,b=contexts
    with pytest.raises(ValueError,match='duplicate'):rom_words(b.replace("9'd33: initial_word=16'h00ff;", "9'd33: initial_word=16'h00ff;\n9'd33: initial_word=16'h00fe;"))


def test_unavailable_head_restriction_cannot_be_substituted(contexts):
    a,b=contexts
    b=b.replace("{(pending ? token : unavailable_heads[35:18]),unavailable_heads[17:0]}","{token,18'd0}")
    with pytest.raises(ValueError,match='cut connection'):validate_mapping(a,b)
