"""Independent decoders for the COBS and quadrature wire examples."""

from kernels import load_program
from protomodels import uart
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT


def decode_cobs(packet):
    decoded = bytearray()
    start = 0
    while start < len(packet):
        code = packet[start]
        end = start + code
        assert 0 < code and end <= len(packet)
        decoded.extend(packet[start + 1:end])
        start = end
        if code < 255 and start < len(packet):
            decoded.append(0)
    return bytes(decoded)


def test_cobs_empty_zeros_capacity_and_overflow_recovery():
    chip = Chip(lanes=1)
    load_program(chip, "cobs_tx")
    records = (b"", b"\0\0ABC\0", b"\x12\x34", bytes(range(32)), bytes(33), b"recovered")
    for record in records:
        for value in record:
            chip.host_push(value)
        chip.host_push(0, tag=TAG_EVENT)
    line = bytearray()
    for _ in range(310_000):
        chip.step()
        line.append(chip.outputs()[0] & 1)

    frames = uart.decode(line, 50_000_000 / 115200)
    assert all(valid for _, valid in frames)
    stream = bytes(value for value, _ in frames)
    packets = stream.split(b"\0")
    assert packets.pop() == b""
    assert packets[:3] == [b"\1", b"\1\1\4ABC\1", b"\3\x12\x34"]
    assert [decode_cobs(packet) for packet in packets] == [record for record in records if len(record) <= 32]
    assert list(chip.host_out) == [(TAG_ERR, 33)]


def test_quadrature_direction_and_single_bit_transitions():
    chip = Chip(lanes=1)
    load_program(chip, "quadrature_tx", PERIOD=1000)
    directions = (0, 1, 1, 0)
    for direction in directions:
        chip.host_push(direction)
    samples = []
    transitions = []
    previous_clock = previous_pair = 0
    for clock in range(18_000):
        chip.step()
        pins = chip.outputs()[0]
        step, pair = pins & 1, (pins >> 1) & 3
        if pair != previous_pair:
            assert (pair ^ previous_pair).bit_count() == 1
            transitions.append(pair)
        if step and not previous_clock:
            samples.append((clock, pair))
        previous_clock, previous_pair = step, pair

    expected = [pair for direction in directions for pair in ((2, 3, 1, 0) if direction else (1, 3, 2, 0))]
    assert transitions == expected
    assert [pair for _, pair in samples] == expected
    for start in range(0, len(samples), 4):
        clocks = [clock for clock, _ in samples[start:start + 4]]
        assert [b - a for a, b in zip(clocks, clocks[1:])] == [1000] * 3


def test_cobs_receiver_full_block_and_recovery():
    chip = Chip(lanes=1)
    load_program(chip, "cobs_rx", BAUD=250_000)
    chip.settle_inputs(ui=1)
    full = bytes(range(1, 255))
    stream = (
        bytes.fromhex("00 01 00 02 41 01 00 04 42 00")
        + b"\xff" + full + b"\x02Z\0"
        + bytes.fromhex("02 51 00 02 52 00")
    )
    waveform = uart.encode(stream, 200, bad_stop={len(stream) - 5})
    observed = []
    for level in waveform:
        chip.ui_in = level
        chip.step()
        while chip.host_out:
            observed.append(chip.host_out.popleft())
    good, staged, errors = [], bytearray(), []
    for tag, value in observed:
        if tag == TAG_DATA:
            staged.append(value)
        elif tag == TAG_EVENT:
            good.append(bytes(staged))
            staged.clear()
        elif tag == TAG_ERR:
            errors.append(value)
            staged.clear()
    assert good == [b"", b"A\0", full + b"Z", b"R"]
    assert len(errors) == 2
    assert not staged


def test_ssi_position_order_and_idle_gap():
    chip = Chip(lanes=1)
    load_program(chip, "ssi13_reader")
    chip.settle_inputs(ui=1)
    positions = [0x1234, 0, 0x1FFF]
    for _ in positions:
        chip.host_push(0, tag=TAG_EVENT)

    peer_falls = []
    last_rise = None
    previous = 1
    message = -1
    bit_count = 0
    for clock in range(20_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level == 0 and previous == 1:
            if bit_count == 0 or bit_count == 14:
                message += 1
                bit_count = 0
                if last_rise is not None:
                    assert clock - last_rise >= 2500
                chip.ui_in = 1
            peer_falls.append(clock)
            bit_count += 1
        if level == 1 and previous == 0:
            last_rise = clock
            chip.ui_in = (positions[message] >> (13 - bit_count)) & 1 if bit_count < 14 else 1
        previous = level

    assert len(peer_falls) == 14 * len(positions)
    assert list(chip.host_out) == [(TAG_DATA, position) for position in positions]
