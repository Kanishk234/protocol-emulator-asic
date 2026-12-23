"""Protocol checks that need no wiring. Each loads its own firmware, so running them in turn switches roles.

Disconnect partners first with board.connect(). `board` needs load(image), stream(words, count, tag=, idle=)
and unit_flags().
"""

import pathlib

from tripc import compile_text
from tripwire_spec import TAGS

PROGRAMS = pathlib.Path(__file__).resolve().parents[2] / "programs"
DATA, CTRL, EVENT = TAGS["DATA"], TAGS["CTRL"], TAGS["EVENT"]


def build(name, edits=(), **params):
    """Compile a shipped program with a few pins moved. Every edit must match."""
    text = (PROGRAMS / f"{name}.trw").read_text()
    for old, new in edits:
        if old not in text:
            raise ValueError(f"{name}: {old!r} not found")
        text = text.replace(old, new)
    return compile_text(text, params)[0]


def check(board, protocol, got, expected):
    flags = board.unit_flags()
    if got != expected or any(flags):
        first = next((i for i, pair in enumerate(zip(got, expected)) if pair[0] != pair[1]), min(len(got), len(expected)))
        raise AssertionError(f"{protocol}: {len(got)} of {len(expected)} tokens, first difference at {first}, "
                             f"read {got[first:first + 4]}, expected {expected[first:first + 4]}, unit flags {flags}")


def uart(board, data=bytes(range(256)), baud=115200):
    """TX and RX share pad uio0: back-to-back frames leave through the pin and are read back from it."""
    board.load(build("uart", [("pin_a=uo0", "pin_a=uio0"), ("pin_a=ui0", "pin_a=uio0"), ("own uo0", "own uio0")],
                     BAUD=baud))
    check(board, "UART", board.stream(data, len(data)), [(DATA, byte) for byte in data])
    return f"UART: {len(data)} back-to-back bytes at {baud} baud through pin uio0"


def spi(board, data=bytes(range(0, 256, 5)), period=50):
    """The receiver samples our own MOSI (uo1) inside the chip, clocked by our SCK."""
    board.load(build("spi_controller", [("pin_a=ui0", "pin_a=uo1")], PERIOD=period))
    board.stream([0], 0, tag=EVENT)                     # select
    got = board.stream(data, len(data))
    board.stream([1], 0, tag=EVENT)                     # deselect
    check(board, "SPI", got, [(DATA, byte) for byte in data])
    return f"SPI controller: {len(data)} bytes at {50e6 / period / 1e6:g} MHz, internal loopback"


def i2c(board, period=2000):
    """An empty bus on uio0/uio1: the address gets a NACK and a read returns ff. SCL is read back at its pin."""
    board.load(build("i2c_controller", PERIOD=period))
    got = []
    for word, tag, replies in ((0, EVENT, 0), (0xA0, DATA, 1), (0x8000, EVENT, 0),
                               (0, EVENT, 0), (0xA1, DATA, 1), (1, CTRL, 1), (0x8000, EVENT, 0)):
        got += board.stream([word], replies, tag=tag)
    check(board, "I2C", got, [(DATA, 1), (DATA, 1), (DATA, 0xFF)])
    return f"I2C controller: START, address, NACK and STOP at {50e6 / period / 1e3:g} kHz on an empty bus"


def run_all(board, tests=(uart, spi, i2c)):
    """Run every check, even after a failure. Returns True if all passed."""
    failures = 0
    for test in tests:
        try:
            print("PASS ", test(board))
        except (AssertionError, TimeoutError, RuntimeError) as error:
            failures += 1
            print("FAIL ", error)
    return not failures
