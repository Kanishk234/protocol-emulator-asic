"""The chip starts while the other side is already talking, part 2: protocols on a serial line and servo pulses.
PS/2 has the same in test_ps2.py."""
from functools import reduce
from operator import xor

import pytest

from kernels import load_program
from test_rtu_and_rc6 import crc16_modbus
from test_start_in_traffic import spread
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT

PARTS = pytest.mark.parametrize("part", range(4))


def serial(data, bit, parity=False, stops=1, invert=0):
    """Bytes without a pause, as (level, clocks)."""
    line = []
    for byte in data:
        bits = [0, *(byte >> i & 1 for i in range(8))] + [byte.bit_count() & 1] * parity + [1] * stops
        line += [(level ^ invert, bit) for level in bits]
    return line


def listen(program, line, start, lanes=1, **params):
    """Play (level, clocks) on ui0. The program is loaded `start` clocks after the beginning. Returns what the host got."""
    chip, got, clock = None, [], 0
    for level, clocks in line:
        for _ in range(clocks):
            if clock == start:
                chip = Chip(lanes=lanes)
                chip.settle_inputs(ui=level)
                load_program(chip, program, **params)
            clock += 1
            if chip:
                chip.ui_in = level
                chip.step()
                while chip.host_out:
                    got.append(chip.host_out.popleft())
    return got


def length(line):
    return sum(clocks for _, clocks in line)


@PARTS
def test_dmx(part):
    """Packets without a pause. The host waits for a BREAK, and then it has a whole packet. The first BREAK after the
    start can be hidden in a byte that the chip read at the wrong place."""
    packets = [[0, 0xFF, 0x80, 0x01], [0, 0x12, 0x00, 0xFE], [0, 0x55, 0xAA, 0x7F]]
    line = [[(0, 5000), (1, 600)] + serial(packet, 200, stops=2) for packet in packets]
    for start in spread(0, length(line[0]) - 1, 48)[part::4]:
        got, found = listen("dmx", sum(line, []) + [(0, 5000), (1, 600)], start), []
        for tag, value in got:
            if (tag, value) == (TAG_ERR, 0):
                found.append([])
            elif found:
                found[-1].append(value if tag == TAG_DATA else None)
        assert found in (packets[1:] + [[]], packets[2:] + [[]], packets + [[]]), (start, got)


@PARTS
def test_modbus_rtu(part):
    """The rest of a frame is refused. The frame after the pause is good."""
    frames = [body + crc16_modbus(body).to_bytes(2, "little") for body in (bytes([1, 3, 0, 0x6B, 0, 3]), bytes([0x11, 7, 0xFF]))]
    first, second = (serial(frame, 2604, parity=True) for frame in frames)
    pause = [(1, 2604 * 44)]
    for start in spread(1, length(first) - 1, 8)[part::4]:
        got = listen("modbus_rtu_rx", first + pause + second + pause, start, lanes=2)
        want = [(TAG_EVENT, len(frames[1])), *((TAG_DATA, byte) for byte in frames[1])]
        assert got[-len(want):] == want and all(tag == TAG_ERR for tag, _ in got[:-len(want)]), (start, got)


@PARTS
def test_nmea(part):
    """Sentences without a pause."""
    bodies = b"GPGLL,4916.4,N", b"GPVTG,,K", b"GPZDA,04"
    sums = [reduce(xor, body) for body in bodies]
    sentences = [b"$" + body + f"*{checksum:02X}\r\n".encode() for body, checksum in zip(bodies, sums)]
    line = [serial(sentence, 100) for sentence in sentences]
    for start in spread(1, length(line[0]) - 1, 32)[part::4]:
        got = listen("nmea0183_rx", sum(line, []) + [(1, 3000)], start, BAUD=500_000)
        good = [value & 0xFF for tag, value in got if tag == TAG_EVENT]
        assert good in (sums[1:], sums[2:]), (start, got)


@PARTS
def test_sbus(part):
    channels = [[(97 * i + 13 * n) & 0x7FF for i in range(16)] for n in range(2)]
    line = []
    for values in channels:
        packed = sum(value << 11 * i for i, value in enumerate(values)).to_bytes(22, "little")
        line.append(serial([0x0F, *packed, 0, 0], 500, parity=True, stops=2, invert=1) + [(0, 40_000)])
    for start in spread(1, length(line[0]) - 40_001, 8)[part::4]:
        got = listen("sbus_rx", line[0] + line[1], start)
        assert got == [(TAG_DATA, value) for value in channels[1]] + [(TAG_EVENT, 0)], (start, got)


@pytest.mark.parametrize("program", ["slip_rx", "cobs_rx"])
@PARTS
def test_packets(program, part):
    """SLIP and COBS have no checksum, so the rest of a packet can look like one. If the chip reads its end at the
    wrong place, the next packet is lost with it. The one after that is right."""
    wires, packets = {"slip_rx": (([0x31, 0xDB, 0xDC, 0xFF, 0xC0], [0x32, 0x00, 0xDB, 0xDD, 0xC0], [0x33, 0xFF, 0xC0]),
                                  ([0x31, 0xC0, 0xFF], [0x32, 0x00, 0xDB], [0x33, 0xFF])),
                      "cobs_rx": (([0x03, 0x31, 0xFF, 0x02, 0x41, 0x00], [0x02, 0x32, 0x03, 0xFF, 0x7E, 0x00], [0x03, 0x33, 0xFF, 0x00]),
                                  ([0x31, 0xFF, 0x00, 0x41], [0x32, 0x00, 0xFF, 0x7E], [0x33, 0xFF]))}[program]
    line = [serial(wire, 100) + [(1, 1200)] for wire in wires]
    for start in spread(1, length(line[0]) - 1201, 48)[part::4]:
        got = listen(program, sum(line, []), start, BAUD=500_000)
        packed, rest = [[]], [list(packet) for packet in packets[1:]]
        for tag, value in got:
            if tag == TAG_DATA:
                packed[-1].append(value)
            elif tag == TAG_ERR:
                packed[-1] = []
            else:
                packed.append([])
        assert packed[-1] == [] and packed[-2] == rest[-1], (start, got)


@PARTS
def test_servo_pulses(part):
    frames = [(1000, 1100, 1300, 1500), (1900, 2000, 1000, 1250)]
    line = [[(1, 15_000), (0, 50 * width - 15_000)] for width in sum(([*frame, 3100] for frame in frames), [])]
    first = length(sum(line[:4], []))
    want = sum(([*((TAG_DATA, width) for width in frame), (TAG_EVENT, 4)] for frame in frames[1:]), [])
    for start in spread(1, first - 1, 8)[part::4]:
        got = listen("rc_ppm4_rx", sum(line, []) + [(1, 500)], start)
        near = [(tag, value) for tag, value in got if tag != TAG_ERR]
        assert len(near) >= len(want) and near[-len(want):] == want, (start, got)
        assert all(tag != TAG_EVENT for tag, _ in near[:-len(want)]), (start, got)
