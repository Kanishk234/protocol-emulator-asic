"""Wire checks for XMODEM-CRC, JVC infrared, and a SPI DAC."""

from binascii import crc_hqx

import pytest

from kernels import load_program
from protomodels import uart
from tripsim import Chip
from tripsim.isa import TAG_EVENT


def test_xmodem_blocks_restart_and_number_wrap():
    chip = Chip(lanes=1)
    load_program(chip, "xmodem_crc_tx", BAUD=250_000)
    chip.host_push(0xFE, tag=TAG_EVENT)
    chip.host_push(0x99)  # Replace an incomplete block before anything goes on the wire.
    blocks = [(255, bytes(range(128))), (0, bytes(range(255, 127, -1)))]
    expected = bytearray()
    for number, payload in blocks:
        chip.host_push(number, tag=TAG_EVENT)
        for value in payload:
            chip.host_push(value)
        expected.extend((1, number, 255 - number))
        expected.extend(payload)
        expected.extend(crc_hqx(payload, 0).to_bytes(2, "big"))

    line = bytearray()
    for _ in range((len(expected) * 10 + 100) * 200):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    assert uart.decode(line, 200) == [(value, True) for value in expected]


@pytest.mark.parametrize("gain,buffered,prefix", [(1, 0, 0x3000), (0, 1, 0x5000)])
def test_mcp4921_configuration_data_and_shutdown(gain, buffered, prefix):
    chip = Chip(lanes=1)
    load_program(chip, "mcp4921_dac", GAIN_ONE=gain, BUFFERED=buffered)
    for command in (0x0123, 0x0FFF, 0x8555):
        chip.host_push(command)

    words, bits = [], []
    previous_clock, previous_cs = 0, 1
    for _ in range(6000):
        chip.step()
        pins = chip.outputs()[0]
        clock, cs = pins & 1, (pins >> 2) & 1
        if clock and not previous_clock:
            assert not cs
            bits.append((pins >> 1) & 1)
        if cs and not previous_cs:
            assert not clock and len(bits) == 16
            words.append(int("".join(map(str, bits)), 2))
            bits.clear()
        previous_clock, previous_cs = clock, cs

    assert words == [prefix | 0x123, prefix | 0xFFF, (prefix & ~0x1000) | 0x555]
    assert not bits


def test_jvc_leader_payload_and_stop_mark():
    chip = Chip(lanes=1)
    load_program(chip, "ir_jvc16_tx")
    word = 0xA53C
    chip.host_push(word)

    marks = []
    previous = 0
    for clock in range(2_650_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not previous:
            if not marks or clock - marks[-1][-1] > 1500:
                marks.append([])
            marks[-1].append(clock)
        previous = level

    assert len(marks) == 18
    assert 317 <= len(marks[0]) <= 320
    assert all(19 <= len(mark) <= 21 for mark in marks[1:])
    assert all(b - a in (1319, 1320) for mark in marks for a, b in zip(mark, mark[1:]))
    bits = [(word >> index) & 1 for index in range(16)]
    intervals = [12_600 * 50] + [525 * 50 * (4 if bit else 2) for bit in bits]
    assert all(abs(second[0] - first[0] - interval) <= 1
               for first, second, interval in zip(marks, marks[1:], intervals))
