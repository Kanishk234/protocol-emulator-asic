"""The integration research must retain the actual native graph and oracle."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_native_read import prepare as native_prepare
from formal_i2c_native_read_pdr import ENDPOINT,prepare


def test_pdr_retains_original_graph_and_adds_actual_return_obligation(tmp_path):
    original=tmp_path/'original';candidate=tmp_path/'candidate'
    native_prepare(original);prepare(candidate)
    source=(candidate/'service.sv').read_text()
    assert source.replace(ENDPOINT+'\n','')==(original/'service.sv').read_text()
    assert 'if(active && done && is_read)' in source
    assert "assert(memory_debug_regs==64'h000000ff00ff0001);" in ENDPOINT
    assert 'trw_lane memory_lane(' in source
    assert 'function [15:0] initial_word;' in source
    assert 'trw_pins #(.NU(4)) owners(' in source
    assert '// Cold native-L1 interface theorem:' not in source
    config=(candidate/'proof.sby').read_text()
    assert 'proof: mode prove' in config and 'proof: abc pdr' in config
    assert 'proc -norom' in config
    assert 'proof: mode bmc' not in config
