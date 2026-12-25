"""The board driver itself (tools/host/pynq_z2.py and partners.py) on the RTL.

The Xilinx blocks are register-level models written from their product guides. host_stream is the real RTL,
reached over AXI-Lite. `sleep` and `monotonic` follow simulated time.
"""

import random

import cocotb
from cocotb.clock import Clock
from cocotb.simtime import get_sim_time
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles, FallingEdge, Timer

from host import partners, pynq_z2, selftest
from test_partners import Bench


class QuadSpiModel:
    def __init__(self, bench, pins, half_ns, poll_ns=0):
        self.d, self.half, self.poll_ns = bench.dut, half_ns, poll_ns
        self.cs, self.sck, self.mosi, self.miso = (getattr(bench.dut, pin) for pin in pins)
        self.tx, self.rx = [], []

    async def _shift(self, data):
        for byte in data:
            got = 0
            for bit in range(7, -1, -1):
                self.mosi.value = byte >> bit & 1
                await Timer(self.half, "ns")
                self.sck.value = 1
                got = got << 1 | int(self.miso.value)
                await Timer(self.half, "ns")
                self.sck.value = 0
            self.rx.append(got)

    @resume
    async def write(self, offset, value):
        if offset == pynq_z2.DTR:
            self.tx.append(value)
            assert len(self.tx) <= 256
        elif offset == pynq_z2.SSR:
            self.cs.value = value & 1
            await Timer(4 * self.half, "ns")
        elif offset == pynq_z2.CR:
            if value & 0x60:
                self.tx, self.rx = [], []
            if not value & 0x100:
                data, self.tx = self.tx, []                 # the block shifts on its own
                cocotb.start_soon(self._shift(data))
                if self.poll_ns == 0:
                    await Timer(16 * self.half * len(data), "ns")

    @resume
    async def read(self, offset):
        await Timer(max(1, self.poll_ns), "ns")
        return int(not self.rx) if offset == pynq_z2.SR else self.rx.pop(0)


class GpioModel:
    def __init__(self, dut):
        self.dut = dut

    @resume
    async def write(self, offset, value):
        assert offset == 0
        self.dut.control.value = value
        await Timer(200, "ns")

    @resume
    async def read(self, offset):
        await Timer(200, "ns")
        return int(self.dut.core.core_running.value) << 1 | int(self.dut.irq.value)


class StreamRegs:
    def __init__(self, bench):
        self.write, self.read = resume(bench.axi_write), resume(self._read)
        self.bench = bench

    async def _read(self, offset):
        await Timer(400, "ns")
        return await self.bench.axi_read(offset)


class UartModel:
    """UART Lite at the baud its divider really gives: 47.619 MHz / (16 * 26)."""

    BAUD = 47.619e6 / 416

    def __init__(self, bench):
        self.bench, self.rx, self.tx, self.framing = bench, [], [], False
        cocotb.start_soon(self._receive())
        cocotb.start_soon(self._send())

    async def _receive(self):
        while True:
            try:
                self.rx += await self.bench.uart_receive(1, self.BAUD)
            except AssertionError:
                self.framing = True
            assert len(self.rx) <= 16, "partner UART overrun"

    async def _send(self):
        while True:
            await Timer(1, "us")
            while self.tx:
                await self.bench.uart_send([self.tx.pop(0)], self.BAUD)

    def write(self, offset, value):
        if offset == 4:
            self.tx.append(value)
            assert len(self.tx) <= 16
        elif offset == 12:
            self.rx, self.framing = [], False

    @resume
    async def read(self, offset):
        await Timer(2, "us")
        return int(bool(self.rx)) | self.framing << 6 if offset == 8 else self.rx.pop(0)


