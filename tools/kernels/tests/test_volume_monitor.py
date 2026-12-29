"""programs/volume_monitor.trw on the model: keys over UART, the volume over SPI, and a PC that reads it over I2C."""

import random

import pytest

from host.edid import edid, volume_name, volume_tables
from kernels import load_program
from protomodels.i2c import I2CController
from protomodels.uart import encode
from tripsim import Chip
from tripsim.isa import TAG_ERR

BIT, LOW, HIGH, START, STEP = 50e6 / 115200, 0x07, 0x97, 0x6F, 8


class Bench:
    def __init__(self, **params):
        self.chip, self.t, self.now = Chip(), 0, 0
        self.chip.settle_inputs(ui=1, uio=0xFF)
        load_program(self.chip, "volume_monitor", **params)
        self.line, self.letters, self.pc = [], None, None
        self.reports, self.spi, self.bits, self.before = [], [], [], (0, 1)
        self.together = 0                                       # SPI clocks while a PC reads and a letter arrives

    def step(self):
        chip = self.chip
        uo, out, enable = chip.outputs()
        sda, scl = (0 if enable >> i & 1 and not out >> i & 1 else 1 for i in (0, 1))
        assert scl                                              # a PC may not support clock stretching
        sck, mosi, cs = uo & 1, uo >> 1 & 1, uo >> 2 & 1
        if cs and not self.before[1]:
            assert len(self.bits) == 32 and not sck
            word = int("".join(map(str, self.bits)), 2)
            self.spi.append((word >> 24, word >> 8 & 0xFFFF, word & 0xFF))
            self.bits = []
        elif not cs and sck and not self.before[0]:
            self.bits.append(mosi)
            self.together += self.pc is not None and self.t < len(self.line)
        self.before = sck, cs
        if self.t >= len(self.line) and self.letters:
            self.line, self.t = encode(self.letters, BIT), 0
        if self.pc:
            pc_scl, pc_sda = self.pc.step(self.pc.scl, sda & self.pc.sda)
            scl, sda = pc_scl, sda & pc_sda
        chip.ui_in = self.line[self.t] if self.t < len(self.line) else 1
        chip.uio_in = 0xFC | sda | scl << 1
        chip.step()
        self.t += 1
        self.now += 1
        while chip.host_out:
            tag, word = chip.host_out.popleft()
            assert tag == TAG_ERR
            self.reports.append(word)

    def type(self, keys, bad_stop=()):
        self.line, self.t = encode(keys, BIT, bad_stop=bad_stop), 0
        for _ in range(len(self.line) + 3000):
            self.step()

    def read(self, parts=((72, 18), (127, 1)), khz=100):
        """What a PC gets that asks for these parts: (pointer, count)."""
        self.pc = pc = I2CController(50000 // khz)
        for pointer, count in parts:
            pc.write(0x50, [pointer])
            pc.read(0x50, count)
        while not pc.done():
            self.step()
        self.pc = None
        assert all(entry[2] for entry in pc.log if entry[0] == "W")
        return [entry[1] for entry in pc.log if entry[0] == "R"]


def level(keys, value=START, high=HIGH):
    for key in keys:
        if key == ord("+") and value + STEP <= high:
            value += STEP
        elif key == ord("-") and value - STEP >= LOW:
            value -= STEP
    return value


def monitor(value):
    data = edid(volume_name(value >> 3), "TRIPWIRE")
    assert sum(data) % 256 == 0
    return data


def check(bench, keys, start=START, high=HIGH):
    """The first volume, and one for each key."""
    values = [level(keys[:n], start, high) for n in range(len(keys) + 1)]
    assert bench.spi == [(0, ear, value) for value in values for ear in (0x4023, 0x4024)]
    assert [word & 255 for word in bench.reports if word >> 8 == 0x80] == values
    assert [word for word in bench.reports if not word >> 8] == list(keys)
    assert not [word for word in bench.reports if word >> 8 not in (0, 0x80, 0x10)]
    assert all(unit.stats["bad_tokens"] == 0 for unit in bench.chip.pins)
    data = monitor(values[-1])
    assert bench.read() == data[72:90] + data[127:]
    return values[-1]


def test_the_tables_are_those_of_the_edid():
    chip = Chip()
    load_program(chip, "volume_monitor")
    want = [START, *(byte for table in volume_tables().values() for byte in table)]
    assert [chip.sram.read(32 + i) for i in range(len(want))] == want


@pytest.mark.parametrize("seed", range(4))
def test_keys_change_the_volume_and_the_name(seed):
    bench, rng = Bench(), random.Random(seed)
    keys = bytes(rng.choice(b"+-+-x") for _ in range(16))       # back to back
    bench.type(keys)
    check(bench, keys)


@pytest.mark.parametrize("key, end", [(b"+", HIGH), (b"-", LOW)])
def test_the_limits_hold(key, end):
    bench = Bench()
    bench.type(key * 16)
    assert check(bench, key * 16) == end


@pytest.mark.parametrize("start, high, key", [(0x43, 0x4B, b"+"), (0x0B, 0x97, b"-"), (0xD7, 0xE7, b"+")])
def test_other_limits(start, high, key):
    bench = Bench(START=start, MAX=high)
    bench.type(key * 4)
    values = [word & 255 for word in bench.reports if word >> 15]
    assert values[0] == start and max(values) <= high and min(values) >= 3
    check_name = monitor(values[-1])
    assert bench.read() == check_name[72:90] + check_name[127:]


@pytest.mark.parametrize("khz", [90, 100, 105])
def test_a_pc_reads_while_letters_keep_coming(khz):
    bench = Bench()
    bench.type(b"++-+")
    bench.letters = b"xyz"                                      # they change nothing, but each one writes the volume again
    data = monitor(level(b"++-+"))
    assert bench.read(khz=khz) == data[72:90] + data[127:]
    assert bench.together > 500
    assert set(bench.spi[-20:]) == {(0, ear, level(b"++-+")) for ear in (0x4023, 0x4024)}


def test_the_whole_description_and_the_report_after_it():
    bench = Bench()
    bench.letters = b"x"
    assert bench.read([(0, 128)]) == monitor(START)
    assert bench.reports.count(0x1000) == 1


def test_a_bad_frame_changes_nothing():
    bench = Bench()
    bench.type(b"+", bad_stop=(0,))
    assert bench.reports == [0x8000 | START, 0x2000] and len(bench.spi) == 2
    bench.type(b"-")
    assert bench.reports[2:] == [ord("-"), 0x8000 | START - STEP]


def test_other_addresses_and_writes_are_ignored():
    bench = Bench()
    bench.type(b"")
    bench.pc = pc = I2CController(500)
    pc.write(0x37, [1, 2])
    pc.write(0x50, [84, 0x39, 0x39])
    while not pc.done():
        bench.step()
    assert [entry[2] for entry in pc.log if entry[0] == "W"] == [False, True, True, True, True]
    data = monitor(START)
    assert bench.read() == data[72:90] + data[127:]
