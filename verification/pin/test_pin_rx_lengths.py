"""Check every RX SETN encoding through native TX command and linked RX paths."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from pinlib import DATA, PAD, PinTb, ctrl, encode, enum

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ['test_internal/pin/test_pin_rx_lengths.py', 'test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v', 'test_internal/pin/Makefile', 'scripts/ci/promoted_rtl.vlt',
    'spec/tripwire.yaml', 'tools/tripwire_spec.py'] + ['src/' + name for name in [
    'trw_pin_cfg.v', 'trw_pin_io.v', 'trw_pin_tx.v', 'trw_pin_rx.v',
    'trw_pin_bs.v', 'trw_pin_unit.v', 'trw_defs.vh', 'trw_assert.vh']]


def stamp():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
@cocotb.parametrize(order=[0, 1])
async def test_rx_setn_all_encodings(dut, order):
    before = stamp()
    tb = PinTb(dut)
    data_pad, clock_pad = PAD['ui0'], PAD['ui1']
    await tb.start(encode(pin_a=data_pad, pin_b=clock_pad,
        rxmode=enum('rxmode', 'linked_rx'), rx_edge=enum('rx_edge', 'rise'),
        rx_nbits=8, rx_nbits2=1, order=order), pads=0xffffff ^ (1 << clock_pad))
    cases = []
    for encoded in range(32):
        length = encoded if 1 <= encoded <= 16 else 16
        command_clock = tb.n + 5
        takes_before = len(tb.takes)
        tb.send(ctrl('SETN', 32 | encoded), at=command_clock)
        await tb.until(command_clock + 8)
        assert tb.takes[takes_before:] == [(command_clock, *ctrl('SETN', 32 | encoded))]
        first = tb.n + 5
        mask = (1 << length) - 1
        words = [0xa65d & mask, (~0xa65d) & mask]
        expected = []
        loads_before = len(tb.loads)
        for word_index, word in enumerate(words):
            bits = range(length - 1, -1, -1) if order else range(length)
            for bit_index, bit in enumerate(bits):
                clock = first + 8 * (length * word_index + bit_index)
                tb.drive(clock, data_pad, (word >> bit) & 1)
                tb.drive(clock + 4, clock_pad, 1)
                tb.drive(clock + 8, clock_pad, 0)
            expected.append((first + 8 * (length * (word_index + 1) - 1) + 6, DATA, word))
        await tb.until(expected[-1][0] + 6)
        assert tb.loads[loads_before:] == expected, (encoded, tb.loads[loads_before:], expected)
        cases.append(dict(encoded=encoded, length=length, command_clock=command_clock,
            publications=expected, words=words))
    assert len(tb.takes) == 32 and len(tb.loads) == 64
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    assert stamp() == before, 'RX SETN inputs changed during run'
    result = dict(full=bool(int(os.environ['FULL'])), order=order, cases=cases,
        source_sha256=before, simulator=cocotb.SIM_NAME, simulator_version=cocotb.SIM_VERSION,
        scope='Finite native RX SETN commands, all 32 encodings and repeated linked words; drained subscriber. No chip, arbitrary stream or physical timing claim.')
    prefix = os.environ.get('TRIPWIRE_RX_LENGTH_RESULT')
    if prefix:
        Path(prefix + f'-order{order}.json').write_text(json.dumps(result, indent=2) + '\n')
