"""Test partners in the PYNQ-Z2 overlay: Xilinx UART, SPI and I2C blocks that talk to the chip.

Register objects have read(offset) and write(offset, value). `run_all` loads shipped firmware for each role
and checks both ends. The same sequences run in simulation in test_internal/fpga/partners.
"""

import functools
import os
from time import monotonic, sleep

from tripwire_spec import TAGS

from tripc import compile_text

from .selftest import PROGRAMS, build, check, run_all as run_tests

DATA, CTRL, EVENT, ERR = (TAGS[name] for name in ("DATA", "CTRL", "EVENT", "ERR"))


class Uart:
    """AXI UART Lite (PG142): 115200 8N1 with 16-byte FIFOs."""

    RX, TX, STATUS, CTRL, DEPTH = 0x0, 0x4, 0x8, 0xC, 16

    def __init__(self, regs):
        self.regs = regs

    def clear(self):
        self.regs.write(self.CTRL, 3)
        self.regs.read(self.STATUS)                         # reading clears the error bits

    def send(self, data):
        """Queue at most one FIFO of bytes, which then leave back to back."""
        assert len(data) <= self.DEPTH
        for byte in data:
            self.regs.write(self.TX, byte)

    def receive(self, count, timeout=0.5):
        out, deadline = [], monotonic() + timeout
        while len(out) < count and monotonic() < deadline:
            status = self.regs.read(self.STATUS)
            if status & 0x60:
                raise AssertionError(f"partner UART saw {'a framing error' if status & 0x40 else 'an overrun'}")
            if status & 1:
                out.append(self.regs.read(self.RX) & 0xFF)
        return out


class Nack(Exception):
    pass


class I2cController:
    """AXI IIC (PG090) in dynamic mode. One call is one bus transaction ending in STOP."""

    SOFTR, CR, SR, TX, RX, ISR, RX_LIMIT = 0x40, 0x100, 0x104, 0x108, 0x10C, 0x20, 0x120
    START, STOP = 0x100, 0x200
    BUSY, RX_EMPTY, TX_EMPTY, TX_ERROR = 1 << 2, 1 << 6, 1 << 7, 1 << 1
    # tSU;STA, tSU;STO, tHD;STA, tSU;DAT, tBUF, tHIGH, tLOW, tHD;DAT in 47.6 MHz clocks
    TIMING, FAST = 0x128, (40, 40, 40, 20, 80, 40, 70, 10)

    def __init__(self, regs, timeout=0.2):
        self.regs, self.timeout, self.fast = regs, timeout, False

    def _run(self, entries, count):
        read, write = self.regs.read, self.regs.write
        assert len(entries) <= 16 and count <= 16
        write(self.SOFTR, 0xA)
        if self.fast:
            for i, clocks in enumerate(self.FAST):
                write(self.TIMING + 4 * i, clocks)
        write(self.RX_LIMIT, 15)
        write(self.CR, 2)                                   # clear the transmit FIFO
        write(self.CR, 1)
        write(self.ISR, read(self.ISR))                     # writing a 1 clears that bit
        for entry in entries:
            write(self.TX, entry)
        out, deadline = [], monotonic() + self.timeout
        while monotonic() < deadline:
            # Error first, then status: if that shows an idle bus and no bytes, nothing more can arrive.
            error, status = read(self.ISR) & self.TX_ERROR, read(self.SR)
            if not status & self.RX_EMPTY:
                out.append(read(self.RX) & 0xFF)
            elif not status & self.BUSY and (error or len(out) == count and status & self.TX_EMPTY):
                break
        error = read(self.ISR) & self.TX_ERROR              # it may have come after the last look
        write(self.SOFTR, 0xA)
        # A read ends with our own NACK, which sets the same flag, so only a short read is an error.
        if error and (count == 0 or len(out) < count):
            raise Nack
        if len(out) != count or status & self.BUSY:
            raise TimeoutError(f"I2C stopped: read {out}, status {status:#x}")
        return out

    def write(self, address, data):
        data = list(data)
        self._run([self.START | address << 1, *data[:-1], self.STOP | data[-1]], 0)

    def read(self, address, pointer, count):
        """Write a pointer, then a repeated START and a read."""
        return self._run([self.START | address << 1, pointer, self.START | address << 1 | 1, self.STOP | count], count)

    def answers(self, address):
        try:
            self.write(address, [0])
            return True
        except Nack:
            return False


