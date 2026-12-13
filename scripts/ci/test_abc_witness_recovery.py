"""The format adapter must preserve every semantic mapping byte."""
import pytest
from phase4_abc_witness_recovery import legacy_map, run_phase


def test_metadata_adapter_preserves_all_signal_and_init_mappings(tmp_path):
    source,target=tmp_path/'source.aim',tmp_path/'legacy.aim'
    semantic='input 0 0 clk\ninit 2 0 write_data\nlatch 0 0 boot\ninvlatch 1 0 active\n'
    source.write_text('ninitff 2\n'+semantic)
    receipt=legacy_map(source,target)
    assert target.read_text()==semantic and receipt['omitted_metadata']=={'ninitff':2}


@pytest.mark.parametrize('row',['unknown_constraint 5\n','ninitff invalid\n'])
def test_adapter_refuses_unknown_semantic_or_malformed_rows(tmp_path,row):
    source,target=tmp_path/'source.aim',tmp_path/'legacy.aim';source.write_text(row)
    with pytest.raises(ValueError):legacy_map(source,target)


def test_witness_replay_rejects_unreviewed_timeout_budget(tmp_path):
    with pytest.raises(ValueError,match='Unreviewed witness replay timeout budget'):
        run_phase([],tmp_path,tmp_path,'unused',timeout_seconds=3601)
