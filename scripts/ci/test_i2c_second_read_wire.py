"""Keep two-byte integration native and preserve earlier functional oracles."""
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_i2c_next_read_command import prepare as previous
from formal_i2c_second_read_wire import prepare


def test_second_byte_keeps_all_earlier_assertions_and_native_hardware(tmp_path):
    old, new = tmp_path/'old', tmp_path/'new'
    image, _ = previous(old)
    actual, _ = prepare(new)
    assert image == actual
    a, b = (old/'service.sv').read_text(), (new/'service.sv').read_text()
    for expression in re.findall(r'assert\((.*?)\);', a, re.S):
        assert 'assert('+expression+');' in b
    assert a.count('assume(') == b.count('assume(')
    assert b.count('.run(running)') == 2 and '.live(running)' in b
    assert 'if(running) begin\n            assert(!memory);' in b
    assert 'wire running=active && !transaction_done && (!done || is_read);' in b
    assert 'memory_boundary(' not in b and 'assign memory_take=' not in b
    for anchor in ['.tx_data(heads[87:72])', '.in_avail(available[3:2])',
                   'memory_data<=initial_word(memory_addr);']:
        assert b.count(anchor) == 1
    assert 'assert(second_samples==8 && second_value==255 && raw_sda);' in b
    assert 'memory_debug_regs==64\'h000000ff00ff0002' in b
    assert 'total_reads==14' in b
    assert 'assert(stop_rx_seen && stop_lane_seen && stop_memory_seen && stop_guard_seen);' in b
    for p in old.iterdir():
        if p.name not in ['service.sv', 'proof.sby'] and p.is_file():
            assert p.read_bytes() == (new/p.name).read_bytes()
    assert (old/'proof.sby').read_text().replace('cover: depth 280', 'cover: depth 450') == (new/'proof.sby').read_text()