def _expect(what, got, expected):
    if got != expected:
        raise AssertionError(f"{what}: got {got}, expected {expected}")


def _where(inside):
    return "inside the FPGA" if inside else "through the headers"


def uart(board, inside=True, blocks=32):
    """Random bytes both ways at once, then a held-low line and a clean recovery."""
    board.connect("uart", inside)
    board.load(build("uart", BAUD=115200))
    sleep(0.001)                                            # the line was low in reset: let that frame end
    board.uart.clear()
    for _ in range(blocks):
        to_chip, from_chip = os.urandom(16), os.urandom(16)
        board.uart.send(to_chip)
        for byte in from_chip:
            assert board.push(byte)
        _expect("partner UART", board.uart.receive(16), list(from_chip))
        check(board, "UART", board.collect(16, 0.1), [(DATA, byte) for byte in to_chip])
    board.uart_low(0.001)
    sleep(0.001)
    errors = []
    while (token := board.pop()) is not None:
        errors.append(token)
    if not errors or errors[0][0] != ERR:
        raise AssertionError(f"UART: a held-low line gave {errors}, expected ERR first")
    board.clear_unit_flags(1)
    board.uart.send(b"\x5a")
    check(board, "UART after an error", board.collect(1, 0.1), [(DATA, 0x5A)])
    return f"UART: {blocks * 16} bytes each way at 115200 and error recovery, {_where(inside)}"


