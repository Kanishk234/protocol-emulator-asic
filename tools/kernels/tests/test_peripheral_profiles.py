"""Independent wire checks for small serial, display and IR peripherals."""

import pytest

from kernels import load_program
from protomodels import uart
from tripsim import Chip


@pytest.mark.parametrize("channel", (1, 16))
def test_midi_note_messages(channel):
    chip = Chip(lanes=1)
    load_program(chip, "midi_note_tx", CHANNEL=channel)
    chip.host_push((99 << 7) | 60)
    chip.host_push((1 << 15) | (127 << 7) | 1)
    line = bytearray()
    for _ in range(115_000):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    assert uart.decode(line, 1600) == [
        (value, True) for value in (0x90 + channel - 1, 60, 99, 0x80 + channel - 1, 1, 127)
    ]


def test_max7219_latches_each_register_write():
    chip = Chip(lanes=1)
    load_program(chip, "max7219_display")
    commands = (0x0F00, 0x090F, 0x0B03, 0x0C01, 0x0107)
    for command in commands:
        chip.host_push(command)
    words, captured = [], []
    clock, load = 0, 1
    for _ in range(5000):
        chip.step()
        pins = chip.outputs()[0]
        next_clock, next_load = pins & 1, (pins >> 2) & 1
        if next_clock and not clock:
            assert not next_load
            captured.append((pins >> 1) & 1)
        if next_load and not load:
            assert not next_clock and len(captured) == 16
            words.append(int("".join(map(str, captured)), 2))
            captured.clear()
        clock, load = next_clock, next_load
    assert words == list(commands)
    assert not captured


def test_sirc12_carrier_and_bit_order():
    chip = Chip(lanes=1)
    load_program(chip, "ir_sirc12_tx")
    command, address = 0x53, 0x13
    word = (address << 7) | command
    chip.host_push(word)
    marks = []
    previous = 0
    for clock in range(1_300_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not previous:
            if not marks or clock - marks[-1][-1] > 1250:
                marks.append([])
            marks[-1].append(clock)
        previous = level

    # 40 kHz: leader is 96 carrier cycles, symbols are 24 or 48.
    bits = [(word >> bit) & 1 for bit in range(12)]
    counts = [96] + [48 if bit else 24 for bit in bits]
    assert [len(mark) for mark in marks] == counts
    for mark in marks:
        assert all(b - a == 1250 for a, b in zip(mark, mark[1:]))
    assert [next_mark[0] - mark[0] for mark, next_mark in zip(marks, marks[1:])] == [
        count * 1250 + 30_000 for count in counts[:-1]
    ]
