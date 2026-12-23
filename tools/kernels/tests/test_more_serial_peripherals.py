"""Clock-edge checks for serial peripheral firmware profiles."""

import pytest

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT


def byte_bits(values, lsb_first=False):
    order = range(8) if lsb_first else range(7, -1, -1)
    return [(value >> bit) & 1 for value in values for bit in order]


def selected_transfers(chip, responses, clocks=20_000, idle=0):
    """Sample SDI on rises and drive SDO on falls, with an active-low select."""
    observed, deselected = [], []
    bits = []
    selected, previous_clock, index = False, idle, -1
    for _ in range(clocks):
        chip.step()
        pins = chip.outputs()[0]
        clock, data, cs = pins & 1, (pins >> 1) & 1, (pins >> 2) & 1
        if not selected and not cs:
            index += 1
            bits = []
            if idle == 0:
                chip.ui_in = responses[index][0] if responses else 0
        if cs and selected:
            assert clock == idle
            observed.append(bits)
        if clock and not previous_clock:
            (bits if not cs else deselected).append(data)
        if not clock and previous_clock and not cs and responses:
            reply = responses[index]
            chip.ui_in = reply[len(bits)] if len(bits) < len(reply) else 1
        previous_clock, selected = clock, not cs
    assert not selected
    return observed, deselected


@pytest.mark.parametrize(("program", "commands", "expected", "idle"), [
    ("tm1638_display", [(TAG_EVENT, 0x44), (TAG_DATA, 0x057F), (TAG_EVENT, 0x8B)],
     [byte_bits([0x44], True), byte_bits([0xC5, 0x7F], True), byte_bits([0x8B], True)], 0),
    ("ht1621_lcd_write", [(TAG_DATA, 0x120B), (TAG_DATA, 0x0406)],
     [[1, 0, 1, 0, 1, 0, 0, 1, 0, 1, 1, 0, 1], [1, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 0]], 0),
    ("ht1621_lcd_command", [(TAG_DATA, 0x01), (TAG_DATA, 0x03)],
     [[1, 0, 0] + byte_bits([0x01]) + [0], [1, 0, 0] + byte_bits([0x03]) + [0]], 0),
    ("adxl345_spi_write", [(TAG_DATA, 0x2D08), (TAG_DATA, 0xF10B)],
     [byte_bits([0x2D, 0x08]), byte_bits([0x31, 0x0B])], 1),
])
def test_display_and_register_writes(program, commands, expected, idle):
    chip = Chip(lanes=1)
    load_program(chip, program)
    for tag, value in commands:
        chip.host_push(value, tag=tag)
    assert selected_transfers(chip, [], idle=idle)[0] == expected


def test_mcp3208_twelve_bit_result_and_channel():
    chip = Chip(lanes=1)
    load_program(chip, "mcp3208_controller")
    channels = (0, 3, 4, 7)
    values = (0x000, 0xFFF, 0xA51, 0x001)
    for chan in channels:
        chip.host_push(chan)
    replies = [byte_bits([0xFF, 0xE0 | value >> 8, value & 255]) for value in values]
    assert selected_transfers(chip, replies)[0] == [
        byte_bits([0x06 | (chan >> 2), (chan & 3) << 6, 0]) for chan in channels
    ]
    assert list(chip.host_out) == [(TAG_DATA, value) for value in values]


def test_adxl345_register_reads_in_spi_mode3():
    chip = Chip(lanes=1)
    load_program(chip, "adxl345_spi_read")
    registers, values = (0x00, 0x32, 0x33), (0xE5, 0xAF, 0xFF)
    for reg in registers:
        chip.host_push(reg)
    assert selected_transfers(chip, [byte_bits([0xFF, value]) for value in values], idle=1)[0] == [
        byte_bits([0x80 | reg, 0]) for reg in registers
    ]
    assert list(chip.host_out) == [(TAG_DATA, value) for value in values]


def test_sd_spi_reset_clocks_command_and_response_window():
    chip = Chip(lanes=2, host_fifo_depth=1)
    load_program(chip, "sd_spi_cmd0")
    chip.host_push(0, tag=TAG_EVENT)
    response_bytes = [0xFF, 0xFF, 0x01, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF]
    reply = byte_bits([0xFF] * 6 + response_bytes)
    frames, idle_bits = selected_transfers(chip, [reply], clocks=43_000)
    assert idle_bits == [1] * 80
    assert frames == [byte_bits([0x40, 0, 0, 0, 0, 0x95] + [0xFF] * 8)]
    observed = []
    for _ in range(4):
        assert chip.host_out
        observed.append(chip.host_out.popleft())
        chip.run_for(100)
    assert observed == [(TAG_DATA, (a << 8) | b) for a, b in zip(
        response_bytes[::2], response_bytes[1::2]
    )]


def test_ds1302_read_turnaround_and_register_order():
    chip = Chip(lanes=1)
    load_program(chip, "ds1302_rtc_read")
    registers, values = [0, 2, 7], [0x51, 0x23, 0x80]
    for reg in registers:
        chip.host_push(reg)
    previous_ce, previous_clock = 0, 0
    index = -1
    bits = []
    peer_data = 1
    for _ in range(13_000):
        outputs, out, enable = chip.outputs()
        clock, ce = outputs & 1, (outputs >> 1) & 1
        if ce and not previous_ce:
            index += 1
            bits = []
            peer_data = 1
        if ce and not clock and previous_clock and len(bits) >= 8:
            position = len(bits) - 8
            peer_data = (values[index] >> position) & 1 if position < 8 else 1
        wire = int(not (enable & 1) and peer_data)
        assert not out & enable & 1
        chip.uio_in = wire
        if ce and clock and not previous_clock:
            if len(bits) >= 8:
                assert not enable & 1
            bits.append(wire)
        if previous_ce and not ce:
            assert bits == byte_bits([0x81 | (registers[index] << 1), values[index]], True)
        previous_ce, previous_clock = ce, clock
        chip.step()
    assert index + 1 == len(registers) and previous_ce == 0
    assert list(chip.host_out) == [(TAG_DATA, value) for value in values]


@pytest.mark.parametrize(("name", "select_bit", "active", "command", "reply"), [
    ("tm1638_keys", 2, 0, 0x42, [0x01, 0x10, 0x22, 0x40]),
    ("ds1302_rtc_burst", 1, 1, 0xBF, [0x59, 0x42, 0x19, 0x26, 0x02, 0x03, 0x27, 0x80]),
])
def test_shared_data_multi_byte_capture_with_late_host_read(name, select_bit, active, command, reply):
    chip = Chip(lanes=2, host_fifo_depth=1)
    load_program(chip, name)
    chip.settle_inputs(uio=1)
    chip.host_push(0, tag=TAG_EVENT)
    response = byte_bits(reply, True)
    previous_clock = 0
    peer = 1
    observed = []
    for _ in range(16_000):
        pins, output, enable = chip.outputs()
        clock, select = pins & 1, (pins >> select_bit) & 1
        if select == active and previous_clock and not clock and len(observed) >= 8:
            index = len(observed) - 8
            peer = response[index] if index < len(response) else 1
        wire = int(peer and not enable & 1)
        assert not output & enable & 1
        if select == active and clock and not previous_clock:
            if len(observed) >= 8:
                assert not enable & 1
            observed.append(wire)
        chip.uio_in = wire
        previous_clock = clock
        chip.step()
    assert observed == byte_bits([command], True) + response
    received = []
    for _ in reply:
        received.append(chip.host_out.popleft())
        chip.run_for(100)
    assert received == [(TAG_DATA, value) for value in reply]
    assert not chip.host_out
