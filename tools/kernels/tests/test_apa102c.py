"""Check APA102C bytes on rising edges of the generated clock."""

from kernels import load_program
from tripsim import Chip
from tripsim.isa import TAG_EVENT


def test_apa102c_two_updates():
    chip = Chip(lanes=1)
    load_program(chip, "apa102c_tx")
    updates = ([(31, 0x12, 0x34, 0x56), (2, 0xFF, 0x80, 0x01)], [(0, 1, 2, 3)])
    for pixels in updates:
        for brightness, red, green, blue in pixels:
            chip.host_push((brightness << 8) | blue)
            chip.host_push((green << 8) | red)
        chip.host_push(0, tag=TAG_EVENT)

    sampled = []
    previous_clock = 0
    for _ in range(25_000):
        chip.step()
        pins = chip.outputs()[0]
        clock = pins & 1
        if clock and not previous_clock:
            sampled.append((pins >> 1) & 1)
        previous_clock = clock

    expected = b"".join(
        bytes(4) + b"".join(bytes((0xE0 | bright, blue, green, red))
                            for bright, red, green, blue in pixels) + bytes(4)
        for pixels in updates
    )
    assert sampled == [(value >> bit) & 1 for value in expected for bit in range(7, -1, -1)]
    assert not any(chip.pins[0].flags[name] for name in ("LATE", "OVERRUN"))
