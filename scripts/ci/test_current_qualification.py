"""Qualification must reject bad semantics even when receipt hashes are updated."""
import copy
import hashlib
import json
from pathlib import Path
import shutil

import pytest

from verify_integrated_candidate import CURRENT_MANIFEST, MANIFEST, verify, verify_current_evidence, verify_signoff_config
from qualification_test_fixture import qualified_test_root

ROOT=qualified_test_root()


def write_json(path,row):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(row)+'\n')
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def qualification(tmp_path):
    legacy=json.loads((ROOT/MANIFEST).read_text())
    target=tmp_path/MANIFEST;target.parent.mkdir(parents=True);shutil.copyfile(ROOT/MANIFEST,target)
    names={'official':'phase3_official_green_47200778860.json',
           'timing':'phase3_official_functional_timing_47232256501.json',
           'protocols':'phase3_official_full_replay_47230863512.json'}
    data={kind:json.loads((ROOT/'docs/reports'/name).read_text()) for kind,name in names.items()}
    # Synthetic unit-test receipt, not published workflow evidence.
    data['showcases']=dict(passed=28,failed=0,selected_skips=0,identity=copy.deepcopy(data['protocols']['identity']))
    row=dict(historical_manifest_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
             physical_inputs=copy.deepcopy(data['official']['physical_inputs']),
             signoff_policy={'reference_config_sha256':legacy['physical_inputs']['src/config.json']},evidence={})
    for kind,value in data.items():
        name='receipts/'+kind+'.json'
        row['evidence'][kind]=dict(path=name,sha256=write_json(tmp_path/name,value))
    return tmp_path,row,data


def test_all_required_evidence_is_bound(qualification):
    root,row,_=qualification
    verify_current_evidence(root,row)


def test_complete_current_package_uses_new_inputs_and_retains_history(qualification):
    root,row,_=qualification
    legacy=json.loads((ROOT/MANIFEST).read_text())
    active=copy.deepcopy(legacy);active.update(row)
    active['signoff_policy']=copy.deepcopy(legacy['signoff_policy'])
    active['signoff_policy'].update(row['signoff_policy'])
    active['signoff_policy']['approved_config_sha256']=row['physical_inputs']['src/config.json']
    active['signoff_policy']['sram_pdn_apertures']={'decision':'D-196','derived_lef':'src/sram_pdn.lef',
        'sha256':'0095c96a61577d15f8ad3cdde3389978c3f3f45f40e194435b9659e69bcdee7d'}
    names=[*row['physical_inputs'],active['signoff_policy']['reference_config'],
           'tools/tripwire_spec.py','.github/workflows/gds.yaml','spec/tripwire.yaml']
    for name in names:
        target=root/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target)
    write_json(root/CURRENT_MANIFEST,active)
    result=verify(root)
    assert result['physical_inputs_match'] and result['official_workflow_unchanged']
    assert (root/MANIFEST).read_bytes()==(ROOT/MANIFEST).read_bytes()


@pytest.mark.parametrize('fault', ['setup','boolean_setup','hold','corner','timing_failed',
                                  'routing','boolean_count','viewer','netlist','sigrok',
                                  'protocol_count','showcase_count','skipped','spef'])
def test_updated_hash_cannot_bless_a_failed_gate(qualification,fault):
    root,row,data=qualification
    corner='nom_slow_1p08V_125C'
    if fault=='setup':data['timing']['functional_setup'][corner]['worst_reported_setup_slack_ns']=-.001
    elif fault=='boolean_setup':data['timing']['functional_setup'][corner]['worst_reported_setup_slack_ns']=True
    elif fault=='hold':data['official']['hold_ws_ns']['nom_fast_1p32V_m40C']=.049
    elif fault=='corner':del data['timing']['functional_setup'][corner]
    elif fault=='timing_failed':data['timing']['passed']=False
    elif fault=='routing':data['official']['metrics']['route__drc_errors']=1
    elif fault=='boolean_count':data['official']['metrics']['route__drc_errors']=False
    elif fault=='viewer':data['official']['jobs']['viewer']='failure'
    elif fault=='netlist':data['showcases']['identity']['netlist_sha256']='wrong'
    elif fault=='sigrok':data['protocols']['identity']['sigrok_required']=False
    elif fault=='protocol_count':data['protocols']['passed']=21
    elif fault=='showcase_count':data['showcases']['passed']=27
    elif fault=='skipped':data['showcases']['selected_skips']=1
    else:data['timing']['input_sha256']['synthetic.spef']='wrong'
    for kind,value in data.items():row['evidence'][kind]['sha256']=write_json(root/row['evidence'][kind]['path'],value)
    with pytest.raises(ValueError):verify_current_evidence(root,row)


@pytest.mark.parametrize('knob,value',[('CLOCK_PERIOD',25),('GRT_ALLOW_CONGESTION',True),
                                    ('RUN_KLAYOUT_DRC',False),('GRT_RESIZER_HOLD_SLACK_MARGIN',0)])
def test_d196_does_not_authorize_other_config_changes(tmp_path,knob,value):
    legacy=json.loads((ROOT/MANIFEST).read_text());policy=copy.deepcopy(legacy['signoff_policy'])
    reference=tmp_path/policy['reference_config'];reference.parent.mkdir(parents=True)
    shutil.copyfile(ROOT/policy['reference_config'],reference)
    (tmp_path/'src').mkdir()
    shutil.copyfile(ROOT/'src/sram_pdn.lef',tmp_path/'src/sram_pdn.lef')
    config=json.loads((ROOT/'src/config.json').read_text());config[knob]=value
    policy['approved_config_sha256']=write_json(tmp_path/'src/config.json',config)
    policy['reference_config_sha256']=legacy['physical_inputs']['src/config.json']
    policy['sram_pdn_apertures']={'decision':'D-196','derived_lef':'src/sram_pdn.lef',
        'sha256':'0095c96a61577d15f8ad3cdde3389978c3f3f45f40e194435b9659e69bcdee7d'}
    row=dict(signoff_policy=policy,physical_inputs={})
    with pytest.raises(ValueError,match='Physical recipe differs'):verify_signoff_config(tmp_path,row)
