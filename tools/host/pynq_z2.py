"""PYNQ-Z2 transport: the host SPI port and core reset, driven from the board's ARM processor.

The overlay (fpga/pynq-z2) puts an AXI Quad SPI and an AXI GPIO in front of the unchanged chip top.
`QuadSpi` and `Board` take any object with read(offset) and write(offset, value), so they run in tests
without a board. `open_board` is the only part that needs the pynq package.
"""

from time import monotonic, sleep

from .host import Host

SPI_BASE, GPIO_BASE, SPAN = 0x41E00000, 0x41200000, 0x10000
# AXI Quad SPI registers (PG153)
SRR, CR, SR, DTR, DRR, SSR = 0x40, 0x60, 0x64, 0x68, 0x6C, 0x70
CR_BASE = 1 << 1 | 1 << 2 | 1 << 7          # enable, master, manual chip select; mode 0, MSB first
CR_FIFO_RESET, CR_INHIBIT = 1 << 5 | 1 << 6, 1 << 8
SR_RX_EMPTY = 1 << 0
FIFO = 256
# AXI GPIO registers
GPIO_RESET_N, GPIO_STATUS = 0x0, 0x8


class QuadSpi:
    """Callable full-duplex transfer: one chip-select-low transaction per call."""

    def __init__(self, regs, timeout=1.0):
        self.regs, self.timeout = regs, timeout
        regs.write(SRR, 0xA)
        regs.write(SSR, 1)
        regs.write(CR, CR_BASE | CR_FIFO_RESET | CR_INHIBIT)

    def __call__(self, data):
        read, write, reply = self.regs.read, self.regs.write, bytearray()
        deadline = monotonic() + self.timeout
        write(CR, CR_BASE | CR_FIFO_RESET | CR_INHIBIT)
        write(SSR, 0)
        try:
            for start in range(0, len(data), FIFO):         # the clock pauses between FIFO loads
                chunk = data[start:start + FIFO]
                for byte in chunk:
                    write(DTR, byte)
                write(CR, CR_BASE)
                for _ in chunk:
                    while read(SR) & SR_RX_EMPTY:
                        if monotonic() > deadline:
                            raise TimeoutError("host SPI transfer did not finish")
                    reply.append(read(DRR) & 0xFF)
                write(CR, CR_BASE | CR_INHIBIT)
        finally:
            write(CR, CR_BASE | CR_INHIBIT)
            write(SSR, 1)
        return bytes(reply)


class Board(Host):
    """The host API plus core reset. Loading always resets first, so no routine survives a switch."""

    def __init__(self, spi_regs, gpio_regs):
        self.gpio = gpio_regs
        super().__init__(QuadSpi(spi_regs))
        self.reset()

    def reset(self):
        self.gpio.write(GPIO_RESET_N, 0)
        sleep(0.001)
        self.gpio.write(GPIO_RESET_N, 1)
        sleep(0.001)
        if not self.gpio.read(GPIO_STATUS) >> 1 & 1:
            raise RuntimeError("the core is still in reset: check BTN0 and the overlay")
        found = self.ident()
        if found != [0x0102, 0x7157]:
            raise RuntimeError(f"wrong chip ID over host SPI: {[hex(word) for word in found]}")

    def irq(self):
        return bool(self.gpio.read(GPIO_STATUS) & 1)

    def load(self, image, run=True):
        self.reset()
        super().load(image, run)

    def collect(self, count, timeout=1.0):
        """Read up to `count` HOST_OUT tokens as (tag, data), stopping at the timeout."""
        tokens, deadline = [], monotonic() + timeout
        while len(tokens) < count and monotonic() < deadline:
            token = self.pop_burst()
            if token is not None:
                tokens.append(token)
        return tokens


def open_board(bitfile):
    """Program the overlay on a PYNQ-Z2 and return a Board. Run on the board itself."""
    from pynq import MMIO, Overlay
    from pynq.ps import Clocks

    overlay = Overlay(str(bitfile))
    if abs(Clocks.fclk0_mhz - 50) > 0.1:
        raise RuntimeError(f"core clock is {Clocks.fclk0_mhz} MHz, expected 50")
    board = Board(MMIO(SPI_BASE, SPAN), MMIO(GPIO_BASE, SPAN))
    board.overlay = overlay
    return board
