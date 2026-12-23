"""Decode the modeled one-wire humidity sensor response at the pad."""

from kernels import load_program
from tripsim import Chip


def test_dht11_target_ignores_short_start_and_sends_checked_sample():
    chip = Chip(lanes=1)
    load_program(chip, "dht11_target", HUMIDITY=67, TEMPERATURE=23)
    chip.settle_inputs(uio=1)

    def hold(level, clocks, collect=None):
        for _ in range(clocks):
            _, out, enable = chip.outputs()
            assert not out & enable & 1
            line = int(level and not enable & 1)
            if collect is not None:
                collect.append(line)
            chip.uio_in = line
            chip.step()

    hold(0, 500 * 50)
    quiet = bytearray()
    hold(1, 400 * 50, quiet)
    assert all(quiet)

    hold(0, 18_500 * 50)
    waveform = bytearray()
    hold(1, 6000 * 50, waveform)
    falling = [index for index in range(1, len(waveform))
               if waveform[index - 1] and not waveform[index]]
    rising = [index for index in range(1, len(waveform))
              if not waveform[index - 1] and waveform[index]]
    assert len(falling) == len(rising) == 42
    assert 20 * 50 <= falling[0] <= 45 * 50
    assert abs(rising[0] - falling[0] - 80 * 50) <= 1
    assert abs(falling[1] - rising[0] - 80 * 50) <= 1
    assert all(abs(b - a - 50 * 50) <= 1 for a, b in zip(falling[1:], rising[1:]))
    pulse_widths = [b - a for a, b in zip(rising[1:41], falling[2:42])]
    assert all(abs(width - 27 * 50) <= 1 or abs(width - 70 * 50) <= 1 for width in pulse_widths)
    value = sum(int(width > 50 * 50) << (39 - index) for index, width in enumerate(pulse_widths))
    assert value.to_bytes(5, "big") == bytes([67, 0, 23, 0, 90])
    assert waveform[-1] == 1
