"""The no-wire board checks against the chip model, and proof that they fail when the pins are dead."""

import pytest

from host import load_sequence, selftest
from tripsim import Chip


class ModelBoard:
    """The Board calls selftest uses, on tripsim, with uio pads read back like the PYNQ-Z2 adapter."""

    def __init__(self, dead=0):
        self.dead = dead

    def load(self, image):
        self.chip = Chip()
        self.chip.settle_inputs(ui=0x10, uio=0xFF)
        self.chip.host_fifo_depth = 10_000
        for address, words in load_sequence(image):
            for i, word in enumerate(words):
                self.chip.host_write(address + i, word)
        self.chip.run_for(200, self.pads)

    def pads(self, chip):
        _, value, enable = chip.outputs()
        chip.uio_in = (value | ~enable | self.dead) & 0xFF

    def stream(self, words, count, tag=0, idle=0.5):
        for word in words:
            self.chip.host_push(word, tag)
        quiet, seen = 0, 0
        while (self.chip.host_in or len(self.chip.host_out) < count) and quiet < 40_000:
            self.chip.run_for(100, self.pads)
            quiet = quiet + 100 if len(self.chip.host_out) == seen else 0
            seen = len(self.chip.host_out)
        return [self.chip.host_out.popleft() for _ in range(min(count, len(self.chip.host_out)))]

    def unit_flags(self):
        return [unit.flags["OVERRUN"] | unit.flags["LATE"] << 1 for unit in self.chip.pins]


def test_uart():
    selftest.uart(ModelBoard(), data=b"\x00\x55\xaa\xff\x01\x80", baud=1_000_000)


def test_spi():
    selftest.spi(ModelBoard(), data=b"\x00\x55\xaa\xff\x01\x80")


def test_i2c():
    selftest.i2c(ModelBoard())


@pytest.mark.parametrize("test,dead", [(selftest.uart, 1), (selftest.i2c, 2)])
def test_a_pin_stuck_high_fails(test, dead):
    with pytest.raises(AssertionError, match="tokens"):
        test(ModelBoard(dead))
