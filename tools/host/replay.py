"""Play recorded simulations into the PYNQ-Z2 overlay (fpga/pynq-z2/replay.v) and report the comparison.

A recording holds the chip's inputs and outputs for every clock of a chip-level simulation, made by
scripts/record_replays.py. A pass means the FPGA drove every output pin exactly as the chip RTL did.
"""

import gzip
import pathlib
from time import monotonic, sleep

BASE, DMA_BASE, SPAN = 0x43C10000, 0x40400000, 0x10000
CTRL, STATUS, CLOCKS, COMPARED, ERRORS, FIRST, EXPECTED, ACTUAL = range(0, 32, 4)
DMA_CR, DMA_SR, DMA_ADDRESS, DMA_LENGTH = 0x00, 0x04, 0x18, 0x28         # AXI DMA (PG021), simple mode
PINS = [f"{port}{bit}" for port in ("uo", "uio_out", "uio_oe") for bit in range(8)]


class Player:
    """`allocate(bytes)` returns a DMA buffer: item assignment, flush(), physical_address, freebuffer()."""

    def __init__(self, board, regs, dma, allocate):
        self.board, self.regs, self.dma, self.allocate = board, regs, dma, allocate

    def play(self, words, timeout=60):
        """Play little-endian 64-bit words. Returns a dict of results."""
        self.board.connect()                                    # core reset, partners and FIFOs off
        read, write = self.regs.read, self.regs.write
        buffer = self.allocate(len(words))
        try:
            buffer[:] = memoryview(words)
            buffer.flush()
            write(CTRL, 0)
            self.dma.write(DMA_CR, 4)                           # soft reset, also after an earlier failure
            while self.dma.read(DMA_CR) & 4:
                pass
            write(CTRL, 1)
            self.dma.write(DMA_CR, 1)
            self.dma.write(DMA_ADDRESS, buffer.physical_address)
            self.dma.write(DMA_LENGTH, len(words))
            deadline = monotonic() + timeout
            while read(STATUS) >> 16 < min(1024, len(words) // 8 - 8):
                if monotonic() > deadline:
                    raise TimeoutError(f"no data from DDR, DMA status {self.dma.read(DMA_SR):#x}")
            write(CTRL, 3)
            sleep(0.0001)
            while read(STATUS) & 1:
                if monotonic() > deadline:
                    raise TimeoutError("the recording did not finish")
                sleep(0.001)
            status = read(STATUS)
            return dict(done=status >> 1 & 1, starved=status >> 2 & 1, clocks=read(CLOCKS), compared=read(COMPARED),
                        errors=read(ERRORS), first=read(FIRST), expected=read(EXPECTED), actual=read(ACTUAL))
        finally:
            write(CTRL, 0)
            self.dma.write(DMA_CR, 4)
            buffer.freebuffer()

    def check(self, path):
        """Play one recording. Returns (passed, message)."""
        path = pathlib.Path(path)
        words = gzip.decompress(path.read_bytes())
        total = sum(int.from_bytes(words[i + 4:i + 8], "little") >> 11 for i in range(0, len(words), 8))
        got = self.play(words)
        name = path.name.replace(".rpl.gz", "")
        if not got["done"] or got["clocks"] != total:
            return False, f"{name}: stopped after {got['clocks']} of {total} clocks"
        if got["errors"]:
            pins = [pin for bit, pin in enumerate(PINS) if (got["expected"] ^ got["actual"]) >> bit & 1]
            return False, f"{name}: {got['errors']} clocks differ, first at {got['first']} on {', '.join(pins)}"
        return True, f"{name}: {got['compared']} clocks identical on all 24 output signals"


def run_all(player, folder="replays", match=""):
    """Play every recording. Returns True if all passed."""
    paths = [path for path in sorted(pathlib.Path(folder).glob("*.rpl.gz")) if match in path.name]
    results = []
    for path in paths:
        passed, message = player.check(path)
        results.append(passed)
        print("PASS " if passed else "FAIL ", message, flush=True)
    print(f"{sum(results)} of {len(results)} recordings passed")
    return bool(results) and all(results)
