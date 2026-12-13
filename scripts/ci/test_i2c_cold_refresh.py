"""Fresh source binding must preserve every original cold-prefix proof graph."""
import importlib
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_cold_refresh import prepare,context,STAGES


@pytest.mark.parametrize('stage',STAGES)
def test_fresh_prefix_graph_and_assumptions_are_byte_identical(tmp_path,stage):
    old,new=tmp_path/'original',tmp_path/'fresh'
    name='native_read' if stage=='native_read_witness' else stage
    expected=importlib.import_module('formal_i2c_'+name).prepare(old)
    assert prepare(new,stage)==expected
    assert {p.name for p in old.iterdir()}=={p.name for p in new.iterdir()}
    for p in old.iterdir():
        if p.is_file():assert p.read_bytes()==(new/p.name).read_bytes()
    assert (new/'service.sv').read_text().count('assume(')==1
    assert 'proof: mode prove' in (new/'proof.sby').read_text()


@pytest.mark.parametrize('stage',STAGES)
def test_fresh_context_retains_reviewed_qualification_and_current_sources(stage):
    fresh,before,parent=context(stage)
    assert fresh['historical_context_differences']==['src/trw_pin_bs.v']
    assert fresh['fresh_qualified_bs_proof']
    assert 'scripts/formal_i2c_cold_refresh.py' in before
    assert '.github/workflows/formal.yaml' in before
    assert parent in before
    assert 'docs/reports/phase3_integrated_physical_manifest.json' in before


@pytest.mark.parametrize('stage',['read_pad_owners','native_read_witness'])
def test_decoded_endpoint_rejects_prefix_only_as_complete_read(stage):
    from formal_i2c_cold_refresh import validate_decoded
    with pytest.raises(ValueError,match='Missing completed native read'):
        validate_decoded(stage,{'trace':{'wire':{'kind':'prefix_only','matching':True}}})


def test_byte_covers_require_read_write_and_nonmatch():
    from formal_i2c_cold_refresh import validate_decoded
    fake={str(n):{'wire':{'kind':'cold_first_read','matching':True}} for n in range(3)}
    with pytest.raises(ValueError,match='Missing native byte cover set'):validate_decoded('first_read_byte',fake)
