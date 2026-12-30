"""Switch programs without a reset (ARCHITECTURE H2a, chips from v1.2 on). On the PYNQ-Z2, as root, from the unzipped package:

    python3 tools/host/switching.py [ROUNDS] [SEED]

Each round loads any shipped program, sends it random tokens and stops it at a random moment. Then a protocol test runs, with
its own firmware loaded over the old program. The reset pin of the chip stays high from the first round to the last.
"""

import functools
import pathlib
import random
import sys
from time import sleep

HOME = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HOME / "tools"))
from host import partners, selftest  # noqa: E402
from host.host import HM, clear_sequence  # noqa: E402
from tripc import compile_file  # noqa: E402

TESTS = [selftest.uart, selftest.spi, selftest.i2c, partners.uart, partners.spi_target, partners.spi_controller,
         partners.i2c_controller, functools.partial(partners.i2c_controller, stretch=True, period=130), partners.i2c_target,
         functools.partial(partners.i2c_target, fast=True), partners.together, partners.three_at_once]


class KeepRunning:
    """The control register of the board, with the reset pin of the chip always high."""

    def __init__(self, regs):
        self.regs, self.read = regs, regs.read

    def write(self, offset, value):
        self.regs.write(offset, value | 1)                  # Board.RESET_N


class NoReset:
    """The board without its reset: `load` switches, and `connect` clears the chip before the partner changes."""

    def __init__(self, board):
        self.board = board

    def __getattr__(self, name):
        return getattr(self.board, name)

    def load(self, image, run=True):
        self.board.switch(image, run)

    def connect(self, *partner, **options):
        self.board.fifo.stop(clear=True)
        for address, words in clear_sequence():             # also releases the pads: no edge of the old program for the partner
            self.board.write(address, words)
        self.board.connect(*partner, **options)


def images():
    """Every shipped program that compiles with its default settings."""
    out = {}
    for path in sorted((HOME / "programs").glob("*.trw")):
        try:
            out[path.stem] = compile_file(path, {})[0]
        except Exception:                                   # needs a setting
            continue
    return out


def disturb(board, rng, programs):
    """Leave the chip in the middle of something. Returns the names of the programs that ran."""
    names = rng.choices(sorted(programs), k=rng.randint(1, 3))
    for name in names:
        board.load(programs[name])
        if rng.random() < 0.5:
            board.fifo.stop()                               # nobody reads HOST_OUT
            for _ in range(rng.randrange(6)):
                board.write(HM["host_in"] + rng.randrange(4), [rng.getrandbits(16)])
        else:
            for _ in range(rng.randrange(200)):
                board.push(rng.getrandbits(16), rng.randrange(4))
        sleep(rng.random() * 0.003)
    return names


def run(board, rounds, seed=1, tests=TESTS, programs=None, say=print):
    """Returns the number of failed rounds."""
    programs, failed, switches = programs or images(), 0, 0
    board.connect()
    board.load(next(iter(programs.values())))               # the last reset
    gpio, chip = board.gpio, NoReset(board)
    board.gpio = KeepRunning(gpio)
    try:
        for n in range(rounds):
            rng = random.Random(seed * 1000003 + n)
            chip.connect()
            before, test = disturb(chip, rng, programs), rng.choice(tests)
            switches += len(before) + 1
            try:
                test(chip)
            except (AssertionError, TimeoutError, RuntimeError) as error:
                failed += 1
                say(f"FAIL round {n}, seed {seed}, after {', '.join(before)}: {type(error).__name__}: {error}")
    finally:
        board.gpio = gpio
    say(f"{rounds - failed} of {rounds} rounds passed. {switches} times a program was loaded over another, {len(programs)} different "
        "ones, without a reset")
    return failed


def main():
    from host.pynq_z2 import open_board
    rounds, seed = (int(word) for word in (sys.argv[1:] + ["300", "1"][len(sys.argv) - 1:])[:2])
    return run(open_board(HOME / "tripwire_pynq_z2.bit"), rounds, seed)


if __name__ == "__main__":
    sys.exit(bool(main()))
