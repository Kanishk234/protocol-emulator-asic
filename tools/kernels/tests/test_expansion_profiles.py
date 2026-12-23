"""Independent pad checks for additional bounded firmware roles."""

from functools import reduce
from operator import xor

import pytest

from kernels import load_program
from protomodels import uart
from test_more_serial_peripherals import byte_bits, selected_transfers
from test_rtu_and_rc6 import read_even_uart
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT


def test_ssd1306_three_wire_dc_prefix():
    chip = Chip(lanes=1)
    load_program(chip, "ssd1306_spi9_write")
    for word in (0x7FAE, 0xAA53, 0x00AF):
        chip.host_push(word)
    assert selected_transfers(chip, [])[0] == [
        [0] + byte_bits([0xAE]), [1] + byte_bits([0x53]), [0] + byte_bits([0xAF])
    ]


def test_mcp23s17_read_address_opcode_and_result():
    chip = Chip(lanes=1)
    load_program(chip, "mcp23s17_read", ADDRESS=5)
    for register in (0x12, 0x15):
        chip.host_push(register)
    replies = [byte_bits([0xEC, 0x01, 0xA9]), byte_bits([0x4A, 0xFF, 0x32])]
    assert selected_transfers(chip, replies)[0] == [
        byte_bits([0x4B, 0x12, 0]), byte_bits([0x4B, 0x15, 0])
    ]
    assert list(chip.host_out) == [(TAG_DATA, 0xA9), (TAG_DATA, 0x32)]


@pytest.mark.parametrize("name,command,window,expected,idle_clocks", [
    ("w25q_jedec_id", [0x9F], [0xEF, 0x40, 0x17], [0xEF, 0x4017], 0),
    ("sd_spi_cmd8", [0x48, 0, 0, 1, 0xAA, 0x87],
     [0xFF, 0xFF, 0xFF, 1, 0, 0, 1, 0xAA], [0xFFFF, 0xFF01, 0, 0x01AA], 8),
])
def test_buffered_spi_replies(name, command, window, expected, idle_clocks):
    chip = Chip(lanes=2, host_fifo_depth=1)
    load_program(chip, name)
    for _ in range(2):
        chip.host_push(0, tag=TAG_EVENT)
        frames, idle_bits = selected_transfers(
            chip, [byte_bits([0xFE] * len(command) + window)], clocks=31_000
        )
        assert frames == [byte_bits(command + [0xFF] * len(window))]
        assert idle_bits == [1] * idle_clocks
        received = []
        for _ in expected:
            received.append(chip.host_out.popleft())
            chip.run_for(100)
        assert received == [(TAG_DATA, word) for word in expected]
        assert not chip.host_out


def test_dht22_short_start_negative_temperature_and_checksum():
    chip = Chip(lanes=1)
    load_program(chip, "dht22_target", HUMIDITY_TENTHS=803, TEMPERATURE_TENTHS=126, NEGATIVE=1)
    chip.settle_inputs(uio=1)

    def controller(low_us):
        chip.uio_in = 0
        chip.run_for(low_us * 50)
        pin = 1
        edges = []
        for clock in range(6500 * 50):
            out, enable = chip.outputs()[1:]
            assert not (out & enable & 1)
            line = int(not enable & 1)
            if pin != line:
                edges.append(clock)
            pin = line
            chip.uio_in = line
            chip.step()
        assert pin == 1
        return edges

    assert controller(600) == []
    edges = controller(1200)
    durations = [stop - start for start, stop in zip(edges, edges[1:])]
    assert len(edges) == 84
    assert 20 * 50 <= edges[0] <= 40 * 50
    assert durations[:2] == [80 * 50] * 2
    assert durations[2::2] == [50 * 50] * 41
    assert set(durations[3::2]) == {27 * 50, 70 * 50}
    value = 0
    for duration in durations[3::2]:
        value = (value << 1) | (duration == 70 * 50)
    sample = bytes.fromhex("0323807e")
    assert value.to_bytes(5, "big") == sample + bytes([sum(sample) & 255])