def spi_target(board, inside=True, rounds=16):
    board.connect("spi_controller", inside)
    board.load(build("spi_target"))
    for size in [1, 2, 16] * (rounds // 3 + 1):
        sent, reply = os.urandom(size), os.urandom(size)
        board.stream(reply[:2], 0)                          # the first bytes must be waiting before select
        for byte in reply[2:]:
            assert board.push(byte)
        sleep(0.0005)
        _expect("partner SPI controller", board.spi(sent), reply)
        tokens = [(tag, data >> 15 if tag == EVENT else data) for tag, data in board.collect(size + 2, 0.1)]
        check(board, "SPI target", tokens, [(EVENT, 0), *((DATA, byte) for byte in sent), (EVENT, 1)])
    return f"SPI target: 1, 2 and 16-byte transfers both ways at 186 kHz, {_where(inside)}"


def spi_controller(board, inside=True, period=50):
    board.connect("spi_device", inside)
    board.load(build("w25q_jedec_id"))
    for _ in range(20):
        check(board, "flash ID", board.stream([0], 2, tag=EVENT), [(DATA, 0xEF), (DATA, 0x4017)])
    board.load(build("spi_controller", PERIOD=period))
    data = [byte if byte != 0x9F else 0 for byte in os.urandom(256)]
    board.stream([0], 0, tag=EVENT)
    got = board.stream(data, len(data))
    board.stream([1], 0, tag=EVENT)
    check(board, "SPI controller", got, [(DATA, byte) for byte in [0xA5, *data[:-1]]])
    return f"SPI controller: flash ID, then 256 bytes at {50 / period:g} MHz, {_where(inside)}"


def i2c_controller(board, inside=True, stretch=False, period=500):
    """Page writes, repeated-START reads and an unused address, against the overlay's I2C memory."""
    board.connect("i2c", inside, stretch=stretch, memory=True)
    board.load(build("i2c_controller", PERIOD=period))

    def run(commands, expected):
        for tag, word in commands:
            assert board.push(word, tag)
        check(board, "I2C controller", board.collect(len(expected), 0.2), [(DATA, value) for value in expected])

    start, stop = (EVENT, 0), (EVENT, 0x8000)
    for page in range(0, 256, 32):
        data = os.urandom(8)                                # starts at offset 6, so it wraps in the page
        run([start, (DATA, 0xA0), (DATA, page + 6), *((DATA, byte) for byte in data), stop], [0] * 10)
        run([start, (DATA, 0xA2), stop], [1])
        run([start, (DATA, 0xA0), (DATA, page), start, (DATA, 0xA1), *[(CTRL, 0)] * 7, (CTRL, 1), stop],
            [0, 0, 0, *data[2:], *data[:2]])
    return (f"I2C controller: page writes and repeated-START reads at {50000 / period:g} kHz"
            f"{' with clock stretching' if stretch else ''}, {_where(inside)}")


def i2c_target(board, inside=True, fast=False):
    """The chip as a memory: page writes, repeated-START reads and a wrong address."""
    board.connect("i2c", inside)
    board.load(build("i2c_target_eeprom_guard"))
    board.i2c.fast = fast
    try:
        _expect("initial memory", board.i2c.read(0x50, 0x10, 4), [0xFF] * 4)
        for page in range(0, 256, 32):
            data = list(os.urandom(8))
            board.i2c.write(0x50, [page + 6, *data])
            _expect("other address", board.i2c.answers(0x51), False)
            _expect("memory", board.i2c.read(0x50, page, 8), data[2:] + data[:2])
    except Nack:
        raise AssertionError("I2C target: the chip did not acknowledge") from None
    flags = board.unit_flags()
    _expect("unit flags", flags, [0] * len(flags))
    return f"I2C target: page writes and repeated-START reads at {400 if fast else 100} kHz, {_where(inside)}"


# A second lane for the I2C controller: a UART that answers each byte with bit 5 flipped, which swaps the case of a
# letter. It uses the pin units and the lane that the I2C controller leaves free, and no host tokens.
UART_LANE = """
param BAUD = 115200
const BIT = 50000000 / BAUD
pin U2: pin_a=uo0 txmode=shift nbits=10 period=BIT idle=1
pin U3: pin_a=ui0 rxmode=shift_rx nbits=10 period=BIT idle=1
own uo0 U2
connect L1.I0 <- U3.rx
connect U2.tx <- L1.O0

lane L1:
    K0 = 0x201                          # start and stop bits of the raw frame
    K1 = 0x200
    r1 = 0x40                           # data bit 5 in the raw frame
    states RX CHK
    slot: when RX, I0 is DATA do CMPM none <- I0, mask K0 val K1 -> f0 then CHK
    slot: when CHK, f0 == 1 do XOR O0 <- I0, r1, deq then RX
    slot: when CHK, f0 == 0 do MOV none <- I0, deq then RX
"""


def build_together(**params):
    """The shipped I2C controller on lane 0 and the UART on lane 1."""
    return compile_text((PROGRAMS / "i2c_controller.trw").read_text() + UART_LANE, params)[0]


def together(board, inside=True, period=500, rounds=32):
    """UART and I2C at the same time, each with its own partner. The UART bytes travel during the I2C transfers."""
    board.connect("uart+i2c", inside, memory=True)
    board.load(build_together(PERIOD=period))
    sleep(0.001)                                            # the UART line was low in reset
    board.uart.clear()
    start, stop = (EVENT, 0), (EVENT, 0x8000)
    for i in range(rounds):
        text, data, page = os.urandom(16), os.urandom(8), i * 8 % 256
        commands = [start, (DATA, 0xA0), (DATA, page), *((DATA, byte) for byte in data), stop,
                    start, (DATA, 0xA0), (DATA, page), start, (DATA, 0xA1), *[(CTRL, 0)] * 7, (CTRL, 1), stop]
        board.uart.send(text)
        for tag, word in commands:
            assert board.push(word, tag)
        _expect("partner UART", board.uart.receive(16), [byte ^ 0x20 for byte in text])
        check(board, "I2C controller", board.collect(21, 0.2), [(DATA, value) for value in [0] * 13 + list(data)])
    return (f"UART at 115200 and I2C at {50000 / period:g} kHz at the same time: {rounds * 16} bytes each way and "
            f"{rounds * 8} bytes written and read back, {_where(inside)}")


def three_at_once(board, rounds=16):
    """UART, SPI target and I2C target in one program, each with its own Xilinx partner, all at the same time.

    Everything that the chip sends is queued first, in an order that never makes one protocol wait for long:
    a UART byte leaves in 87 us and three SPI bytes take 129 us.

    The order of the tokens shows whether the three overlapped: a round counts if UART and SPI bytes arrived both
    before and after the first I2C byte. Linux may delay a round, so not every one has to.
    """
    overlapped = 0
    board.connect("uart+i2c", True)
    board.i2c.fast = False                                  # i2c_target may have left it at 400 kHz
    board.load(build("uart_spi_i2c", BAUD=115200, ADDR=0x50))
    sleep(0.001)                                            # the UART line was low in reset
    board.uart.clear()
    try:
        for _ in range(rounds):
            text, reply, value = os.urandom(16), os.urandom(16), os.urandom(1)[0]
            sent, answer, data = os.urandom(48), os.urandom(48), list(os.urandom(5))
            words = [(EVENT, value)]
            for i, byte in enumerate(answer):
                words.append((DATA, byte))
                if i % 3 == 2:
                    words.append((CTRL, reply[i // 3]))
            for tag, word in words:
                assert board.push(word, tag)
            sleep(0.0005)                                   # the first SPI byte must be waiting before select
            board.spi.prepare(sent)                         # slow from Python, so it comes before the starts
            board.uart.send(text)
            board.spi.begin()
            board.i2c.write(0x50, data)
            _expect("other I2C address", board.i2c.answers(0x51), False)
            _expect("I2C read", board.i2c.read(0x50, 0x77, 2), [value] * 2)
            _expect("partner SPI controller", board.spi.finish(), answer)
            _expect("partner UART", board.uart.receive(16), list(reply))
            tokens = board.collect(48 + 2 + 16 + 6, 0.1)
            _expect("UART", [word for tag, word in tokens if tag == CTRL], list(text))
            _expect("SPI", [word for tag, word in tokens if tag == DATA and not word >> 15], list(sent))
            _expect("SPI select", [word >> 15 for tag, word in tokens if tag == EVENT], [0, 1])
            _expect("I2C", [word & 0xFF for tag, word in tokens if tag == DATA and word >> 15], [*data, 0x77])
            kinds = ["uart" if tag == CTRL else "i2c" if word >> 15 else "spi" for tag, word in tokens if tag != EVENT]
            first = kinds.index("i2c")
            overlapped += all(kind in part for kind in ("uart", "spi") for part in (kinds[:first], kinds[first:]))
    except Nack:
        raise AssertionError("I2C target: the chip did not acknowledge") from None
    flags = board.unit_flags()
    _expect("unit flags", flags, [0] * len(flags))
    if not overlapped:
        raise AssertionError("all bytes were right, but the three protocols never overlapped")
    return (f"UART at 115200, SPI target at 186 kHz and I2C target at 100 kHz at the same time: {rounds * 16}, "
            f"{rounds * 48} and {rounds * 6} bytes to the chip, all right in both directions. "
            f"They overlapped in {overlapped} of {rounds} rounds, {_where(True)}")


def run_all(board, inside=True):
    """Every role against its partner. Returns True if all passed. Wiring for inside=False is in the README."""
    tests = [functools.partial(test, inside=inside) for test in (uart, spi_target, spi_controller, i2c_controller)]
    tests += [functools.partial(i2c_controller, inside=inside, stretch=True, period=130),
              functools.partial(i2c_target, inside=inside), functools.partial(i2c_target, inside=inside, fast=True),
              functools.partial(together, inside=inside)]
    if inside:                                              # its extra pins have no header
        tests.append(three_at_once)
    try:
        return run_tests(board, tests)
    finally:
        board.connect()
