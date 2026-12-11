"""Cold-cut strengthening broadens heads and asserts actual environment facts."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_memory_refinement import prepare as refinement
from formal_i2c_wire_memory_window import prepare as window
from formal_i2c_cold_interface import prepare_native,prepare_wire,NATIVE,WIRE


def test_arbitrary_unused_heads_preserve_native_oracles(tmp_path):
    a=tmp_path/'original';b=tmp_path/'broader';refinement(a);prepare_native(b)
    text=(b/'service.sv').read_text().replace(NATIVE+'\n','').replace(
        ".in_head({(pending ? token : unavailable_heads[35:18]),unavailable_heads[17:0]})",
        ".in_head({token,18'd0})").replace('bridge_returned && saw_unused_head && ', 'bridge_returned && ')
    assert text==(a/'service.sv').read_text()
    assert 'assert(actual_wire_time[1:0]==rotation);' in NATIVE
    assert 'assume(' not in NATIVE


def test_actual_input_gap_and_absent_port_are_asserted(tmp_path):
    a=tmp_path/'original';b=tmp_path/'premises';window(a);prepare_wire(b)
    text=(b/'service.sv').read_text()
    assert text.replace(WIRE+'\n','')==(a/'service.sv').read_text()
    assert 'assert(!available[2]);' in WIRE and 'assert(input_gap>=2);' in WIRE
    assert 'assume(' not in WIRE
