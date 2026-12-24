"""Shipped firmware on the full chip against the PYNQ-Z2 test partners, connected inside the FPGA and by wire.

The partner clock is 47.6 MHz, as on the board, so its edges drift through every phase of the 50 MHz core.
"""

import pathlib

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge, Timer

from host.host import frame_write, load_sequence
from tripc import compile_file

PROGRAMS = pathlib.Path(__file__).resolve().parents[3] / "programs"
DATA, CTRL, EVENT, ERR = range(4)
UART, CONTROLLER, DEVICE, I2C = range(1, 5)
RESET_N, INSIDE, BREAK, STRETCH, MEMORY = 1, 2, 1 << 5, 1 << 6, 1 << 7
STATUS, TX, RX = 4, 8, 12


class Bench:
    def __init__(self, dut):
        self.dut = dut

    async def start(self, partner, program, inside=True, extra=0, **params):
        d = self.dut
        cocotb.start_soon(Clock(d.clk50, 20, unit="ns").start())
        cocotb.start_soon(Clock(d.clk_peer, 21, unit="ns").start())
        for name, idle in dict(axi_rst_n=0, control=0, spi_cs_n=1, spi_sck=0, spi_mosi=0, uart_txd=1, peer_sck=0,
                               peer_mosi=0, peer_cs_n=1, iic_sda_low=0, iic_scl_low=0, awaddr=0, araddr=0,
                               awvalid=0, wvalid=0, arvalid=0, wdata=0).items():
            getattr(d, name).value = idle
        d.wired.value = int(not inside)
        await ClockCycles(d.clk50, 10)
        d.axi_rst_n.value = 1
        self.control = RESET_N | INSIDE * inside | partner << 2 | extra
        d.control.value = self.control
        await ClockCycles(d.clk50, 10)
        image, _ = compile_file(PROGRAMS / f"{program}.trw", params)
        await self.write(0x0003, [0x100])
        for address, words in load_sequence(image):
            await self.write(address, words)
        await self.axi_write(0, 1)
        await ClockCycles(d.clk50, 5)
        assert d.active.value == 1

    async def write(self, address, words):
        d = self.dut
        d.spi_cs_n.value = 0
        await Timer(100, "ns")
        for byte in frame_write(address, words):
            for bit in range(7, -1, -1):
                d.spi_mosi.value = byte >> bit & 1
                await Timer(80, "ns")
                d.spi_sck.value = 1
                await Timer(80, "ns")
                d.spi_sck.value = 0
        await Timer(100, "ns")
        d.spi_cs_n.value = 1
        await Timer(200, "ns")

    async def axi_write(self, address, value):
        d = self.dut
        await FallingEdge(d.clk50)
        d.awaddr.value, d.wdata.value, d.awvalid.value, d.wvalid.value = address, value, 1, 1
        await RisingEdge(d.clk50)
        await FallingEdge(d.clk50)
        d.awvalid.value, d.wvalid.value = 0, 0
        await ClockCycles(d.clk50, 2)

    async def axi_read(self, address):
        d = self.dut
        await FallingEdge(d.clk50)
        d.araddr.value, d.arvalid.value = address, 1
        await RisingEdge(d.clk50)
        await FallingEdge(d.clk50)
        d.arvalid.value = 0
        while not d.rvalid.value:
            await FallingEdge(d.clk50)
        value = int(d.rdata.value)
        await RisingEdge(d.clk50)
        return value

    async def push(self, *tokens):
        for tag, data in tokens:
            await self.axi_write(TX, tag << 16 | data)

    async def pop(self, count, timeout_us=3000):
        tokens = []
        for _ in range(timeout_us):
            while len(tokens) < count:
                value = await self.axi_read(RX)
                if not value >> 31:
                    break
                tokens.append((value >> 16 & 3, value & 0xFFFF))
            if len(tokens) == count:
                return tokens
            await Timer(1, "us")
        raise AssertionError(f"read {len(tokens)} of {count} tokens: {tokens}")

    async def quiet(self):
        """Nothing extra may be waiting."""
        await Timer(60, "us")
        assert await self.axi_read(RX) == 0
        assert await self.axi_read(STATUS) == 0b101

    # ------------------------------------------------------------ partner UART
    async def uart_send(self, data, baud):
        for byte in data:
            for bit in (0, *(byte >> i & 1 for i in range(8)), 1):
                self.dut.uart_txd.value = bit
                await Timer(round(1e9 / baud), "ns")

    async def uart_receive(self, count, baud):
        out, bit_ns = [], round(1e9 / baud)
        for _ in range(count):
            await FallingEdge(self.dut.uart_rxd)
            await Timer(bit_ns * 3 // 2, "ns")
            value = 0
            for i in range(8):
                value |= int(self.dut.uart_rxd.value) << i
                await Timer(bit_ns, "ns")
            assert self.dut.uart_rxd.value == 1, "bad stop bit"
            out.append(value)
        return out

    # ------------------------------------------------------------ partner SPI controller, 186 kHz like the board
    async def spi(self, data, half_ns=2688):
        d, out = self.dut, []
        d.peer_cs_n.value = 0
        await Timer(half_ns, "ns")
        for byte in data:
            value = 0
            for bit in range(7, -1, -1):
                d.peer_mosi.value = byte >> bit & 1
                await Timer(half_ns, "ns")
                d.peer_sck.value = 1
                value = value << 1 | int(d.peer_miso.value)
                await Timer(half_ns, "ns")
                d.peer_sck.value = 0
            out.append(value)
        await Timer(half_ns, "ns")
        d.peer_cs_n.value = 1
        await Timer(4 * half_ns, "ns")
        return out

    # ------------------------------------------------------------ partner I2C controller
    async def scl(self, level):
        self.dut.iic_scl_low.value = not level
        await Timer(self.quarter, "ns")
        while level and not self.dut.iic_scl.value:
            await Timer(self.quarter, "ns")

    async def sda(self, level):
        self.dut.iic_sda_low.value = not level
        await Timer(self.quarter, "ns")

    async def i2c_start(self):
        await self.sda(1)
        await self.scl(1)
        await self.sda(0)
        await self.scl(0)

    async def i2c_stop(self):
        await self.sda(0)
        await self.scl(1)
        await self.sda(1)
        await Timer(4 * self.quarter, "ns")

    async def i2c_bit(self, level):
        await self.sda(level)
        await self.scl(1)
        await Timer(self.quarter, "ns")
        value = int(self.dut.iic_sda.value)
        await self.scl(0)
        return value

    async def i2c_write(self, byte):
        """Returns True for ACK."""
        for bit in range(7, -1, -1):
            await self.i2c_bit(byte >> bit & 1)
        return not await self.i2c_bit(1)

    async def i2c_read(self, ack):
        value = 0
        for _ in range(8):
            value = value << 1 | await self.i2c_bit(1)
        await self.i2c_bit(not ack)
        return value

    async def memory_write(self, pointer, data):
        await self.i2c_start()
        for byte in (0xA0, pointer, *data):
            assert await self.i2c_write(byte), f"no ACK for {byte:02x}"
        await self.i2c_stop()

    async def memory_read(self, pointer, count):
        await self.i2c_start()
        assert await self.i2c_write(0xA0) and await self.i2c_write(pointer)
        await self.i2c_start()
        assert await self.i2c_write(0xA1)
        out = [await self.i2c_read(ack=i + 1 < count) for i in range(count)]
        await self.i2c_stop()
        return out


@cocotb.test()
@cocotb.parametrize(inside=[True, False])
async def uart(dut, inside):
    """Both directions at once with a 0.6% baud error, then a held-low line and a clean byte after it."""
    b, baud = Bench(dut), 460800
    await b.start(UART, "uart", inside, BAUD=baud)
    sent, reply = [0x00, 0x55, 0xAA, 0xFF, 0x01, 0x80, 0x3C], [0xC3, 0x00, 0xFF, 0x18]
    receive = cocotb.start_soon(b.uart_receive(len(reply), baud))
    await b.push(*((DATA, byte) for byte in reply))
    await b.uart_send(sent, baud * 0.994)
    assert await b.pop(len(sent)) == [(DATA, byte) for byte in sent]
    assert await receive == reply
    dut.control.value = b.control | BREAK
    await Timer(25, "us")
    dut.control.value = b.control
    await Timer(50, "us")
    await b.uart_send([0x5A], baud)
    tokens = await b.pop(2)
    assert tokens[0][0] == ERR and tokens[-1] == (DATA, 0x5A), tokens
    await b.quiet()


@cocotb.test()
@cocotb.parametrize(inside=[True, False])
async def spi_target(dut, inside):
    b = Bench(dut)
    await b.start(CONTROLLER, "spi_target", inside)
    for sent, reply in (([0x81, 0x00, 0xFF, 0x5A], [0x01, 0x7E, 0x80, 0xA5]), ([0x3C], [0x42])):
        await b.push(*((DATA, byte) for byte in reply))
        await Timer(100, "us")
        assert await b.spi(sent) == reply
        tokens = await b.pop(len(sent) + 2)
        assert (tokens[0][0], tokens[0][1] >> 15) == (EVENT, 0) and (tokens[-1][0], tokens[-1][1] >> 15) == (EVENT, 1)
        assert tokens[1:-1] == [(DATA, byte) for byte in sent]
    await b.quiet()


@cocotb.test()
@cocotb.parametrize(inside=[True, False])
async def spi_controller(dut, inside):
    b = Bench(dut)
    await b.start(DEVICE, "w25q_jedec_id", inside)
    for _ in range(2):
        await b.push((EVENT, 0))
        assert await b.pop(2) == [(DATA, 0x00EF), (DATA, 0x4017)]
    await b.quiet()


@cocotb.test()
async def spi_controller_echo(dut):
    b, data = Bench(dut), [0x01, 0x80, 0xFF, 0x3C, 0x00, 0x5A]
    await b.start(DEVICE, "spi_controller", PERIOD=50)
    await b.push((EVENT, 0), *((DATA, byte) for byte in data), (EVENT, 1))
    assert await b.pop(len(data)) == [(DATA, byte) for byte in [0xA5, *data[:-1]]]
    await b.quiet()


@cocotb.test()
@cocotb.parametrize(inside=[True, False], stretch=[0, STRETCH])
async def i2c_controller(dut, inside, stretch):
    """Write with page wrap, repeated-START read, and a NACK from an unused address."""
    b = Bench(dut)
    await b.start(I2C, "i2c_controller", inside, extra=MEMORY | stretch, PERIOD=130)
    start, stop = (EVENT, 0), (EVENT, 0x8000)
    write = lambda *data: [(DATA, byte) for byte in data]
    ack, nack = (DATA, 0), (DATA, 1)
    await b.push(start, *write(0xA0, 0x3E, 0xA6, 0x5C, 0x19), stop)
    assert await b.pop(5) == [ack] * 5
    await b.push(start, *write(0xA0, 0x3E), start, *write(0xA1), (CTRL, 0), (CTRL, 1), stop)
    assert await b.pop(5) == [ack] * 3 + write(0xA6, 0x5C)
    await b.push(start, *write(0xA2), stop, start, *write(0xA0, 0x38), start, *write(0xA1), (CTRL, 1), stop)
    assert await b.pop(5) == [nack] + [ack] * 3 + write(0x19)
    await b.quiet()


@cocotb.test()
@cocotb.parametrize(inside=[True, False], quarter=[2500, 625])
async def i2c_target(dut, inside, quarter):
    """The guarded memory target at 100 and 400 kHz."""
    b = Bench(dut)
    b.quarter = quarter
    await b.start(I2C, "i2c_target_eeprom_guard", inside)
    assert await b.memory_read(0x10, 1) == [0xFF]
    await b.memory_write(0x3E, [0xA6, 0x5C, 0x19, 0xE2])
    assert await b.memory_read(0x3E, 2) == [0xA6, 0x5C]
    assert await b.memory_read(0x38, 2) == [0x19, 0xE2]
    await b.i2c_start()
    assert not await b.i2c_write(0xA2)
    await b.i2c_stop()
    assert await b.memory_read(0x3E, 3) == [0xA6, 0x5C, 0xFF]


@cocotb.test()
async def slow_reader_keeps_every_token(dut):
    """The reason host_stream exists: nobody reads for 40 back-to-back bytes and none are lost."""
    b, baud = Bench(dut), 460800
    await b.start(UART, "uart", BAUD=baud)
    data = [i * 73 & 0xFF for i in range(40)]
    await b.uart_send(data, baud)
    await Timer(50, "us")
    assert await b.axi_read(STATUS) == 40 << 16 | 0b101
    assert await b.pop(40) == [(DATA, byte) for byte in data]
    await b.quiet()
