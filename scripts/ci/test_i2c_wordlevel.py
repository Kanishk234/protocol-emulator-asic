"""Only SMT model representation may change in the word-level comparison."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_wordlevel import prepare
from formal_i2c_generic_write import prepare as original


def test_wordlevel_changes_only_explicit_techmap_pass(tmp_path):
    old,new=tmp_path/'bit',tmp_path/'word'
    assert original(old)==prepare(new)
    assert {p.name for p in old.iterdir()}=={p.name for p in new.iterdir()}
    for p in old.iterdir():
        if not p.is_file():continue
        if p.name=='proof.sby':assert (new/p.name).read_text()==p.read_text().replace('techmap\n','',1)
        else:assert p.read_bytes()==(new/p.name).read_bytes()
    assert 'proof: depth 650' in (new/'proof.sby').read_text()
