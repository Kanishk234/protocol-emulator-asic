"""History strengthening must retain the complete native implementation/oracles."""
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_transaction_history import prepare,READ_HISTORY,WRITE_HISTORY
from formal_i2c_second_read_wire import prepare as read
from formal_i2c_write_transaction import prepare as write


@pytest.mark.parametrize('transaction,original,history',[('read',read,READ_HISTORY),('write',write,WRITE_HISTORY)])
def test_history_adds_only_assertions_and_increases_induction_depth(tmp_path,transaction,original,history):
    old,new=tmp_path/'old',tmp_path/'new'
    image,report=original(old);actual,actual_report=prepare(new,transaction)
    assert (image,report)==(actual,actual_report)
    a,b=(old/'service.sv').read_text(),(new/'service.sv').read_text()
    assert b.replace(history+'\n','',1)==a
    assert a.count('assume(')==b.count('assume(')
    assert 'assume(' not in history and 'assert(' in history
    for p in old.iterdir():
        if p.is_file() and p.name not in ['service.sv','proof.sby']:assert p.read_bytes()==(new/p.name).read_bytes()
    assert (new/'proof.sby').read_text()==(old/'proof.sby').read_text().replace('proof: depth 32','proof: depth 64',1)


@pytest.mark.parametrize('transaction',['read','write'])
def test_alternate_solver_keeps_entire_property_graph(tmp_path,transaction):
    old,new=tmp_path/'z3',tmp_path/'bitwuzla'
    assert prepare(old,transaction)==prepare(new,transaction,'bitwuzla')
    assert {p.name for p in old.iterdir()}=={p.name for p in new.iterdir()}
    for p in old.iterdir():
        if not p.is_file():continue
        if p.name=='proof.sby':
            assert (new/p.name).read_text()==p.read_text().replace('proof: smtbmc z3','proof: smtbmc bitwuzla',1)
        else:assert p.read_bytes()==(new/p.name).read_bytes()
