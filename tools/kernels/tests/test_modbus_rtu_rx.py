"""Independent 8E1 input and framing/error checks for the RTU monitor."""

import pytest

from kernels import load_program
from test_rtu_and_rc6 import crc16_modbus
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT

BIT_TIME = 50_000_000 / 19200
CHAR_TIME = BIT_TIME * 11
REQUEST = bytes.fromhex("0107")


def adu(payload):
    return payload + crc16_modbus(payload).to_bytes(2, "little")


class Line:
    def __init__(self, **params):
        self.chip = Chip(lanes=2, host_fifo_depth=1)
        load_program(self.chip, "modbus_rtu_rx", **params)
        self.chip.settle_inputs(ui=1)
        self.output = []
        self.tick = 0.0
        self.silence(4)

    def level(self, value, clocks):
        end = self.tick + clocks
        self.chip.ui_in = value
        for _ in range(round(end) - round(self.tick)):
            self.chip.step()
            if self.chip.host_out:
                self.output.append(self.chip.host_out.popleft())
        self.tick = end

    def silence(self, characters):
        self.level(1, characters * CHAR_TIME)

    def send(self, values, *, parity_error=-1, stop_error=-1):
        for i, byte in enumerate(values):
            bits = [0, *((byte >> bit) & 1 for bit in range(8))]
            bits.append((byte.bit_count() % 2) ^ (i == parity_error))
            bits.append(int(i != stop_error))
            for bit in bits:
                self.level(bit, BIT_TIME)


def valid_tokens(frame):
    return [(TAG_EVENT, len(frame)), *((TAG_DATA, byte) for byte in frame)]


def test_good_frames_with_short_intercharacter_pause_and_minimumish_separation():
    line = Line()
    first = adu(REQUEST)
    second = adu(bytes.fromhex("640600221234"))
    line.send(first[:2])
    line.silence(1.49)
    line.send(first[2:])
    assert line.output == []
    line.silence(3.51)
    line.send(second)
    line.silence(4)
    assert line.output == valid_tokens(first) + valid_tokens(second)


@pytest.mark.parametrize("fault,code", [
    ("crc", 3), ("parity", 1), ("stop", 1), ("short", 3), ("gap", 1), ("late_gap", 1),
])
def test_invalid_frame_is_withheld_then_next_frame_recovers(fault, code):
    line = Line()
    frame = adu(REQUEST)
    if fault == "crc":
        line.send(frame[:-1] + bytes([frame[-1] ^ 1]))
    elif fault == "parity":
        line.send(frame, parity_error=2)
    elif fault == "stop":
        line.send(frame, stop_error=len(frame) - 1)
    elif fault == "short":
        line.send(frame[:3])
    else:
        # A valid CRC prefix followed by another byte before t3.5 must
        # still be discarded as a single broken frame.
        line.send(frame)
        line.silence(1.51 if fault == "gap" else 3.49)
        line.send(b"\xfe")
    line.silence(4)
    assert line.output == [(TAG_ERR, code)]
    line.send(frame)
    line.silence(4)
    assert line.output == [(TAG_ERR, code)] + valid_tokens(frame)


def test_bounded_buffer_rejects_a_valid_oversized_adu_then_recovers():
    line = Line(FRAME_LIMIT=16)
    line.send(adu(bytes(range(15))))
    line.silence(4)
    frame = adu(REQUEST)
    line.send(frame)
    line.silence(4)
    assert line.output == [(TAG_ERR, 2)] + valid_tokens(frame)


@pytest.mark.slow
def test_maximum_length_wire_adu():
    line = Line()
    # 254 bytes of address/function/payload plus the wire CRC.
    frame = adu(bytes(range(254)))
    line.send(frame)
    line.silence(4)
    assert line.output == valid_tokens(frame)
