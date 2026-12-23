"""Independent pin-level peers for the SENT and SPI ADC examples."""

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_DATA


def sent_crc(nibbles):
    def advance(remainder):
        for _ in range(4):
            reduction = 0xD if remainder & 8 else 0
            remainder = ((remainder << 1) & 15) ^ reduction
        return remainder

    remainder = 5
    for nibble in nibbles:
        remainder = advance(remainder) ^ nibble
    return advance(remainder)


def test_sent_calibration_data_and_checksum():
    chip = Chip(lanes=1)
    load_program(chip, "sent_fast_tx")
    words = (0xA9F1, 0x0000)
    for word in words:
        chip.host_push(word)
    falling, rising = [], []
    previous = 1
    for clock in range(100_000):
        chip.step()
        level = chip.outputs()[0] & 1
        if level != previous:
            (rising if level else falling).append(clock)
        previous = level

    assert len(falling) == len(rising) == 20
    assert [stop - start for start, stop in zip(falling, rising)] == [750] * 20
    for index, word in enumerate(words):
        start = index * 10
        edges = falling[start:start + 10]
        status = word >> 12
        data = [(word >> shift) & 15 for shift in (0, 4, 8)] + [0, 0, 0]
        ticks = [56] + [12 + nibble for nibble in (status, *data, sent_crc(data))]
        assert [b - a for a, b in zip(edges, edges[1:])] == [150 * value for value in ticks]


def test_mcp3008_single_ended_channels():
    chip = Chip(lanes=1)
    load_program(chip, "mcp3008_controller")
    channels = tuple(range(8))
    samples = (0, 0x151, 0x3FF, 0x200, 1, 0x211, 0xA0, 0x3AE)
    for channel in channels:
        chip.host_push(channel)
    previous_clock = 0
    previous_cs = 1
    transaction = -1
    mosi = []
    response = []
    for _ in range(30_000):
        chip.step()
        pins = chip.outputs()[0]
        clock, data, cs = pins & 1, (pins >> 1) & 1, (pins >> 2) & 1
        if previous_cs and not cs:
            transaction += 1
            mosi = []
            # The datasheet places B9 at sample 15 and B0 at sample 24.
            response = [1] * 13 + [0] + [(samples[transaction] >> b) & 1 for b in range(9, -1, -1)]
            chip.ui_in = response[0]
        if not cs and clock and not previous_clock:
            mosi.append(data)
        if not cs and previous_clock and not clock and len(mosi) < len(response):
            chip.ui_in = response[len(mosi)]
        if not previous_cs and cs:
            expected = bytes((1, 0x80 | (channels[transaction] << 4), 0))
            assert mosi == [(byte >> bit) & 1 for byte in expected for bit in range(7, -1, -1)]
            assert clock == 0
        previous_clock, previous_cs = clock, cs

    assert transaction + 1 == len(channels)
    assert previous_cs == 1
    assert list(chip.host_out) == [(TAG_DATA, value) for value in samples]
