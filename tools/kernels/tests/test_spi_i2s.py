"""programs/spi_i2s.trw on the model: SPI and I2S at once, against reference models that drive the sound clocks."""

import random

import pytest

from kernels import load_program
from protomodels.i2s import I2SReceiver
from protomodels.spi import SPITarget
from tripsim import Chip
from tripsim.isa import TAG_CTRL, TAG_DATA, TAG_EVENT

HALF = 48                                                       # half a bit clock: 50 MHz / 96 / 32 = 16276 Hz


class Bench:
    """The other end: it makes the bit clock and the left/right clock, listens to the sound and answers on SPI."""

    def __init__(self, half=HALF, **params):
        self.chip, self.half, self.t = Chip(), half, 0
        self.sound, self.spi = I2SReceiver(), SPITarget(first=0x5A)
        self.chip.settle_inputs(ui=0)
        load_program(self.chip, "spi_i2s", **params)

    def step(self, clocks):
        for _ in range(clocks):
            phase = self.t % (64 * self.half)
            bck, lrck = phase // self.half & 1, phase >= 32 * self.half     # both change as the bit clock falls
            uo = self.chip.outputs()[0]
            self.sound.step(bck, int(lrck), uo >> 5 & 1)
            miso = self.spi.step(uo & 1, uo >> 1 & 1, uo >> 2 & 1)
            self.chip.ui_in = miso | bck << 1 | int(lrck) << 2
            self.chip.step()
            self.t += 1

    def heard(self):
        """(side, sample) without the silence before and after."""
        words = [(side, word) for side, word, bits in self.sound.words if bits == 16]
        used = [i for i, (_, word) in enumerate(words) if word]
        return words[used[0]:used[-1] + 1] if used else []


def pairs(count, seed=1):
    rng = random.Random(seed)
    return [(side, rng.randrange(1, 1 << 16)) for _ in range(count) for side in "LR"]


class Link:
    """The FPGA's host link, with the timing of fpga/pynq-z2/host_stream.v: SCK is clk/8, and HOST_IN holds one token.

    It reads the status (48 bits), and with it a waiting answer (64 bits). If the status said that HOST_IN was free, it
    then pushes one token (40 bits). About 28 clocks pass between two transfers.
    """

    def __init__(self, bench):
        self.bench, self.queue, self.answers, self.run = bench, [], [], self.transfers()

    def transfers(self):
        chip = self.bench.chip
        host_in = chip.fabric.producers["HOST_IN"]
        while True:
            receive = bool(chip.host_out)
            if not receive and not self.queue:
                yield
                continue
            yield from range(32 * 8)                            # command, address and a byte of waiting
            free = host_in.free() and not chip.host_in
            yield from range((32 if receive else 16) * 8 + 28)
            if receive:
                self.answers.append(chip.host_out.popleft())
            if free and self.queue:
                yield from range(40 * 8)
                chip.host_push(*self.queue.pop(0))
                yield from range(28)

    def step(self):
        next(self.run)
        self.bench.step(1)


@pytest.mark.parametrize("start", [0, 700, 1537, 2900])         # anywhere in the left/right clock
@pytest.mark.parametrize("behind", [2, 4])                      # samples behind each SPI byte
def test_both_at_once(start, behind):
    bench, sound = Bench(), pairs(100)
    bench.step(start)
    sent = [bytes([0x00, 0x40, 0x23, 0xE7]), bytes([0x01, 0x40, 0x23, 0x00])]
    link, at = Link(bench), 40
    link.queue = [(word, TAG_DATA) for _, word in sound]
    for message in sent:                                        # in the middle of the sound
        for item in [(0, TAG_EVENT), *((byte, TAG_CTRL) for byte in message), (1, TAG_EVENT)]:
            link.queue.insert(at, item)
            at += 1 + behind
    while link.queue or len(link.answers) < 8:
        link.step()
        assert bench.t < 500_000
    bench.step(80 * 32 * HALF)
    assert bench.heard() == sound                               # every sample, in the right ear, and no silence in between
    # The reference target answers with the byte before, also across the two messages.
    assert link.answers == [(TAG_DATA, byte) for byte in (0x5A, *sent[0], *sent[1][:-1])]


def test_late_samples_never_swap_the_sides():
    bench, everything = Bench(), []
    for round_, wait in enumerate((0, 1000, 1600, 3000, 4100)):
        sound = pairs(3, seed=round_)
        everything += sound
        for _, word in sound:
            bench.chip.host_push(word, TAG_DATA)
        bench.step(5 * 64 * HALF + wait)                        # then nothing for a while
    heard = [(side, word) for side, word in bench.heard() if word]
    assert heard == everything
