"""Two complete transactions with a fastest-host STOP/START command pair."""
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
from i2c_timing_reference import check_timing


def exercise(image, period):
    chip = Chip()
    chip.settle_inputs(uio=255)
    load(chip, image)
    target = I2CTarget(0x50, stretch=2 * period + 7)
    scl_trace, sda_trace = [], []
    next_host = 0
    def tick():
        _, out, oe = chip.outputs()
        scl = int(target.scl and not (oe & 2 and not out & 2))
        sda = int(target.sda and not (oe & 1 and not out & 1))
        chip.uio_in = 252 | scl << 1 | sda
        scl_trace.append(scl);sda_trace.append(sda)
        chip.step();target.step(scl, sda)
    def send(value, tag):
        nonlocal next_host
        while chip.cycle < next_host:
            tick()
        chip.host_push(value, tag)
        # A physical host write needs 40 SPI bits at >=8 system clocks each.
        next_host = chip.cycle + 320
    send(0, TAG_EVENT)
    for transaction, value in enumerate([0x5A, 0xA5]):
        for byte in [0xA0, value]:
            send(byte, TAG_DATA)
            for _ in range(30000):
                tick()
                if chip.host_out:
                    break
            assert list(chip.host_out) == [(TAG_DATA, 0)], list(chip.host_out)
            chip.host_out.clear()
            for _ in range(384):
                tick()
        send(0x8000, TAG_EVENT)
        if transaction == 0:
            send(0, TAG_EVENT)
    for _ in range(30000):
        tick()
        if len([e for e in target.log if e[0] == 'STOP']) == 2:
            break
    assert target.received == [0x5A, 0xA5], target.log
    assert chip.unit_flags == [0] * len(chip.pins), chip.unit_flags
    return check_timing(scl_trace, sda_trace, period)


@pytest.mark.parametrize('program', ['i2c_controller', 'i2c_controller_arbitration'])
@pytest.mark.parametrize('period', [500, 130])
def test_standard_timing_model(program, period):
    params = None if program == 'i2c_controller' and period == 130 else {'PERIOD': period}
    image, _ = compile_file(ROOT / 'programs' / (program + '.trw'), params)
    exercise(image, period)


def test_unsafe_fast_low_time_is_rejected():
    image, _ = compile_file(ROOT / 'programs/i2c_controller.trw', {'PERIOD': 124})
    with pytest.raises(AssertionError, match='low'):
        exercise(image, 130)


def test_missing_stop_bus_free_interval_is_rejected(tmp_path):
    text = (ROOT / 'programs/i2c_controller_arbitration.trw').read_text()
    anchor = '    load16 r3, GAP | PERIOD\n    out O0, r3, CTRL\n'
    assert text.count(anchor) == 1
    path = tmp_path / 'missing_gap.trw'
    path.write_text(text.replace(anchor, ''))
    image, _ = compile_file(path, {'PERIOD': 500})
    with pytest.raises(AssertionError):
        exercise(image, 500)


def test_scl_must_wait_for_scheduled_start(tmp_path):
    text = (ROOT / 'programs/i2c_controller_arbitration.trw').read_text()
    anchor = '    ldi r3, 0\n    out O0, r3, DATA\n    out O0, r3, DATA\n'
    assert text.count(anchor) == 1
    path = tmp_path / 'early_scl.trw'
    path.write_text(text.replace(anchor, ''))
    image, _ = compile_file(path, {'PERIOD': 500})
    with pytest.raises(AssertionError):
        exercise(image, 500)
