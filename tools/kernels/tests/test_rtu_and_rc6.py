"""Independent UART and carrier-envelope checks for two timed profiles."""

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_EVENT


def crc16_modbus(data):
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xA001 if crc & 1 else 0)
    return crc


def read_even_uart(line, bit_time):
    frames = []
    i = 1
    while i + round(10.5 * bit_time) < len(line):
        if line[i - 1] and not line[i]:
            symbols = [line[i + round((bit + 0.5) * bit_time)] for bit in range(11)]
            assert symbols[0] == 0 and symbols[-1] == 1
            assert sum(symbols[1:-1]) % 2 == 0
            frames.append((i, sum(value << bit for bit, value in enumerate(symbols[1:9]))))
            i += round(10.5 * bit_time)
        i += 1
    return frames


def test_modbus_rtu_crc_parity_and_silence():
    chip = Chip(lanes=1)
    load_program(chip, "modbus_rtu_tx")
    requests = (bytes.fromhex("010300000002"), bytes.fromhex("10060001ffff"))
    expected = b""
    for request in requests:
        for value in request:
            chip.host_push(value)
        chip.host_push(0, tag=TAG_EVENT)
        expected += request + crc16_modbus(request).to_bytes(2, "little")

    line = bytearray()
    for _ in range(850_000):
        chip.step()
        line.append(chip.outputs()[0] & 1)
    bit_time = 50_000_000 / 19_200
    frames = read_even_uart(line, bit_time)
    assert bytes(value for _, value in frames) == expected
    second_frame = len(requests[0]) + 2
    quiet = frames[second_frame][0] - frames[second_frame - 1][0] - 11 * bit_time
    assert quiet >= 3.5 * 11 * bit_time
    assert all(line[frames[second_frame - 1][0] + round(11 * bit_time):frames[second_frame][0]])


def test_rc6_mode0_double_width_toggle_and_payload():
    chip = Chip(lanes=1)
    load_program(chip, "ir_rc6_mode0_tx")
    commands = [(0, 0x9185), (1, 0x1234)]
    for toggle, payload in commands:
        chip.host_push(toggle, tag=TAG_EVENT)
        chip.host_push(payload)

    unit = 22_225
    rises = []
    previous = 0
    for clock in range(119 * unit):
        chip.step()
        level = chip.outputs()[0] & 1
        if level and not previous:
            rises.append(clock)
        previous = level

    assert rises
    expected = []
    for toggle, payload in commands:
        expected.extend([1] * 6 + [0] * 2 + [1, 0] + [0, 1] * 3)
        expected.extend([toggle] * 2 + [1 - toggle] * 2)
        for shift in range(15, -1, -1):
            value = (payload >> shift) & 1
            expected.extend((value, 1 - value))
        expected.extend([0] * 6)

    for index, wanted in enumerate(expected):
        start = rises[0] + index * unit
        sample = [edge for edge in rises if start + 300 <= edge < start + unit - 300]
        if wanted:
            assert 14 <= len(sample) <= 17, (index, sample)
            assert all(b - a in (1388, 1389) for a, b in zip(sample, sample[1:]))
        else:
            assert not sample, (index, sample)
