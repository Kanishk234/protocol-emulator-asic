"""Prevent the complete write harness from substituting native logic or cuts."""
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from formal_i2c_native_controller import prepare as prefix
from formal_i2c_write_transaction import prepare


def test_write_extends_prefix_with_unchanged_native_implementation(tmp_path):
    old, new = tmp_path/'old', tmp_path/'new'
    image, _ = prefix(old)
    actual, _ = prepare(new)
    assert image == actual
    a, b = (old/'service.sv').read_text(), (new/'service.sv').read_text()
    # The read-only prefix ends before the first pointer. Its only global
    # read-only bus oracle is replaced with the exact single-store contract.
    for expression in re.findall(r'assert\((.*?)\);', a, re.S):
        if expression != '!memory_we':
            assert 'assert('+expression+');' in b
    assert a.count('assume(') == b.count('assume(')
    assert b.count('.run(running)') == 2 and '.live(running)' in b
    assert 'memory_boundary(' not in b and 'assign memory_take=' not in b
    assert '.in_avail(available[3:2])' in b
    assert "memory_addr==39 && memory_wdata==16'ha5" in b
    assert 'memory_data<=(stored_valid && memory_addr==39) ? stored : initial_word(memory_addr);' in b
    for p in old.iterdir():
        if p.is_file() and p.name not in {'service.sv', 'proof.sby'}:
            assert p.read_bytes() == (new/p.name).read_bytes()
