"""Refinement retains the native graph and uses the wire theorem's boundary."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_advance_read import prepare as advance
from formal_i2c_memory_refinement import prepare,boundary_text,PROPERTY
from formal_i2c_read_pad_owners import prepare as owners


def test_refinement_retains_native_graph_and_all_original_oracles(tmp_path):
    a=tmp_path/'advance';b=tmp_path/'refinement';advance(a);prepare(b)
    text=(b/'service.sv').read_text()
    native=text[:text.index('\n    wire [1:0] boundary_memory_take')]+ 'endmodule\n'
    native=re.sub(r'cover\(complete && bridge_returned && debug_regs==.*? && !debug_rir_valid && ',
        'cover(complete && ',native)
    assert native==(a/'service.sv').read_text()
    assert 'assume(' not in PROPERTY
    for field in ['take','valid','seq','load']:
        assert f'assert(memory_{field}==boundary_memory_{field});' in PROPERTY
    assert 'assert(memory_token[17:0]==boundary_memory_token[17:0]);' in PROPERTY
    assert 'assert(bridge_age<=40);' in PROPERTY


def test_boundary_is_extracted_from_actual_wire_graph_and_fault_anchors_exist(tmp_path):
    source=tmp_path/'wire';owners(source);text=boundary_text((source/'service.sv').read_text())
    assert "wire boundary_more_response=1'b0;" in text
    assert "wire [17:0] boundary_more_word=18'd0;" in text
    assert 'trw_chan_prod boundary_memory_boundary' in text
    assert 'boundary_memory_take={running && pending,' in text
    assert text.count("{`TRW_TAG_DATA,16'h00ff}")==1
    assert 'assume(' not in text
