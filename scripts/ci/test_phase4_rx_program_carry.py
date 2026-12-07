import copy
import pytest
from phase4_rx_program_carry import validate_changes,validate_no_reset
import tripwire_spec as S


def fixture():
    bridge={'results':{'no_reset':{
        'safety':{'status':'PASS','engine':'abc pdr'},
        'reachable':{'status':'PASS','cover_steps':[3,18]},
        'relaxed_context':{'status':'FAIL','witnesses_sha256':{'trace.vcd':'a'*64}}}}}
    return bridge,{'U0':['0000']*32,'U1':['0000']*32}


def test_exact_rx_substitution_accepts():
    validate_changes({'src/trw_pin_rx.v':'old','other':'same'},
                     {'src/trw_pin_rx.v':'new','other':'same'},'old')
    validate_no_reset(*fixture())


@pytest.mark.parametrize('fault',['missing','other','wrong_reference','no_change'])
def test_unproved_dependency_change_rejects(fault):
    old={'src/trw_pin_rx.v':'old','other':'same'};new={'src/trw_pin_rx.v':'new','other':'same'}
    if fault=='missing':del new['other']
    if fault=='other':new['other']='changed'
    if fault=='wrong_reference':old['src/trw_pin_rx.v']='wrong'
    if fault=='no_change':new=copy.copy(old)
    with pytest.raises(ValueError):validate_changes(old,new,'old')


@pytest.mark.parametrize('fault',['bounded','no_proof','missing_cover','missing_control','enabled_reset','missing_word'])
def test_invalid_profile_or_evidence_rejects(fault):
    bridge,pins=fixture();proof=bridge['results']['no_reset']
    if fault=='bounded':proof['safety']['engine']='smtbmc z3'
    if fault=='no_proof':proof['safety']['status']='ERROR'
    if fault=='missing_cover':proof['reachable']['cover_steps']=[]
    if fault=='missing_control':proof['relaxed_context']['witnesses_sha256']={}
    if fault=='enabled_reset':
        bit,_,_=S.PIN_CFG_FIELDS['ev_reset'];pins['U1'][bit//16]=f'{1<<(bit%16):04x}'
    if fault=='missing_word':pins['U0'].pop()
    with pytest.raises(ValueError):validate_no_reset(bridge,pins)
