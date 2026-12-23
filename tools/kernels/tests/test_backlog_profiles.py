"""Pad-level regressions for firmware promoted from the backlog."""

import pytest

from kernels import load_program
from test_expansion_profiles import uart_bytes
from test_more_serial_peripherals import byte_bits, selected_transfers
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT


@pytest.mark.parametrize("name,command,response", [
    ("adxl345_spi_xyz", 0xF2, [0xFF, 0x01, 0x80, 0xFF, 0x34, 0x12]),
    ("max31856_spi_sample", 0x0C, [0xFE, 0x34, 0x20, 0x01]),
])
def test_burst_spi_mode3_with_late_host_drain(name, command, response):
    chip = Chip(lanes=2, host_fifo_depth=1)
    load_program(chip, name)
    for reply in (response, response[::-1]):
        chip.host_push(0, tag=TAG_EVENT)
        frames, idle = selected_transfers(chip, [byte_bits([0xA5, *reply])],
                                         clocks=12_000, idle=1)
        assert frames == [byte_bits([command] + [0] * len(reply))]
        assert idle == []
        words = []
        for _ in reply:
            words.append(chip.host_out.popleft())
            chip.run_for(200)
        assert words == [(TAG_DATA, value) for value in reply]
        assert not chip.host_out


def test_w25q_status_busy_write_enable_then_ready():
    chip = Chip(lanes=1, host_fifo_depth=1)
    load_program(chip, "w25q_status_read")
    for value in (3, 2, 0):
        chip.host_push(0xFE, tag=TAG_EVENT)
        frames, idle = selected_transfers(chip, [byte_bits([0xAA, value])], clocks=3000)
        assert frames == [byte_bits([0x05, 0xFF])]
        assert idle == []
        assert list(chip.host_out) == [(TAG_DATA, value)]
        chip.host_out.popleft()


def test_sd_cmd58_ocr_busy_capacity_and_voltage():
    chip = Chip(lanes=2, host_fifo_depth=1)
    load_program(chip, "sd_spi_cmd58")
    for r1, ocr_high in ((1, 0), (0, 0xC0)):
        chip.host_push(0, tag=TAG_EVENT)
        response = [0xFF, 0xFF, r1, ocr_high, 0xFF, 0x80, 0, 0xFF]
        frames, idle = selected_transfers(chip, [byte_bits([0xFF] * 6 + response)], clocks=31_000)
        assert frames == [byte_bits([0x7A, 0, 0, 0, 0, 0xFD] + [0xFF] * 8)]
        assert idle == [1] * 8
        for index in range(0, 8, 2):
            assert chip.host_out.popleft() == (TAG_DATA, response[index] << 8 | response[index + 1])
            chip.run_for(100)
        assert not chip.host_out


def test_midi_control_change_channel_and_full_status():
    chip = Chip(lanes=1)
    load_program(chip, "midi_control_change_tx", CHANNEL=16)
    for word in (0x877F, 0x4000, 0x0BB5):
        chip.host_push(word)
    assert uart_bytes(chip, 31250, 160_000) == bytes([0xBF, 7, 127, 0xBF, 64, 0, 0xBF, 11, 0x35])


def test_dali_backward_byte_and_idle():
    chip = Chip(lanes=1)
    load_program(chip, "dali_backward_tx")
    chip.host_push(0xFFB2)
    half = 1894 * 11
    line = bytearray()
    for _ in range(23 * half):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    start = line.index(0)
    bits = [1] + byte_bits([0xB2])
    halves = [level for bit in bits for level in (1 - bit, bit)]
    for index, expected in enumerate(halves):
        assert line[start + index * half:start + (index + 1) * half].count(expected) == half
    assert all(line[start + len(halves) * half:])


