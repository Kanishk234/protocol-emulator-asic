"""Controller extension retains prior output/data oracles and scopes."""
from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from formal_i2c_read_pad_owners import prepare as owners
from formal_i2c_controller_response import prepare,SUFFIX,INVARIANTS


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
    assert 'wire running=active && !controller_done && (!done || is_read);' in text
    assert '.live(running)' in text and '.run(running)' in text
    assert 'phase>=8 ? controller_bit' in text
    assert '8: phase<=9;' in text and '9: phase<=10;' in text
    assert 'assert(controller_age<=20);' in SUFFIX and 'assume(' not in SUFFIX
    assert 'if(active) assert(phase<=10 && age<=limit);' in SUFFIX


def test_controller_faults_target_actual_delivery(tmp_path):
    prepare(tmp_path);text=(tmp_path/'service.sv').read_text()
    assert text.count(' : rx_data;')==1
    assert text.count('assign memory_take={running && available[3]')==1
    config=(tmp_path/'proof.sby').read_text()
    assert 'proof: mode prove' in config and 'proof: smtbmc z3' in config
    assert 'cover: depth 280' in config


def test_suffix_invariants_are_asserted_and_observation_is_read_only(tmp_path):
    a=tmp_path/'old';b=tmp_path/'new';owners(a);prepare(b)
    assert 'assume(' not in INVARIANTS
    assert 'assert(rx_valid && rx_seq==controller_rx_seen);' in INVARIANTS
    assert 'if(active && !done)' in INVARIANTS
    assert 'if(active && first_reply_published)' in INVARIANTS
    assert 'if(active && first_cache_consumed)' in INVARIANTS
    assert 'if(active) assert(!lane_pending[2]);' in INVARIANTS
    assert 'assert(memory_stage==2 && want && address[0] && !response_due);' in INVARIANTS
    assert 'if(active && phase>=7) assert(is_read && ack_finished);' in INVARIANTS
    assert 'if(active && done && is_read) assert(phase>=8 && ack_finished);' in INVARIANTS
    assert 'assert(!controller_wait && controller_age==0 && received_controller==0);' in INVARIANTS
    for name,removals in {
        'trw_sync.v': [('q,\n    output wire [W-1:0] formal_s1','q'),('    assign formal_s1=s1;\n','')],
        'trw_pin_unit.v': [('formal_timed,\n    output wire [5:0] formal_input_history','formal_timed'),
                           ('    assign formal_input_history={a_in,a_prev,b_in,b_prev,sel,sel_q};\n','')]
    }.items():
        text=(b/name).read_text()
        for old,new in removals:text=text.replace(old,new)
        assert text==(a/name).read_text()
