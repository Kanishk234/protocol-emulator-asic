"""Coverage accounting must depend on observed execution, not loaded stimulus."""
import sys
from pathlib import Path

import pytest
from functional_coverage import LaneCoverage

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
import tripwire_spec as S


def collector():
    return LaneCoverage(S.SLOT_FIELDS, call_op=S.OPS['CALL'], input_sources=[4, 5], output_dests=[4, 5])


def word(**values):
    return sum(value << S.SLOT_FIELDS[name][0] for name, value in values.items())


def observe(c, **overrides):
    sample=dict(words=[word(V=1)] + [0]*11, ready=0, selected=0, fire=False,
                flags={'state':0, 'value':0}, pending=0, input_available=3,
                output_free=3, waiting=False, evaluating=True)
    sample.update(overrides)
    c.sample(**sample)


def test_loaded_slots_do_not_earn_execution_credit():
    c=collector()
    observe(c)
    assert c.fires == 0
    assert not any(c.hits[name] for name in c.hits if name != 'implicit_block')


@pytest.mark.parametrize('ready,selected,fire', [(0,1,True),(3,3,True),(1,1,False),(4096,0,False)])
def test_invalid_native_selection_is_rejected(ready, selected, fire):
    with pytest.raises(ValueError):
        observe(collector(), ready=ready, selected=selected, fire=fire)


def test_observed_fire_credits_exact_fields_and_ready_count():
    c=collector()
    observe(c, words=[word(V=1, OP=2, DST=3, ASRC=6, BSEL=2, TE=1, HE=1)]+[0]*11,
            ready=3, selected=1, fire=True, waiting=True)
    assert c.hits['slot_fields'] == {(2,3,6,2)}
    assert c.hits['tag_head_enable'] == {(1,1)}
    assert c.hits['ready_count'] == {2}
    assert c.hits['urgent_waiting_routine'] == {(0,1)}


def test_call_ignores_output_destination_dependency():
    c=collector()
    observe(c, words=[word(V=1, OP=S.OPS['CALL'], DST=4)]+[0]*11, output_free=0)
    assert 'output' not in c.hits['implicit_block']
    observe(c, words=[word(V=1, OP=0, DST=4)]+[0]*11, output_free=0)
    assert 'output' in c.hits['implicit_block']


def test_disabled_or_wrong_state_slot_cannot_credit_stall():
    c=collector()
    observe(c, words=[word(V=0, ASRC=4), word(V=1, SE=1, SV=1, ASRC=4)]+[0]*10,
            input_available=0)
    assert not c.hits['implicit_block']
