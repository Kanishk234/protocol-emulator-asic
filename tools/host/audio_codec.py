"""The chip as I2C controller for a real device: the ADAU1761 audio chip on the PYNQ-Z2.

The shipped i2c_controller firmware runs unchanged. Every expected value comes from somebody else: the register
map and start values from the Linux driver (sound/soc/codecs/adau1761.c, adau17x1.c), and the start-up order from
PYNQ's own driver. No audio output is switched on.

The lock bit was checked on December 25, 2026 against Linux's own I2C driver on the same board: both see it freeze while
the PLL is off, and go from unlocked to locked in 1 to 2 ms after it is switched on.
"""

import functools
import os
from time import monotonic, sleep

from .partners import CTRL, DATA, EVENT
from .selftest import build, check, run_all as run_tests

ADDRESS = 0x3B
CLOCK_CONTROL, PLL_CONTROL = 0x4000, 0x4002
# 12.5 MHz * (3 + 2913/3125) = 49.152 MHz = 1024 * 48 kHz. Bytes: M, N, R << 3 | fractional, enable.
PLL = [3125 >> 8, 3125 & 0xFF, 2913 >> 8, 2913 & 0xFF, 3 << 3 | 1]
PLL_ON, PLL_LOCKED = 1, 2
# Registers that do not start at 0. This test never writes them.
START_VALUES = {0x402D: 0xAA, 0x402F: 0xAA, 0x4036: 0x03, 0x40EB: 0x01}
# Digital volumes of the ADCs and DACs: 8 bits each, in two neighboring pairs. The converters stay off.
VOLUMES = 0x401A, 0x402B
START, STOP = (EVENT, 0), (EVENT, 0x8000)


class AudioCodec:
    def __init__(self, board, period, pll=PLL):
        self.board, self.transactions, self.pll = board, 0, pll
        sleep(0.001)                                        # an earlier STOP may still be on the wires
        board.connect("audio")
        board.load(build("i2c_controller", PERIOD=period))

    def _run(self, commands, count):
        """One bus transaction. Returns the ACK bits and bytes that the chip reports."""
        for tag, word in commands:
            if not self.board.push(word, tag):
                raise AssertionError("I2C: HOST_IN is full")
        got = self.board.collect(count, 0.2)
        self.transactions += 1
        if len(got) != count or any(tag != DATA for tag, _ in got):
            raise AssertionError(f"I2C: {len(got)} of {count} answers from the chip: {got[:8]}")
        return [word for _, word in got]

    def answers(self, address):
        return self._run([START, (DATA, address << 1), STOP], 1) == [0]

    def write(self, register, data):
        sent = [ADDRESS << 1, register >> 8, register & 0xFF, *data]
        if any(self._run([START, *((DATA, byte) for byte in sent), STOP], len(sent))):
            raise AssertionError(f"audio chip: no acknowledge in a write to {register:#06x}. After an SPI test it listens "
                                 "to I2C again only when the board was switched off and on")

    def read(self, register, count=1):
        sent = [START, (DATA, ADDRESS << 1), (DATA, register >> 8), (DATA, register & 0xFF),
                START, (DATA, ADDRESS << 1 | 1), *[(CTRL, 0)] * (count - 1), (CTRL, 1), STOP]
        got = self._run(sent, 4 + count)
        if any(got[:4]):
            raise AssertionError(f"audio chip: no acknowledge in a read from {register:#06x}")
        return got[4:]

    def watch_pll(self, reads, on=False):
        """Switch the PLL on if asked, and queue full reads of the PLL register, so that the bus sets the pace and not Python.

        Every read must give our settings back. Returns the last byte of each, which holds the lock bit, and the
        average time of one read.
        """
        one = [START, (DATA, ADDRESS << 1), (DATA, PLL_CONTROL >> 8), (DATA, PLL_CONTROL & 0xFF),
               START, (DATA, ADDRESS << 1 | 1), *[(CTRL, 0)] * 5, (CTRL, 1), STOP]
        write = [ADDRESS << 1, PLL_CONTROL >> 8, PLL_CONTROL & 0xFF, *self.pll, PLL_ON]
        first = [START, *((DATA, byte) for byte in write), STOP] if on else []
        acks = len(write) if on else 0
        start = monotonic()
        got = self._run([*first, *one * reads], acks + 10 * reads)
        seconds = (monotonic() - start) / reads
        self.transactions += reads - 1
        if any(got[:acks]):
            raise AssertionError("audio chip: no acknowledge in a write to the PLL")
        status = []
        for i in range(acks, len(got), 10):
            self.expect("the PLL settings", got[i:i + 9], [0, 0, 0, 0, *self.pll])
            status.append(got[i + 9])
        return status, seconds

    def empty_volumes(self):
        """Set the volumes back to 0 and read them, then stop the core clock.

        While that clock is off, the audio chip mixes (ORs) the last volume it read into the last byte of what we read
        from its clock registers, lock bit included. Linux's own driver sees the same. So the last one must be 0.
        """
        for register in VOLUMES:
            self.write(register, [0, 0])
        for register in VOLUMES:
            self.read(register, 2)
        self.write(CLOCK_CONTROL, [0x0E])

    def clean_start(self, reads):
        """Remove what an earlier test may have left behind, which needs the core clock and so the PLL."""
        self.restart_pll(reads)
        self.write(CLOCK_CONTROL, [0x0F])
        self.empty_volumes()

    def restart_pll(self, reads):
        """Switch the PLL off and on with the core clock off, and watch the lock bit."""
        self.write(CLOCK_CONTROL, [0x0E])                   # core clock off, from the PLL, 1024 x fS
        self.write(PLL_CONTROL, [*self.pll, 0])
        return self.watch_pll(reads, on=True)

    def lock_time(self, watched):
        """The PLL must first be seen on but not locked, then locked for good.

        The audio chip freezes this byte while the PLL is off or has no clock, so a lone "locked" proves nothing.
        """
        status, seconds = watched
        waiting = status.count(PLL_ON)
        locked = len(status) - waiting
        if not waiting or not locked or status != [PLL_ON] * waiting + [PLL_ON | PLL_LOCKED] * locked:
            raise AssertionError(f"audio chip: the PLL status did not go from unlocked to locked: {status}")
        return (waiting + 1) * seconds

    @staticmethod
    def expect(what, got, expected):
        if got != expected:
            raise AssertionError(f"audio chip, {what}: read {[hex(v) for v in got]}, "
                                 f"expected {[hex(v) for v in expected]}")


