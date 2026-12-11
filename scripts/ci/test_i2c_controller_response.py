"""Controller extension retains prior output/data oracles and scopes."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_controller_response import prepare,SUFFIX


def test_controller_suffix_preserves_prior_assertions_and_legal_low_tail(tmp_path):
    a=tmp_path/'old';b=tmp_path/'new';owners(a);prepare(b)
    original=(a/'service.sv').read_text();text=(b/'service.sv').read_text()
    for expression in re.findall(r'assert\((.*?)\);',original,re.S):
        expression=re.sub(r'\brunning\b','prefix_running',expression)
        if expression=='!target_low && raw_sda && !target_oe':
            expression='!target_low && raw_sda==master_sda && !target_oe'
        assert 'assert('+expression+');' in text
    assert 'assert(raw_sda && read_samples<8);' in text
    assert 'wire prefix_running=active && !done;' in text
    assert '.live(running)' in text and '.run(running)' in text
    assert 'phase>=8 ? controller_bit' in text
    assert '8: phase<=9;' in text and '9: phase<=10;' in text
    assert 'assert(controller_age<=20);' in SUFFIX and 'assume(' not in SUFFIX


def test_controller_faults_target_actual_delivery(tmp_path):
    prepare(tmp_path);text=(tmp_path/'service.sv').read_text()
    assert text.count(' : rx_data;')==1
    assert text.count('assign memory_take={running && available[3]')==1
    config=(tmp_path/'proof.sby').read_text()
    assert 'proof: mode prove' in config and 'proof: abc pdr' in config
    assert 'cover: depth 280' in config
