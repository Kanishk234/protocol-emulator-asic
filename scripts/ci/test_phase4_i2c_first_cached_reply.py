"""Reject incomplete/stale cold-cache evidence before ACK composition."""
import copy
import json
from pathlib import Path
import sys
import pytest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from formal_i2c_first_ack_composed import cache_dependency
from formal_i2c_first_address import compile_file


@pytest.fixture(scope='module')
def image():
    return compile_file(ROOT/'programs/i2c_target_eeprom_guard.trw')[0]


@pytest.fixture
def receipt():
    return json.loads((ROOT/'docs/reports/phase4_i2c_first_cached_reply.json').read_text())


def test_current_cold_interface_is_source_bound(image,receipt):
    assert cache_dependency(image,receipt)['proofs']['safety']['status']=='PASS'


@pytest.mark.parametrize('fault',['empty_sources','missing_rtl','extra_source','stale_source',
    'wrong_image','unproved','bounded_engine','missing_cover','missing_trace','control_pass','control_no_trace'])
def test_partial_or_reinterpreted_evidence_is_rejected(image,receipt,fault):
    if fault=='empty_sources':receipt['source_sha256'].clear()
    elif fault=='missing_rtl':del receipt['source_sha256']['src/trw_lane.v']
    elif fault=='extra_source':receipt['source_sha256']['unreviewed.sv']='0'*64
    elif fault=='stale_source':receipt['source_sha256']['src/trw_lane.v']='0'*64
    elif fault=='wrong_image':receipt['compiled_image_sha256']='0'*64
    elif fault=='unproved':receipt['proofs']['safety']['status']='UNKNOWN'
    elif fault=='bounded_engine':receipt['proofs']['safety']['engine']='smtbmc z3'
    elif fault=='missing_cover':receipt['proofs']['reachable']['status']='UNKNOWN'
    elif fault=='missing_trace':receipt['proofs']['reachable']['witnesses_sha256'].popitem()
    elif fault=='control_pass':receipt['mutation_controls']['wrong_reply']['status']='PASS'
    else:receipt['mutation_controls']['wrong_reply']['witnesses_sha256'].clear()
    with pytest.raises((ValueError,KeyError)):cache_dependency(image,receipt)
