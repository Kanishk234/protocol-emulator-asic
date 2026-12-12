"""The alternative proof engine must not change native logic or premises."""
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_transaction_pdr import prepare
from formal_i2c_second_read_wire import prepare as read
from formal_i2c_write_transaction import prepare as write


@pytest.mark.parametrize('transaction,original',[('read',read),('write',write)])
def test_pdr_keeps_every_native_input_and_only_changes_proof_engine(tmp_path,transaction,original):
    old,new=tmp_path/'old',tmp_path/'new'
    image,report=original(old)
    actual,actual_report,config=prepare(new,transaction)
    assert (image,report)==(actual,actual_report)
    assert (old/'proof.sby').read_text()==config
    assert (new/'proof.sby').read_text()==config.replace('proof: smtbmc z3','proof: abc pdr',1)
    assert {p.name for p in old.iterdir()}=={p.name for p in new.iterdir()}
    for p in old.iterdir():
        if p.is_file() and p.name!='proof.sby':assert p.read_bytes()==(new/p.name).read_bytes()
