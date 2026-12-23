"""Independent pin-level tests for register writes and serial memories."""

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR, TAG_EVENT


def test_mcp23s17_write_opcode_register_and_value():
    chip = Chip(lanes=1)
    load_program(chip, "mcp23s17_write", ADDRESS=5)
    writes = [(0x00, 0xF0), (0x12, 0xA5), (0x13, 0xFE)]
    for address, value in writes:
        chip.host_push((address << 8) | value)

    frames, bits = [], []
    previous_clock, previous_cs = 0, 1
    for _ in range(10_000):
        chip.step()
        pins = chip.outputs()[0]
        clock, cs = pins & 1, (pins >> 2) & 1
        if clock and not previous_clock:
            assert not cs
            bits.append((pins >> 1) & 1)
        if cs and not previous_cs:
            assert len(bits) == 24 and not clock
            frames.append(int("".join(map(str, bits)), 2).to_bytes(3, "big"))
            bits.clear()
        previous_clock, previous_cs = clock, cs
    assert frames == [bytes((0x4A, reg, value)) for reg, value in writes]
    assert not bits


def test_mdio_clause22_write_turnaround_and_value():
    chip = Chip(lanes=1)
    load_program(chip, "mdio_clause22_write")
    requests = [(0, 1, 0x0000), (31, 17, 0x9ACE)]
    for phy, register, data in requests:
        chip.host_push((phy << 5) | register, tag=TAG_EVENT)
        chip.host_push(data)

    observed = []
    previous_clock = 0
    for _ in range(15_000):
        chip.step()
        pins, output, enable = chip.outputs()
        clock = pins & 1
        assert not (output & enable & 1)
        if clock and not previous_clock:
            observed.append(0 if enable & 1 else 1)
        previous_clock = clock

    expected = []
    for phy, register, data in requests:
        word = (0b0101 << 28) | (phy << 23) | (register << 18) | (0b10 << 16) | data
        expected.extend([1] * 32)
        expected.extend((word >> bit) & 1 for bit in range(31, -1, -1))
    assert observed == expected
    assert not chip.outputs()[2] & 1


def test_max6675_temperature_and_open_probe_fault():
    chip = Chip(lanes=1)
    load_program(chip, "max6675_reader")
    raw = (0x0A40, 0x0004, 0x7FF8)
    for _ in raw:
        chip.host_push(0, tag=TAG_EVENT)
    previous_clock, previous_cs = 0, 1
    index, falls = -1, 0
    for _ in range(6500):
        chip.step()
        pins = chip.outputs()[0]
        clock, cs = pins & 1, (pins >> 1) & 1
        if previous_cs and not cs:
            index += 1
            falls = 0
            chip.ui_in = (raw[index] >> 15) & 1
        if not cs and previous_clock and not clock:
            falls += 1
            if falls < 16:
                chip.ui_in = (raw[index] >> (15 - falls)) & 1
        if cs and not previous_cs:
            assert falls == 16
        previous_clock, previous_cs = clock, cs

    assert index + 1 == len(raw)
    assert list(chip.host_out) == [(TAG_DATA, 0x148), (TAG_ERR, 4), (TAG_DATA, 0xFFF)]


def test_microwire_position_header_and_word_return():
    chip = Chip(lanes=1)
    load_program(chip, "microwire_93lc46b_read")
    addresses, words = [1, 62], [0x9ACE, 0x0101]
    for address in addresses:
        chip.host_push(address)
    index, rises = -1, 0
    previous_clock, previous_cs = 0, 0
    header = []
    for _ in range(12_000):
        chip.step()
        pins = chip.outputs()[0]
        clock, cs = pins & 1, (pins >> 2) & 1
        if cs and not previous_cs:
            index += 1
            rises = 0
            header = []
            chip.ui_in = 1
        if cs and clock and not previous_clock:
            rises += 1
            if rises <= 9:
                header.append((pins >> 1) & 1)
            if rises >= 9:
                chip.ui_in = 0 if rises == 9 else (words[index] >> (25 - rises)) & 1
        if previous_cs and not cs:
            assert rises == 25 and not clock
            assert int("".join(map(str, header)), 2) == 0x180 | addresses[index]
        previous_clock, previous_cs = clock, cs

    assert index + 1 == len(addresses)
    assert list(chip.host_out) == [(TAG_DATA, word) for word in words]
