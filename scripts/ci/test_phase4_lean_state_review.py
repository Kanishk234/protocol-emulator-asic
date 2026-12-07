"""Reject unproved or out-of-scope disabled-state coverage explanations."""
import json
import pytest
from phase4_coverage import ROOT
from phase4_lean_state_review import classify,validate_proof,WIDTHS
import phase4_lean_constant_review as lean


def meta(signal):
    f,h,page=lean.SCOPES['tx']
    return dict(f=f,h=h,page=page,o=signal+':0->1')


@pytest.mark.parametrize('signal,width',list(WIDTHS.items()))
def test_exact_proved_bit_bounds(signal,width):
    assert classify(meta(signal+'[0]'))==signal
    assert classify(meta(signal+f'[{width-1}]'))==signal
    assert classify(meta(signal+f'[{width}]')) is None


@pytest.mark.parametrize('field,value',[('h','chip.g_unit[*]'),('page','v_toggle/trw_pin_tx__F1_U1'),
    ('f','src/vendor/trw_pin_tx.v'),('h','tb_pin.other')])
def test_no_cross_instance_or_full_credit(field,value):
    data=meta('ct[0]');data[field]=value
    assert classify(data) is None


def test_shared_timers_remain_dynamic():
    for signal in ['bt[0]','bt_i[0]','cn[0]','eq[0]','er[0]','other.ct[0]']:
        assert classify(meta(signal)) is None


@pytest.mark.parametrize('fault',['empty','stale','parameters','width','changed_function','bounded',
    'no_cover','no_witness','reset_pass','carrier_no_trace','pulse_pass'])
def test_incomplete_proofs_cannot_explain_counters(fault):
    d=json.loads((ROOT/'docs/reports/phase4_lean_disabled_state.json').read_text())
    if fault=='empty':d['source_sha256'].clear()
    elif fault=='stale':d['source_sha256']['src/trw_pin_tx.v']='0'*64
    elif fault=='parameters':d['parameters']['FULL']=1
    elif fault=='width':d['proved_zero_state_widths']['ct']=26
    elif fault=='changed_function':d['native_functional_text_unchanged']=False
    elif fault=='bounded':d['proofs']['safety']['engine']='smtbmc z3'
    elif fault=='no_cover':d['proofs']['reachable']['status']='UNKNOWN'
    elif fault=='no_witness':d['proofs']['reachable']['witnesses_sha256'].clear()
    elif fault=='reset_pass':d['mutation_controls']['bad_reset']['status']='PASS'
    elif fault=='carrier_no_trace':d['mutation_controls']['enable_carrier']['witnesses_sha256'].clear()
    else:d['mutation_controls']['enable_pulse']['status']='PASS'
    with pytest.raises((ValueError,KeyError)):validate_proof(d)


def test_current_native_proof_is_accepted():
    validate_proof(json.loads((ROOT/'docs/reports/phase4_lean_disabled_state.json').read_text()))
