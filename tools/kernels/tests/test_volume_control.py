"""programs/volume_control.trw on the model: keys over UART, an audio chip on I2C, and a volume bar that reads over SPI."""

import random

import pytest

from kernels import load_program
from protomodels.audio_chip import AudioChip
from protomodels.uart import encode
from tripsim import Chip
from tripsim.isa import TAG_ERR

BIT, HALF = 50e6 / 115200, 134                                  # SPI at 186 kHz, as the FPGA test partner
LOW, HIGH, START, STEP = 0x03, 0x97, 0x6F, 8


def level(keys, start=START, high=HIGH):
    """What the volume register must be, worked out from the keys alone."""
    for key in keys:
        if key == ord("+"):
            start = min(high, start + STEP)
        elif key == ord("-"):
            start = max(LOW, start - STEP)
    return start


class Bench:
    def __init__(self, chip=None, **params):
        self.chip, self.audio, self.t = Chip(), chip or AudioChip(), 0
        self.chip.settle_inputs(ui=0b101, uio=0xFF)
        load_program(self.chip, "volume_control", **params)
        self.line, self.cs, self.sck, self.clocks, self.bits = [], 1, 0, 0, []
        self.reports, self.words, self.wanted, self.busy = [], [], 0, dict(uart=0, i2c=0, spi=0, all=0)

    def step(self):
        chip = self.chip
        _, out, enable = chip.outputs()
        bus = [0 if enable >> i & 1 and not out >> i & 1 else 1 for i in (0, 1)]
        miso = out >> 2 & 1 if enable >> 2 & 1 else 1
        sda, scl = bus[0] & self.audio.sda, bus[1] & self.audio.scl
        self.audio.step(scl, sda)
        uart = self.line[self.t] if self.t < len(self.line) else 1
        if not self.cs and self.wanted:                         # 16 clocks for each word that is ready
            self.clocks += 1
            if self.clocks % HALF == 0:
                self.sck ^= 1
                if self.sck:
                    self.bits.append(miso)
                elif len(self.bits) == 16:
                    self.words.append(int("".join(map(str, self.bits)), 2))
                    self.bits, self.wanted = [], self.wanted - 1
        chip.ui_in = uart | self.sck << 1 | self.cs << 2
        chip.uio_in = 0xFC | sda | scl << 1
        chip.step()
        self.t += 1
        while chip.host_out:
            tag, word = chip.host_out.popleft()
            assert tag == TAG_ERR
            self.reports.append(word)
            self.wanted += word >> 15
        active = dict(uart=self.t < len(self.line), i2c=self.audio.state != "idle", spi=self.wanted > 0 and not self.cs)
        for name in active:
            self.busy[name] += active[name]
        self.busy["all"] += all(active.values())

    def burst(self, keys, bad_stop=(), rounds=True, limit=400_000):
        """One SPI transfer around a burst of keys, as the board's processor does it."""
        self.cs, self.t = 0, 0
        self.line = encode(keys, BIT, bad_stop=bad_stop)
        good = len(keys) - len(bad_stop)
        before = self.count
        self.count += good
        while self.t < len(self.line) + 2000 or (rounds and good and (not self.words or self.words[-1] >> 8 != self.count & 255
                                                                    or self.wanted)):
            self.step()
            assert self.t < limit, (self.reports, self.words, before)
        self.cs = 1
        for _ in range(2 * HALF):
            self.step()

    count = 0


def check(bench, keys, start=START, high=HIGH):
    """Every word for the bar must be the volume after some of the keys, in order, and the last one after all."""
    counts = [word >> 8 for word in bench.words]
    assert counts == sorted(counts) and counts[-1] == len(keys)
    assert [word & 255 for word in bench.words] == [level(keys[:n], start, high) for n in counts]
    assert [word for word in bench.reports if not word >> 8] == list(keys)
    assert [word & 255 for word in bench.reports if word >> 15] == counts
    assert not [word for word in bench.reports if word >> 8 not in (0, 0x80)]
    values = [level(keys[:n], start, high) for n in counts]
    assert bench.audio.writes == [(register, value) for value in values for register in (0x4023, 0x4024)]
    assert all(unit.stats["bad_tokens"] == 0 for unit in bench.chip.pins)


def test_one_key_at_a_time():
    bench, keys = Bench(), b"+--"
    for key in keys:
        bench.burst(bytes([key]))
    assert [word & 255 for word in bench.words] == [START + 8, START, START - 8]
    check(bench, keys)


@pytest.mark.parametrize("seed", range(4))
def test_bursts_run_all_three_at_once(seed):
    rng, bench, sent = random.Random(seed), Bench(), b""
    for _ in range(3):
        keys = bytes(rng.choice(b"+-+-x") for _ in range(16))   # 16 keys back to back, the most the partner UART can hold
        bench.burst(keys)
        sent += keys
    check(bench, sent)
    assert bench.busy["all"] > 5000, bench.busy                 # clocks in which all three were at work


@pytest.mark.parametrize("key, end", [(b"+", HIGH), (b"-", LOW)])
def test_the_limits_hold(key, end):
    bench = Bench()
    for _ in range(2):
        bench.burst(key * 9)
    check(bench, key * 18)
    assert bench.audio.registers == {0x4023: end, 0x4024: end}


def test_other_limits():
    bench = Bench(START=0x43, MAX=0x4B)
    bench.burst(b"++")
    check(bench, b"++", 0x43, 0x4B)
    assert bench.audio.registers[0x4023] == 0x4B


def test_a_bad_frame_changes_nothing():
    bench = Bench()
    bench.burst(b"+", bad_stop=(0,))
    assert bench.reports == [0x2000] and not bench.words and not bench.audio.writes
    bench.burst(b"-")
    assert bench.words == [1 << 8 | START - 8]


class Broken(AudioChip):
    """An audio chip that keeps one bit of the right volume at 0."""

    def step(self, scl, sda):
        result = super().step(scl, sda)
        if 0x4024 in self.registers:
            self.registers[0x4024] &= ~0x10
        return result


@pytest.mark.parametrize("chip, bits", [(AudioChip(0x3A), None), (Broken(), 0x10)])
def test_a_wrong_answer_never_reaches_the_bar(chip, bits):
    bench = Bench(chip)
    bench.burst(b"+", rounds=False)
    for _ in range(40_000):
        bench.step()
    assert not bench.words and len(bench.reports) == 2 and bench.reports[1] >> 12 == 4, bench.reports
    assert bits is None or bench.reports[1] == 0x4000 | bits