@pytest.mark.parametrize("command", [0x35, 0x75])
def test_rc5_extended_command_field_inversion(command):
    chip = Chip(lanes=1)
    load_program(chip, "ir_rc5_extended_tx")
    address, toggle = 0x16, 1
    chip.host_push((toggle << 12) | (address << 7) | command)
    half = 44_450
    rises = []
    pin = 0
    for clock in range(29 * half):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not pin:
            rises.append(clock)
        pin = level
    start = rises[0] - half
    bits = [1, int(command < 64), toggle]
    bits.extend((address >> bit) & 1 for bit in range(4, -1, -1))
    bits.extend((command >> bit) & 1 for bit in range(5, -1, -1))
    for index, mark in enumerate(level for bit in bits for level in (1 - bit, bit)):
        left = start + index * half + 100
        right = left + half - 200
        count = sum(left <= edge < right for edge in rises)
        assert 30 <= count <= 33 if mark else count == 0


def test_iec62056_unaddressed_signon_7e1():
    chip = Chip(lanes=1)
    load_program(chip, "iec62056_signon_tx", BIT_US=40)
    chip.run_for(12_000)
    chip.host_push(0, tag=TAG_EVENT)
    # Use an accelerated tick value for the regression. The default
    # bit is 3333 of the same 1-us ticks.
    bit_time = 40 * 50
    expected = []
    for value in b"/?!\r\n":
        data = [(value >> bit) & 1 for bit in range(7)]
        expected.extend([0, *data, sum(data) % 2, 1])
    line = bytearray()
    for _ in range((len(expected) + 2) * bit_time):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    start = line.index(0)
    for index, bit in enumerate(expected):
        assert line[start + index * bit_time:start + (index + 1) * bit_time].count(bit) == bit_time
    assert all(line[start + len(expected) * bit_time:])


def test_ultrasonic_trigger_and_echo_width():
    chip = Chip(lanes=1)
    load_program(chip, "ultrasonic_echo")
    chip.settle_inputs(ui=0)
    chip.cycle = (32768 - 100) * 50
    for width in (733, 320):
        chip.host_push(0, tag=TAG_EVENT)
        trigger = bytearray()
        for _ in range(1000):
            chip.step()
            trigger.append(chip.outputs()[0] & 1)
        start = trigger.index(1)
        assert trigger[start:start + 500] == bytearray([1] * 500)
        assert not any(trigger[start + 500:])
        assert not chip.host_out
        chip.ui_in = 1
        chip.run_for(width * 50)
        chip.ui_in = 0
        chip.run_for(500)
        assert chip.host_out.popleft() == (TAG_DATA, width)


def test_mcp2515_spi_register_address_and_reply():
    chip = Chip(lanes=1)
    load_program(chip, "mcp2515_spi_read")
    chip.host_push(0x0E)
    chip.host_push(0x2D)
    replies = [byte_bits([0xFF, 0, 0x80]), byte_bits([0x7F, 0xFF, 0x20])]
    assert selected_transfers(chip, replies)[0] == [
        byte_bits([3, 0x0E, 0]), byte_bits([3, 0x2D, 0])
    ]
    assert list(chip.host_out) == [(TAG_DATA, 0x80), (TAG_DATA, 0x20)]


def test_left_justified_audio_stereo_word_alignment():
    chip = Chip(lanes=1)
    load_program(chip, "audio_left_justified_tx")
    words = [0x8001, 0x7FFE, 0x1357, 0xFEDC]
    for word in words:
        chip.host_push(word)
    beats = []
    previous = 0
    for clock in range(2600):
        chip.step()
        pins = chip.outputs()[0]
        bit_clock = pins & 1
        if bit_clock and not previous:
            beats.append((clock, (pins >> 2) & 1, (pins >> 1) & 1))
        previous = bit_clock
    expected = []
    for index, word in enumerate(words):
        expected.extend((1 - (index % 2), (word >> bit) & 1) for bit in range(15, -1, -1))
    assert [(ws, data) for _, ws, data in beats] == expected
    assert all(stop[0] - start[0] in (32, 33) for start, stop in zip(beats, beats[1:]))
