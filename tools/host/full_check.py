"""Every check of the chip on the PYNQ-Z2 that needs no wires, in one go. As root, from the unzipped package:

    python3 tools/host/full_check.py [HOURS]

Runs for about 15 minutes, and then HOURS (1) of random tests. It goes on after a failure. The results are in full_check.log.
"""

import os
import pathlib
import sys
import time
import traceback

HOME = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(HOME / "tools"))
from host import partners, replay, selftest, stress, switching  # noqa: E402


class Log:
    """Everything that is printed goes to the file as well."""

    def __init__(self, path):
        self.file, self.screen = path.open("w", buffering=1), sys.stdout

    def write(self, text):
        self.screen.write(text)
        self.file.write(text)

    def flush(self):
        self.screen.flush()


def host_link(board):
    for _ in range(20):
        board.reset()                                       # raises an error if the ID is wrong
        for _ in range(100):
            found = board.ident()
            assert found == [0x0102, 0x7157], found
    print("2000 ID reads over 20 resets")
    return True


def three_protocols(board):
    board.connect()
    return all([selftest.run_all(board) for _ in range(10)])


def test_partners(board):
    return all([partners.run_all(board) for _ in range(10)])


def uart_bursts(board):
    board.connect()
    return selftest.run_all(board, [lambda b: selftest.uart(b, os.urandom(8192))] * 50)


def main():
    from host.pynq_z2 import open_board
    hours = float(sys.argv[1]) if len(sys.argv) > 1 else 1
    sys.stdout = Log(HOME / "full_check.log")
    print((HOME / "manifest.txt").read_text().strip())
    board = open_board(HOME / "tripwire_pynq_z2.bit")
    steps = {
        "host link": host_link,
        "three protocols on one image": three_protocols,
        "separate test partners": test_partners,
        "long UART bursts": uart_bursts,
        "recordings": lambda b: replay.run_all(b.player, HOME / "replays"),
        "switching without a reset": lambda b: switching.run(b, 300) == 0,
        f"{hours:g} h of random tests": lambda b: stress.run(b, hours, 1, print) == 0,
    }
    results = {}
    for name, step in steps.items():
        print(f"\n== {name}", flush=True)
        start = time.monotonic()
        try:
            results[name] = bool(step(board))
        except Exception:                                   # the other steps still say something
            print(traceback.format_exc())
            results[name] = False
        print(f"== {name}: {'PASS' if results[name] else 'FAIL'}, {time.monotonic() - start:.0f} s", flush=True)
    print("\n" + "\n".join(f"{'PASS' if ok else 'FAIL'}  {name}" for name, ok in results.items()))
    return not all(results.values())


if __name__ == "__main__":
    sys.exit(main())
