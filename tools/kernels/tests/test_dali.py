"""Decode Manchester half-bits at the modeled DALI transmit pin."""

import pytest

from kernels import load_program
from tripsim import Chip


@pytest.mark.parametrize("ticks,words", [(1894, [0xFE02]), (30, [0xA5F0, 0x5A01])])
def test_dali_forward_frames(ticks, words):
    chip = Chip(lanes=1)
    load_program(chip, "dali_forward_tx", HALF_TICKS=ticks)
    for word in words:
        chip.host_push(word)
    half = ticks * 11
    starts = []
    line = bytearray()
    for clock in range((76 * len(words) - 32) * half):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    first = line.index(0)
    for index, word in enumerate(words):
        start = first + 74 * index * half
        starts.append(start)
        bits = [1] + [(word >> bit) & 1 for bit in range(15, -1, -1)]
        halves = [level for bit in bits for level in (1 - bit, bit)]
        for part, expected in enumerate(halves):
            window = line[start + part * half:start + (part + 1) * half]
            assert len(window) == half and window.count(expected) == half
        idle_end = starts[index] + (74 if index + 1 < len(words) else 40) * half
        assert all(line[start + 34 * half:idle_end])
