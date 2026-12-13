"""The faster engine must keep the entire existing warm obligation intact."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_warm_abc import prepare
from formal_i2c_warm_readback import prepare as original


def test_warm_abc_changes_only_engine(tmp_path):
    a,b=tmp_path/'original',tmp_path/'abc'
    assert original(a)==prepare(b)
    assert {p.name for p in a.iterdir()}=={p.name for p in b.iterdir()}
    for p in a.iterdir():
        if not p.is_file():continue
        expected=p.read_bytes()
        if p.name=='proof.sby':expected=expected.replace(b'proof: smtbmc z3',b'proof: abc bmc3',1)
        assert (b/p.name).read_bytes()==expected