def uart_bytes(chip, baud, run_clocks):
    waveform = bytearray()
    for _ in range(run_clocks):
        chip.step()
        waveform.append(chip.outputs()[0] & 1)
    decoded = uart.decode(waveform, 50_000_000 // baud)
    assert all(valid for _, valid in decoded)
    return bytes(value for value, _ in decoded)


def test_ubx_version_poll_and_checksum():
    chip = Chip(lanes=1)
    load_program(chip, "ubx_mon_ver_poll", BAUD=115200)
    chip.host_push(0, tag=TAG_EVENT)
    chip.host_push(0, tag=TAG_EVENT)
    body = [10, 4, 0, 0]
    first = sum(body) % 256
    second = sum(sum(body[:index]) for index in range(1, len(body) + 1)) % 256
    expected = bytes([0xB5, 0x62, *body, first, second])
    assert uart_bytes(chip, 115200, 75_000) == expected * 2


def test_mavlink_heartbeat_crc_changing_sequence_and_header():
    chip = Chip(lanes=1)
    load_program(chip, "mavlink_v1_heartbeat", SYSTEM_ID=42, COMPONENT_ID=50)
    sequence = (0xFE, 0xFF, 0)
    for seq in sequence:
        chip.host_push(0xA500 | seq, tag=TAG_EVENT)
    expected = bytearray()
    for seq in sequence:
        body = bytes([9, seq, 42, 50, 0, 0, 0, 0, 0, 0, 0, 0, 3, 3])
        crc = 0xFFFF
        for value in (*body, 50):
            crc ^= value
            for _ in range(8):
                crc = (crc >> 1) ^ (0x8408 if crc & 1 else 0)
        expected.extend(b"\xfe" + body + crc.to_bytes(2, "little"))
    assert uart_bytes(chip, 57600, 470_000) == expected


def test_panasonic_kaseikyo_vendor_address_command_and_parity():
    chip = Chip(lanes=1)
    load_program(chip, "ir_kaseikyo_tx")
    chip.host_push(0xBACB)
    chip.host_push(0xDD75)
    starts, marks = [], []
    last_rise, pin = -10_000, 0
    for clock in range(3_600_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not pin:
            if clock - last_rise > 1600:
                starts.append(clock)
                marks.append([])
            marks[-1].append(clock)
            last_rise = clock
        pin = level
    fields = [0xB0, 0xAC, 0x75]
    bits = byte_bits([0x02, 0x20, *fields, reduce(xor, fields)], lsb_first=True)
    intervals = [5184 * 50] + [(1728 if bit else 864) * 50 for bit in bits]
    assert len(starts) == 50
    assert all(abs(stop - start - span) <= 1
               for start, stop, span in zip(starts, starts[1:], intervals))
    assert all(15 <= len(mark) <= 17 for mark in marks[1:])
    assert all(b - a in (1351, 1352) for mark in marks for a, b in zip(mark, mark[1:]))


def test_mbus_short_frame_checksums_even_parity_and_frame_count_bit():
    chip = Chip(lanes=1)
    baud = 9600
    bit_time = 50_000_000 / baud
    load_program(chip, "mbus_req_ud2", BAUD=baud)

    for control, address, word in [(0x5B, 0x42, 0x0042), (0x7B, 0xA3, 0x80A3)]:
        chip.host_push(word)
        line = bytearray([1])
        for _ in range(300_000):
            chip.step()
            line.append(chip.outputs()[0] & 1)
        frames = read_even_uart(line, bit_time)
        assert [value for _, value in frames] == [0x10, control, address, (control + address) & 255, 0x16]
        assert all(abs(stop - start - 11 * bit_time) <= 2
                   for (start, _), (stop, _) in zip(frames, frames[1:]))