def registers(board, period=500, rounds=1000, addresses=range(0x08, 0x78), reads=40):
    """Find the audio chip, start its clock, check its start values, then write and read back random bytes."""
    codec = AudioCodec(board, period)
    found = [address for address in addresses if codec.answers(address)]
    codec.expect("addresses that answer", found, [ADDRESS])
    codec.clean_start(reads)
    lock = codec.lock_time(codec.restart_pll(reads))
    codec.write(CLOCK_CONTROL, [0x0F])                      # the other registers need the core clock
    codec.expect("clock control", codec.read(CLOCK_CONTROL), [0x0F])
    for register, value in START_VALUES.items():
        codec.expect(f"start value of {register:#06x}", codec.read(register), [value])
    try:
        for _ in range(rounds):
            data = {register: list(os.urandom(2)) for register in VOLUMES}
            for register, pair in data.items():
                codec.write(register, pair)
            for register, pair in data.items():
                codec.expect(f"{register:#06x} and the next", codec.read(register, 2), pair)
    finally:
        codec.empty_volumes()
    check(board, "I2C controller", [], [])                  # no unit may have raised a flag
    return (f"audio chip at {50000 / period:.0f} kHz: only {ADDRESS:#04x} answers, PLL locked within "
            f"{lock * 1000:.1f} ms, {len(START_VALUES)} start values correct, {rounds * 4} random bytes written and "
            f"read back, {codec.transactions} I2C transactions, 0 errors")


def needs_clock(board, period=130, reads=40):
    """Control test: without its input clock the audio chip must show no new lock. When the clock returns, it must."""
    codec = AudioCodec(board, period)
    try:
        codec.clean_start(reads)
        before = codec.lock_time(codec.restart_pll(reads))
        board.audio_clock(False)
        sleep(0.001)
        frozen, seconds = codec.restart_pll(reads)
        if len(set(frozen)) != 1:
            raise AssertionError(f"audio chip: the PLL status changed with its clock stopped: {frozen}")
        board.audio_clock(True)
        after = codec.lock_time(codec.watch_pll(reads))
    finally:
        board.audio_clock(True)
    check(board, "I2C controller", [], [])
    return (f"audio chip: PLL locks within {before * 1000:.1f} ms, its status stands still for "
            f"{reads * seconds * 1000:.0f} ms without a clock, and it locks within {after * 1000:.1f} ms of the "
            f"clock's return")


def run_all(board, rounds=20000):
    """Both speeds, the control test, then a long run. Returns True if all passed."""
    tests = [functools.partial(registers, period=500), functools.partial(registers, period=130),
             functools.partial(needs_clock, period=130), functools.partial(registers, period=130, rounds=rounds)]
    try:
        return run_tests(board, tests)
    finally:
        board.connect()
