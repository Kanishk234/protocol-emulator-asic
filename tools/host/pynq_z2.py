"""PYNQ-Z2 transport: the host SPI port and core reset, driven from the board's ARM processor.

The overlay (fpga/pynq-z2) puts AXI Quad SPI, AXI GPIO and host_stream in front of the unchanged chip top.
The classes here take any object with read(offset) and write(offset, value), so they run in tests
without a board. `open_board` is the only part that needs the pynq package.
"""

from time import monotonic, sleep

from tripwire_spec import HOST_IRQ_BITS, TAGS

from .host import HM, Host
from .screen import layout

SPI_BASE, GPIO_BASE, STREAM_BASE = 0x41E00000, 0x41200000, 0x43C00000
UART_BASE, PEER_SPI_BASE, IIC_BASE, SPAN = 0x42C00000, 0x41E10000, 0x41600000, 0x10000
# AXI Quad SPI registers (PG153)
SRR, CR, SR, DTR, DRR, SSR = 0x40, 0x60, 0x64, 0x68, 0x6C, 0x70
CR_BASE = 1 << 1 | 1 << 2 | 1 << 7          # enable, master, manual chip select; mode 0, MSB first
CR_FIFO_RESET, CR_INHIBIT = 1 << 5 | 1 << 6, 1 << 8
SR_RX_EMPTY = 1 << 0
FIFO = 256
# AXI GPIO registers
GPIO_CONTROL, GPIO_STATUS = 0x0, 0x8


class QuadSpi:
    """Callable full-duplex transfer: one chip-select-low transaction per call."""

    def __init__(self, regs, timeout=1.0):
        self.regs, self.timeout = regs, timeout
        regs.write(SRR, 0xA)
        regs.write(SSR, 1)
        regs.write(CR, CR_BASE | CR_FIFO_RESET | CR_INHIBIT)

    def __call__(self, data):
        self.regs.write(CR, CR_BASE | CR_FIFO_RESET | CR_INHIBIT)
        self.select()
        try:
            return self.clock(data)
        finally:
            self.release()

    def select(self):
        self.regs.write(SSR, 0)

    def release(self):
        self.regs.write(CR, CR_BASE | CR_INHIBIT)
        self.regs.write(SSR, 1)

    def clock(self, data):
        """Send bytes and return the reply, with chip select left as it is."""
        read, write, reply = self.regs.read, self.regs.write, bytearray()
        deadline = monotonic() + self.timeout
        for start in range(0, len(data), FIFO):             # the clock pauses between FIFO loads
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
        return bytes(reply)

    def prepare(self, data):
        """Fill the FIFO, at most once. `begin` starts the transfer and returns at once. `finish` gives the reply."""
        assert len(data) <= FIFO
        self.regs.write(CR, CR_BASE | CR_FIFO_RESET | CR_INHIBIT)
        for byte in data:
            self.regs.write(DTR, byte)
        self.count = len(data)

    def begin(self):
        self.regs.write(SSR, 0)
        self.regs.write(CR, CR_BASE)

    def finish(self):
        reply, deadline = bytearray(), monotonic() + self.timeout
        try:
            while len(reply) < self.count:
                if not self.regs.read(SR) & SR_RX_EMPTY:
                    reply.append(self.regs.read(DRR) & 0xFF)
                elif monotonic() > deadline:
                    raise TimeoutError("SPI transfer did not finish")
        finally:
            self.regs.write(CR, CR_BASE | CR_INHIBIT)
            self.regs.write(SSR, 1)
        return bytes(reply)


