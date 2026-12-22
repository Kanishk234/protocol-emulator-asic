"""Non-loss writes, NACK and stretch checks for the arbitration firmware."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
from tripc.compiler import compile_file
from tripc.load import load
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT
from protomodels.i2c import I2CTarget


def exercise(image, period, stretch, addressed):
    chip = Chip()
    chip.settle_inputs(uio=255)
    load(chip, image)
    target = I2CTarget(0x50, stretch=stretch)
    trace = []

    def tick():
        _, out, oe = chip.outputs()
        scl = int(target.scl and not (oe & 2 and not out & 2))
        sda = int(target.sda and not (oe & 1 and not out & 1))
        chip.uio_in = 252 | scl << 1 | sda
        trace.append((scl, sda))
        chip.step()
        target.step(scl, sda)

    chip.host_push(0, TAG_EVENT)
    values = [0xA0, 0x5A, 0xA5] if addressed else [0xA2]
    for value in values:
        chip.host_push(value, TAG_DATA)
        for _ in range(20000):
            tick()
            if chip.host_out:
                break
        assert list(chip.host_out) == [(TAG_DATA, 0 if addressed else 1)]
        chip.host_out.clear()
    chip.host_push(0x8000, TAG_EVENT)
    for _ in range(20000):
        tick()
        if target.log and target.log[-1] == ('STOP',):
            break
    assert [e for e in target.log if e[0] != 'ADDR'] == [('START',), ('STOP',)]
    assert target.received == ([0x5A, 0xA5] if addressed else [])
    assert chip.unit_flags == [0] * len(chip.pins), chip.unit_flags
    phases = {0: [], 1: []}
    previous, length = trace[0][0], 0
    for scl, _ in trace:
        if scl != previous:
            phases[previous].append(length)
            previous, length = scl, 0
        length += 1
    assert min(phases[0]) >= period // 2
    assert min(phases[1][1:]) >= period // 2
    return target, phases


@pytest.mark.parametrize('period', [500, 124])
@pytest.mark.parametrize('stretch_kind', ['none', 'short', 'long'])
@pytest.mark.parametrize('addressed', [True, False])
def test_normal_arbitration_firmware_model(period, stretch_kind, addressed):
    stretch = {'none': 0, 'short': 40, 'long': 2 * period + 7}[stretch_kind]
    image, _ = compile_file(ROOT / 'programs/i2c_controller_arbitration.trw', {'PERIOD': period})
    exercise(image, period, stretch, addressed)


def test_wrong_wire_data_is_rejected(tmp_path):
    text = (ROOT / 'programs/i2c_controller_arbitration.trw').read_text()
    assert text.count('out O0, r1, DATA') == 3
    path = tmp_path / 'wrong_data.trw'
    path.write_text(text.replace('out O0, r1, DATA', 'out O0, r3, DATA'))
    image, _ = compile_file(path, {'PERIOD': 500})
    with pytest.raises(AssertionError):
        exercise(image, 500, 0, True)
