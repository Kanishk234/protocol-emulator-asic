"""Random protocol switching on the PYNQ-Z2. On the board, as root, from the unzipped package:

    python3 tools/host/stress.py HOURS [SEED]

Results go to stress.log. The seed and round number fix a round's test, settings and data, but not its timing.
"""

import collections
import pathlib
import random
import sys
import time
import types

HOME = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HOME / "tools"))
from host import partners, selftest  # noqa: E402


def data(rng, size):
    return bytes(rng.getrandbits(8) for _ in range(size))


def alone(test):
    def run(board, rng):
        board.connect()
        test(board, rng)
    return run


def replay(board, rng):
    # This recording shows the HOST_OUT bug, so a fixed design must differ from it.
    files = [path for path in sorted((HOME / "replays").glob("*.gz")) if "current_design" not in path.name]
    ok, message = board.player.check(rng.choice(files))
    assert ok, message


TESTS = {
    "UART loopback": alone(lambda b, r: selftest.uart(b, data(r, 1024), r.choice((115200, 230400, 460800, 1000000)))),
    "SPI loopback": alone(lambda b, r: selftest.spi(b, data(r, 256), r.choice((50, 24, 12, 10)))),
    "I2C empty bus": alone(lambda b, r: selftest.i2c(b, r.choice((2000, 500, 130)))),
    "UART partner": lambda b, r: partners.uart(b),
    "SPI target": lambda b, r: partners.spi_target(b),
    "SPI controller": lambda b, r: partners.spi_controller(b, period=r.choice((50, 24, 12, 10))),
    "I2C controller": lambda b, r: partners.i2c_controller(b, stretch=r.random() < 0.5, period=r.choice((500, 130))),
    "I2C target": lambda b, r: partners.i2c_target(b, fast=r.random() < 0.5),
    "recording": replay,
}


def run(board, hours, seed, say):
    """Returns the number of failed rounds."""
    passed, failed = collections.Counter(), collections.Counter()
    start, report, rounds = time.monotonic(), 900, 0
    elapsed = lambda: time.monotonic() - start
    while elapsed() < hours * 3600:
        rounds += 1
        rng = random.Random(seed * 1000003 + rounds)
        name = rng.choice(list(TESTS))
        partners.os = types.SimpleNamespace(urandom=lambda size, rng=rng: data(rng, size))
        try:
            TESTS[name](board, rng)
            passed[name] += 1
        except Exception as error:
            failed[name] += 1
            say(f"FAIL round {rounds} at {elapsed():.0f} s, {name}: {type(error).__name__}: {error}")
        if elapsed() > report:
            report += 900
            say(f"{elapsed():.0f} s: {sum(passed.values())} passed, {sum(failed.values())} failed")
    board.connect()
    for name in TESTS:
        say(f"{name}: {passed[name]} passed, {failed[name]} failed")
    say(f"END after {elapsed():.0f} s: {rounds} rounds, {sum(failed.values())} failed")
    return sum(failed.values())


def main():
    from host.pynq_z2 import open_board
    hours, seed = float(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 1
    with (HOME / "stress.log").open("w", buffering=1) as log:
        def say(text):
            log.write(text + "\n")
        try:
            board = open_board(HOME / "tripwire_pynq_z2.bit")
            say(f"start: {hours} h, seed {seed}\n" + (HOME / "manifest.txt").read_text().strip())
            return 1 if run(board, hours, seed, say) else 0
        except BaseException as error:
            say(f"STOPPED: {type(error).__name__}: {error}")
            raise


if __name__ == "__main__":
    sys.exit(main())
