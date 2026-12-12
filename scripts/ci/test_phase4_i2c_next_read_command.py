"""Reject corrupt native ACK/reply/fabric/TX witness histories."""
import pytest
from phase4_i2c_next_read_command import FIELDS, validate_reply


def example(delay=4):
    rows = [{n: 0 for n in FIELDS} for _ in range(4+delay)]
    for i, r in enumerate(rows):
        r.update(active=1, controller_done=int(i >= 3), second_command_done=int(i == len(rows)-1),
                 memory_valid=1, memory_seq=int(i < 4), memory_token=255,
                 l0_reply_head=255, controller_head=0, tx_head=0x70ff)
    rows[0].update(command_take=1, tx_head=0)
    rows[1]['command_take'] = 1
    rows[2]['memory_take'] = 2
    rows[4]['lane_take'] = 2
    rows[-2]['command_take'] = 1
    rows[-1].update(native_reply_word=255, l0_reply_word=255, next_command_word=0x70ff)
    return rows


def test_native_next_command_history():
    r = validate_reply(example())
    assert r['ack_to_command_clocks'] == 4
    assert r['publication_clock'] == r['l0_take_clock'] == 4


@pytest.mark.parametrize('fault', ['controller', 'publication', 'seq', 'head', 'take',
                                  'tx', 'late', 'marker', 'unknown', 'endpoint'])
def test_corrupt_native_next_command_rejected(fault):
    rows = example(10 if fault == 'late' else 4)
    if fault == 'controller':
        rows[2]['controller_head'] = 1
    elif fault == 'publication':
        rows[4]['memory_token'] = 254
    elif fault == 'seq':
        rows[4]['memory_seq'] = 1
    elif fault == 'head':
        rows[4]['l0_reply_head'] = 254
    elif fault == 'take':
        rows[4]['lane_take'] = 0
    elif fault == 'tx':
        rows[-2]['tx_head'] = 0x70fe
    elif fault == 'marker':
        rows[-1]['next_command_word'] = 0
    elif fault == 'unknown':
        rows[3]['memory_seq'] = None
    elif fault == 'endpoint':
        rows[-1]['second_command_done'] = 0
    with pytest.raises(ValueError):
        validate_reply(rows)