class IicModel:
    """AXI IIC dynamic mode: 0x100 marks START, 0x200 marks STOP and, after a read address, the byte count."""

    def __init__(self, bench):
        self.bench, self.isr, self.rx, self.fifo, self.busy = bench, 0, [], [], False
        bench.quarter = 2500

    def write(self, offset, value):
        if offset == 0x40:
            self.fifo, self.isr, self.rx = [], 0, []
            self.bench.quarter = 2500
        elif offset == 0x140:
            self.bench.quarter = 625
        elif offset == 0x20:
            self.isr &= ~value
        elif offset == 0x108:
            self.fifo.append(value)
            if value & 0x200:
                self.busy = True
                self._start()

    @resume
    async def _start(self):
        cocotb.start_soon(self._go())

    async def _go(self):
        b, entries, self.fifo = self.bench, self.fifo, []
        reading = False
        for entry in entries:
            if entry & 0x100:
                await b.i2c_start()
                reading = bool(entry & 1)
            elif reading:
                count = entry & 0xFF
                for i in range(count):
                    self.rx.append(await b.i2c_read(ack=i + 1 < count))
                self.isr |= 2
                break
            if not await b.i2c_write(entry & 0xFF):
                self.isr |= 2
                break
        await b.i2c_stop()
        self.busy = False

    @resume
    async def read(self, offset):
        await Timer(18, "us")                               # as slow as Python on the board
        if offset == 0x104:
            return int(self.busy) << 2 | int(not self.rx) << 6 | int(not self.fifo) << 7
        return self.isr if offset == 0x20 else self.rx.pop(0)


async def drive(dut, function, *args, **kwargs):
    """Build a Board on the RTL and run blocking driver code in a thread."""
    bench = Bench(dut)
    cocotb.start_soon(Clock(dut.clk50, 20, unit="ns").start())
    cocotb.start_soon(Clock(dut.clk_peer, 21, unit="ns").start())
    for name, idle in dict(axi_rst_n=0, control=0, spi_cs_n=1, spi_sck=0, spi_mosi=0, uart_txd=1, peer_sck=0,
                           peer_mosi=0, peer_cs_n=1, iic_sda_low=0, iic_scl_low=0, awaddr=0, araddr=0, awvalid=0,
                           wvalid=0, arvalid=0, wdata=0, wired=int(not kwargs.get("inside", True))).items():
        getattr(dut, name).value = idle
    await ClockCycles(dut.clk50, 10)
    dut.axi_rst_n.value = 1
    await FallingEdge(dut.clk50)
    host = QuadSpiModel(bench, ("spi_cs_n", "spi_sck", "spi_mosi", "spi_miso"), 80)
    peer = QuadSpiModel(bench, ("peer_cs_n", "peer_sck", "peer_mosi", "peer_miso"), 2688, 2000)

    @resume
    async def sleep(seconds):
        await Timer(max(1, round(seconds * 1e9)), "ns")

    now = lambda: get_sim_time("ns") * 1e-9
    for module in (pynq_z2, partners):
        module.sleep, module.monotonic = sleep, now
    generator = random.Random(1)
    partners.os = type("Os", (), {"urandom": staticmethod(generator.randbytes)})

    def body():
        board = pynq_z2.Board(host, GpioModel(dut), StreamRegs(bench))
        board.spi = pynq_z2.QuadSpi(peer)
        board.uart, board.i2c = uart, partners.I2cController(IicModel(bench))
        dut._log.info(function(board, *args, **kwargs))
    uart = partners.Uart(UartModel(bench))
    await bridge(body)()


@cocotb.test()
async def driver_uart(dut):
    await drive(dut, partners.uart, blocks=2)


@cocotb.test()
async def driver_spi_target(dut):
    await drive(dut, partners.spi_target, rounds=1)


@cocotb.test()
async def driver_spi_controller(dut):
    await drive(dut, partners.spi_controller)


@cocotb.test()
async def driver_i2c_controller(dut):
    partners.range = lambda *a: range(0, 32, 32) if a == (0, 256, 32) else range(*a)
    await drive(dut, partners.i2c_controller, stretch=True, period=130)


@cocotb.test()
@cocotb.parametrize(fast=[True, False])
async def driver_i2c_target(dut, fast):
    partners.range = lambda *a: range(0, 64, 32) if a == (0, 256, 32) else range(*a)
    await drive(dut, partners.i2c_target, fast=fast)


@cocotb.test()
@cocotb.parametrize(inside=[True, False])
async def driver_together(dut, inside):
    await drive(dut, partners.together, inside=inside, rounds=3)


@cocotb.test()
async def driver_three_at_once(dut):
    await drive(dut, partners.three_at_once, rounds=2)


@cocotb.test()
async def driver_selftest(dut):
    """The no-partner checks. The pads are pulled up, so uio0 reads back what the chip drives."""
    def tests(board):
        board.connect()
        return [selftest.uart(board, b"\x00\x55\xaa\xff"), selftest.spi(board, b"\x01\x80\x3c"),
                selftest.i2c(board, period=500)]
    await drive(dut, tests)
