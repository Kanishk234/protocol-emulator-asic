"""The repair experiment changes one optimization target and weakens no gate."""
import copy
import json
from pathlib import Path
import sys

import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/ci'))
from phase4_rc1_setup_margin import candidate,failures,CORNERS,KEY,sta_config


def test_only_setup_repair_target_changes():
    original=json.loads((ROOT/'src/config.json').read_text());before=copy.deepcopy(original)
    result=candidate(original)
    assert original==before
    assert {k for k in original if original[k]!=result[k]}=={KEY}
    assert result[KEY]==2.0 and result['CLOCK_PERIOD']==20


@pytest.mark.parametrize('field,value',[('CLOCK_PERIOD',25),
    ('GRT_ALLOW_CONGESTION',True),('PL_RESIZER_HOLD_SLACK_MARGIN',0),
    ('GRT_RESIZER_HOLD_SLACK_MARGIN',0),(KEY,1)])
def test_different_baseline_is_rejected(field,value):
    original=json.loads((ROOT/'src/config.json').read_text());original[field]=value
    with pytest.raises(ValueError):candidate(original)


def green_metrics():
    result={}
    for corner in CORNERS:
        for field in ['timing__setup_vio__count','timing__hold_vio__count',
            'design__max_cap_violation__count','design__max_slew_violation__count',
            'design__max_fanout_violation__count']:
            result[field+'__corner:'+corner]=0
        result['timing__setup__ws__corner:'+corner]=0
        result['timing__hold__ws__corner:'+corner]=0.05
    result.update({k:0 for k in ['route__antenna_violation__count','route__drc_errors',
        'klayout__drc_error__count','design__lvs_error__count']})
    return result


@pytest.mark.parametrize('field,value',[
    ('timing__setup__ws__corner:'+CORNERS[1],-0.001),
    ('timing__hold__ws__corner:'+CORNERS[0],0.049),
    ('design__max_cap_violation__count__corner:'+CORNERS[0],1),
    ('route__antenna_violation__count',1),('route__drc_errors',1),
    ('klayout__drc_error__count',1),('design__lvs_error__count',1)])
def test_acceptance_rejects_every_material_regression(field,value):
    metrics=green_metrics();assert not failures(metrics)
    metrics[field]=value;assert failures(metrics)


def test_missing_acceptance_metric_is_rejected():
    metrics=green_metrics();del metrics['route__drc_errors']
    with pytest.raises(KeyError):failures(metrics)


def test_read_only_audit_changes_only_flow_and_report_hook():
    original=dict(CLOCK_PERIOD=20,PNR_SDC_FILE=None,SIGNOFF_SDC_FILE=None,
        CLOCK_UNCERTAINTY_CONSTRAINT=0.25,TIMING_DERATE_CONSTRAINT=5,
        meta={'version':1,'flow':'Classic'})
    result=sta_config(original)
    assert {k for k in result.keys()|original.keys() if result.get(k)!=original.get(k)}=={
        'meta','STA_EXTRA_CORNER_TCL_FILE'}
    assert result['meta']['flow']==['OpenROAD.STAPostPNR']


def test_nonfinite_slack_is_rejected():
    metrics=green_metrics();metrics['timing__setup__ws__corner:'+CORNERS[1]]=float('nan')
    with pytest.raises(ValueError):failures(metrics)


def test_placement_screen_leaves_post_route_setup_repair_at_zero():
    original = json.loads((ROOT / 'src/config.json').read_text())
    updated = candidate(original, 0.5, 'placement')
    assert updated == {**original, 'PL_RESIZER_SETUP_SLACK_MARGIN': 0.5}
    assert updated[KEY] == 0
