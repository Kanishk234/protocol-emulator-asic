"""Wire service premises must be checked on actual ports without new assumptions."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_wire_memory_window import PROPERTY,prepare


def test_window_preserves_graph_and_asserts_real_post_ack_inputs(tmp_path):
    a=tmp_path/'original';b=tmp_path/'window';owners(a);prepare(b)
    text=(b/'service.sv').read_text()
    assert text.replace(PROPERTY+'\n','')==(a/'service.sv').read_text()
    assert 'if(direction_seen && running)' in PROPERTY
    assert 'assert(!available[3]);' in PROPERTY
    assert 'assert(!window_previous_release || released[6]);' in PROPERTY
    assert 'assert(direction_age>=48);' in PROPERTY
    assert 'assert(delivered_inputs==memory_stage);' in PROPERTY
    assert 'assert(direction_seen==(delivered_inputs==2));' in PROPERTY
    assert 'assert(direction_age>=read_wire_progress);' in PROPERTY
    assert 'assume(' not in PROPERTY
    config=(b/'proof.sby').read_text()
    assert 'proof: mode prove' in config and 'proof: depth 32' in config
