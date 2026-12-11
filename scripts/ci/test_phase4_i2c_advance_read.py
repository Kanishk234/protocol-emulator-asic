"""Reject incomplete or corrupted native advance-read witnesses."""
import copy
import json
import pytest
from phase4_i2c_advance_read import READS,validate
from phase4_coverage import ROOT,sha
from phase4_compiler_premises import reconcile_advance_read


def witness():
    rows=[]
    for address,data in READS:
        rows.append(dict(active=1,complete=0,memory_en=1,memory_we=0,
                         memory_addr=address,memory_data=0,rotation=1))
        rows.append(dict(active=1,complete=0,memory_en=0,memory_we=0,
                         memory_addr=0,memory_data=data,rotation=2))
        for phase in [3,0]:rows.append(dict(active=1,complete=0,memory_en=0,memory_we=0,rotation=phase))
    rows.append(dict(active=1,complete=1,memory_en=0,memory_we=0,rotation=1,
        debug_regs=0x000000ff00ff0001,debug_state=7,debug_flags=0,debug_rpc=304,debug_rir_valid=0,release_mask=0))
    return rows


def test_exact_native_return_history_is_accepted():
    assert validate(witness())['routine_returned']


@pytest.mark.parametrize('fault',['empty','unfinished','data','address','write','grant','pointer','rpc','pending','release'])
def test_wrong_native_read_cannot_be_accepted(fault):
    rows=copy.deepcopy(witness())
    if fault=='empty':rows=[]
    elif fault=='unfinished':rows[-1]['complete']=0
    elif fault=='data':rows[1]['memory_data']^=1
    elif fault=='address':rows[0]['memory_addr']=3
    elif fault=='write':rows[0]['memory_we']=1
    elif fault=='grant':rows[0]['rotation']=0
    elif fault=='pointer':rows[-1]['debug_regs']^=1
    elif fault=='rpc':rows[-1]['debug_rpc']=303
    elif fault=='pending':rows[-1]['debug_rir_valid']=1
    else:rows[-1]['release_mask']=None
    with pytest.raises(ValueError):validate(rows)


@pytest.mark.parametrize('fault',['valid','hash','source','bounded','no_trace','control','covers','pointer','reads'])
def test_compiler_audit_accepts_only_reviewed_component_proof(fault):
    path=ROOT/'docs/reports/phase4_i2c_advance_read.json'
    proof=json.loads(path.read_text())
    review=json.loads((ROOT/'docs/reports/phase4_i2c_advance_read_review.json').read_text())
    digest=sha(path)
    if fault=='hash':digest='0'*64
    elif fault=='source':review['source_sha256']={}
    elif fault=='bounded':proof['proofs']['safety']['engine']='smtbmc z3'
    elif fault=='no_trace':proof['mutation_controls']['bad_return']['witnesses_sha256']={}
    elif fault=='control':proof['mutation_controls']['bad_increment']['status']='PASS'
    elif fault=='covers':review['covers']={}
    elif fault=='pointer':next(iter(review['covers'].values()))['pointer']=2
    elif fault=='reads':next(iter(review['covers'].values()))['reads']=[]
    if fault=='valid':assert reconcile_advance_read(proof,review,digest)['native_l1_first_cache_advance_proved']
    else:
        with pytest.raises(ValueError):reconcile_advance_read(proof,review,digest)
