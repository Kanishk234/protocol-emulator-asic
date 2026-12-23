"""Check new device profiles against pin-level models and wire timing."""

import pytest

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT


def test_max31855_raw_signed_and_fault_words():
    chip = Chip(lanes=1)
    load_program(chip, "max31855_reader")
    frames = (0x01900000, 0xFFFCFFF0, 0x00010001)
    for _ in frames:
        chip.host_push(0, tag=TAG_EVENT)
    previous_clock, previous_cs = 0, 1
    index = -1
    edges = 0
    for _ in range(13_000):
        chip.step()
        pins = chip.outputs()[0]
        clock, cs = pins & 1, (pins >> 1) & 1
        if previous_cs and not cs:
            index += 1
            edges = 0
            chip.ui_in = (frames[index] >> 31) & 1
        if not cs and clock and not previous_clock:
            edges += 1
        if not cs and not clock and previous_clock and edges < 32:
            chip.ui_in = (frames[index] >> (31 - edges)) & 1
        if cs and not previous_cs:
            assert edges == 32
            assert clock == 0
        previous_clock, previous_cs = clock, cs
    assert index + 1 == len(frames) and previous_cs == 1
    assert list(chip.host_out) == [
        (TAG_DATA, word) for frame in frames for word in (frame >> 16, frame & 0xFFFF)
    ]


def test_tm1637_ack_and_lsb_first_display_writes():
    chip = Chip(lanes=1)
    load_program(chip, "tm1637_display")
    chip.settle_inputs(uio=3)
    blocks = ([0x40], [0xC0, 0x3F, 0x06], [0x8B])
    for block in blocks:
        chip.host_push(0, tag=TAG_EVENT)
        for value in block:
            chip.host_push(value)
        chip.host_push(0x8000, tag=TAG_EVENT)

    scl, dio, peer_low = 1, 1, False
    active = False
    nbits = 0
    bits, received, transactions = [], [], []
    acknowledgments = [0, 0, 0, 0, 1]
    ack_index = 0
    for _ in range(19_000):
        _, out, enable = chip.outputs()
        assert not out & enable & 3
        next_scl = 0 if enable & 2 else 1
        if active and scl and not next_scl:
            if nbits == 8:
                peer_low = acknowledgments[ack_index] == 0
            elif nbits == 0:
                peer_low = False
        next_dio = int(not (enable & 1 or peer_low))
        if scl and next_scl and dio != next_dio:
            if not next_dio:
                assert not active
                active = True
                nbits = 0
                bits = []
                received = []
            else:
                assert active
                transactions.append(received)
                active = False
        if active and not scl and next_scl:
            if nbits == 8:
                assert not enable & 1, "controller must release DIO during ACK"
                assert next_dio == acknowledgments[ack_index]
                ack_index += 1
                received.append(sum(bit << i for i, bit in enumerate(bits)))
                nbits = 0
                bits = []
            else:
                bits.append(next_dio)
                nbits += 1
        scl, dio = next_scl, next_dio
        chip.uio_in = (scl << 1) | dio
        chip.step()
    assert transactions == list(blocks)
    assert list(chip.host_out) == [(TAG_DATA, ack) for ack in acknowledgments]


@pytest.mark.parametrize("widths", [(1000, 1250, 1750, 2000)])
def test_rc_ppm4_marker_and_frame_widths(widths):
    chip = Chip(lanes=1)
    load_program(chip, "rc_ppm4_tx", **{f"CH{i}_US": width for i, width in enumerate(widths, 1)})
    chip.host_push(0, tag=TAG_EVENT)
    chip.host_push(0, tag=TAG_EVENT)
    rising, falling = [], []
    previous = 0
    for clock in range(2_000_300):
        chip.step()
        signal = chip.outputs()[0] & 1
        if signal != previous:
            (rising if signal else falling).append(clock)
        previous = signal
    assert len(rising) == len(falling) == 10
    assert [b - a for a, b in zip(rising, falling)] == [15_000] * 10
    assert [b - a for a, b in zip(rising, rising[1:])] == [
        50 * width for width in (*widths, 20_000 - sum(widths), *widths)
    ]