class HostStream:
    """The FIFOs of fpga/pynq-z2/host_stream.v, which move HOST_IN and HOST_OUT tokens in hardware."""

    CTRL, STATUS, TX, RX = 0x0, 0x4, 0x8, 0xC

    def __init__(self, regs):
        self.regs, self.running = regs, False

    def _switch(self, on):
        self.regs.write(self.CTRL, int(on))
        deadline = monotonic() + 1
        while self.regs.read(self.STATUS) & 1 != int(on):
            if monotonic() > deadline:
                raise TimeoutError("host_stream did not switch")

    def start(self):
        self._switch(True)
        self.running = True

    def stop(self, clear=False):
        self._switch(False)
        self.running = False
        if clear:
            self.regs.write(self.CTRL, 2)

    def push(self, data, tag):
        if self.regs.read(self.STATUS) >> 1 & 1:
            return False
        self.regs.write(self.TX, tag << 16 | data)
        return True

    def pop(self):
        value = self.regs.read(self.RX)
        return (value >> 16 & 3, value & 0xFFFF) if value >> 31 else None

    def queued(self):
        """How many tokens wait to be sent. Always 0 with an FPGA build from before December 27, 2026."""
        return self.regs.read(self.TX)

    def waiting(self):
        """How many received tokens can be read."""
        return self.regs.read(self.STATUS) >> 16

    def push_many(self, words, tag):
        """The caller must know that there is room."""
        array, words = getattr(self.regs, "array", None), [tag << 16 | word for word in words]
        if array is None:
            for word in words:
                self.regs.write(self.TX, word)
        elif words:                                         # one numpy call: 0.4 us per word instead of 15
            array[[self.TX // 4] * len(words)] = words

    def pop_many(self, count):
        """Take `count` tokens, at most `waiting()`, without their tags."""
        array = getattr(self.regs, "array", None)
        if array is None or not count:
            return [self.regs.read(self.RX) & 0xFFFF for _ in range(count)]
        return [int(word) & 0xFFFF for word in array[[self.RX // 4] * count]]

    def sent(self):
        return bool(self.regs.read(self.STATUS) >> 2 & 1)


class Board(Host):
    """The host API plus core reset, buffered tokens and the choice of test partner.

    Loading always resets first, so no routine survives a switch, then hands the token registers to
    host_stream. Any other register access pauses it for that transfer.
    """

    PARTNERS = {None: 0, "uart": 1, "spi_controller": 2, "spi_device": 3, "i2c": 4, "uart+i2c": 5, "monitor": 6,
                "monitor_volume": 6,        # the monitor, with the audio chip over SPI and the UART partner
                "tv": 6,        # with TV: the control wire of the HDMI output
                "usb": 7, "audio": 0,       # the audio chip is partner 0 with INSIDE
                "audio_spi": 0,             # the same over SPI, and it makes the sound clocks
                "volume": 0}                # the audio chip over I2C, with the UART and SPI controller partners
    RESET_N, INSIDE, UART_LOW, STRETCH, MEMORY = 1, 1 << 1, 1 << 5, 1 << 6, 1 << 7
    HOTPLUG = AUDIO_CLOCK_OFF = UART_LOW    # the same bit, for the monitor and the audio chip
    AUDIO_SOUND = TV = STRETCH
    PICTURE = AUDIO_SPI = MEMORY            # with a TV: the text screen of text_screen.v

    def __init__(self, spi_regs, gpio_regs, stream_regs):
        self.gpio, self.fifo, self.control = gpio_regs, HostStream(stream_regs), 0
        self.port = QuadSpi(spi_regs)
        super().__init__(self._transfer)
        self.reset()

    def _transfer(self, data):
        if not self.fifo.running:
            return self.port(data)
        self.fifo.stop()
        try:
            return self.port(data)
        finally:
            self.fifo.start()

    def reset(self):
        self.fifo.stop(clear=True)
        self.gpio.write(GPIO_CONTROL, self.control & ~self.RESET_N)
        sleep(0.001)
        self.gpio.write(GPIO_CONTROL, self.control | self.RESET_N)
        sleep(0.001)
        if not self.gpio.read(GPIO_STATUS) >> 1 & 1:
            raise RuntimeError("the core is still in reset: check BTN0 and the overlay")
        found = self.ident()
        if found != [0x0102, 0x7157]:
            raise RuntimeError(f"wrong chip ID over host SPI: {[hex(word) for word in found]}")
        # host_stream reads a token only while IRQ is high: see docs/BUGS.md, HOST_OUT poll.
        self.write(HM["irq_en"], [1 << HOST_IRQ_BITS["host_out"]])

    def connect(self, partner=None, inside=True, stretch=False, memory=False):
        """Choose the test partner and hold the core in reset. Load firmware next.

        `inside` wires the partner to the chip in the FPGA. Otherwise it uses the Arduino header.
        """
        self.fifo.stop(clear=True)
        self.control = (self.PARTNERS[partner] << 2 | self.INSIDE * bool(inside and partner)
                        | self.STRETCH * stretch | self.TV * (partner == "tv") | self.AUDIO_SPI * (partner in ("audio_spi", "volume", "monitor_volume"))
                        | self.AUDIO_SOUND * (partner == "volume")
                        | self.MEMORY * memory)
        self.gpio.write(GPIO_CONTROL, self.control)

    def uart_low(self, seconds):
        """Hold the partner UART's line to the chip low, which is a framing error."""
        self.gpio.write(GPIO_CONTROL, self.control | self.RESET_N | self.UART_LOW)
        sleep(seconds)
        self.gpio.write(GPIO_CONTROL, self.control | self.RESET_N)

    def hold(self):
        """Stop the chip in reset until the next load()."""
        self.fifo.stop(clear=True)
        self.gpio.write(GPIO_CONTROL, self.control & ~self.RESET_N)

    def plug_monitor(self, there=True):
        """With partner "monitor" or "monitor_volume", after loading the firmware: tell the PC at the HDMI input that a screen is there."""
        if self.control >> 2 & 7 != self.PARTNERS["monitor"] or self.control & self.TV:
            raise RuntimeError('call connect("monitor") first')
        self.gpio.write(GPIO_CONTROL, self.control | self.RESET_N | self.HOTPLUG * there)

    def write_screen(self, text, image):
        """After connect("tv"): load `image`, which is programs/uart.trw, and send the text with it.

        The first text turns the picture on. It stays, also with other firmware, until the next connect.
        The screen returns every byte. True if they all came back right. Load the next firmware afterwards.
        """
        if self.control >> 2 & 7 != self.PARTNERS["tv"] or not self.control & self.TV:
            raise RuntimeError('call connect("tv") first')
        data = layout(text)
        self.control |= self.PICTURE
        self.load(image)
        self.collect(4, 0.002)                              # nothing, unless the line was not quiet yet
        return [value for _, value in self.stream(data, len(data), idle=0.1)] == list(data)

    def audio_clock(self, on):
        """Start or stop the 12.5 MHz clock that the FPGA gives the board's audio chip."""
        self.gpio.write(GPIO_CONTROL, self.control | self.RESET_N | self.AUDIO_CLOCK_OFF * (not on))

    def connect_sound(self):
        """The audio chip's sound wires instead of its I2C control. It must already listen on them, not drive them."""
        self.connect("audio")
        self.control |= self.AUDIO_SOUND
        self.gpio.write(GPIO_CONTROL, self.control)

    def load(self, image, run=True):
        self.reset()
        self.switch(image, run)

    def switch(self, image, run=True):
        """Load over the program that runs now, without a reset (ARCHITECTURE H2a). Needs a chip from v1.2 on."""
        self.fifo.stop(clear=True)
        super().load(image, run)
        self.write(HM["irq_en"], [1 << HOST_IRQ_BITS["host_out"]])      # the clear switched it off
        if run:
            self.fifo.start()

    def push(self, data, tag=TAGS["DATA"]):
        return self.fifo.push(data, tag)

    def pop(self):
        return self.fifo.pop()

    pop_burst = pop

    def stream(self, words, count, tag=TAGS["DATA"], idle=0.5):
        """Send every word and read up to `count` tokens, returned as (tag, data).

        Returns fewer tokens after `idle` seconds without progress. Raises if a word could not be sent.
        """
        words, tokens, sent, deadline = list(words), [], 0, monotonic() + idle
        while sent < len(words) or len(tokens) < count or not self.fifo.sent():
            token = self.fifo.pop() if len(tokens) < count else None
            if token is not None:
                tokens.append(token)
            pushed = sent < len(words) and self.fifo.push(words[sent], tag)
            sent += pushed
            if token is not None or pushed:
                deadline = monotonic() + idle
            elif monotonic() > deadline:
                break
        if sent < len(words) or not self.fifo.sent():
            raise TimeoutError(f"the chip stopped taking HOST_IN words; read {tokens[:8]}")
        return tokens

    def exchange(self, words, room=1000, idle=0.05):
        """For firmware that returns one word for each word it gets, such as i2s: keep it fed without a gap.

        Returns the received words, the seconds it took, and the fewest words that were waiting to be sent.
        """
        fifo, received, sent, lowest = self.fifo, [], 0, room
        start = last = monotonic()
        while len(received) < len(words):
            count = fifo.waiting()
            if count:
                received += fifo.pop_many(count)
                last = monotonic()
                if sent < len(words):
                    lowest = min(lowest, sent - len(received))
            elif monotonic() - last > idle:
                break
            block = words[sent:sent + room - (sent - len(received))]
            fifo.push_many(block, TAGS["DATA"])
            sent += len(block)
            sleep(0.002)
        return received, last - start, lowest

    def collect(self, count, timeout=1.0):
        """Read up to `count` HOST_OUT tokens, stopping after `timeout` seconds without one."""
        return self.stream([], count, idle=timeout)


def open_board(bitfile):
    """Program the overlay on a PYNQ-Z2 and return a Board. Run on the board itself."""
    from pynq import MMIO, Overlay, allocate
    from pynq.ps import Clocks

    from . import replay
    from .partners import I2cController, Uart

    overlay = Overlay(str(bitfile))
    for name, expected in (("fclk0_mhz", 50), ("fclk1_mhz", 1000 / 21)):
        if abs(getattr(Clocks, name) - expected) > 0.1:
            raise RuntimeError(f"{name} is {getattr(Clocks, name)}, expected {expected:.3f}")
    board = Board(MMIO(SPI_BASE, SPAN), MMIO(GPIO_BASE, SPAN), MMIO(STREAM_BASE, SPAN))
    board.overlay = overlay
    board.uart = Uart(MMIO(UART_BASE, SPAN))
    board.spi = QuadSpi(MMIO(PEER_SPI_BASE, SPAN))
    board.i2c = I2cController(MMIO(IIC_BASE, SPAN))
    board.player = replay.Player(board, MMIO(replay.BASE, SPAN), MMIO(replay.DMA_BASE, SPAN),
                                 lambda size: allocate(size, dtype="u1"))
    return board
