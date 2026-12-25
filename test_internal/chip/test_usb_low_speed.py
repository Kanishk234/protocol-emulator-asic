"""programs/usb_ls.trw through the chip's pads: a reference USB host enumerates it.

D- is uio0 and D+ is uio1. The host is tools/protomodels/usb.py, a simulated host with ideal levels.
This covers control endpoint 0 only and is not a claim of USB support (docs/CLAIMS.md).
"""

import random

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from chiplib import load, start
from protomodels.usb import USBLSHost

DM, DP = 0, 1
BIT = 50e6 / 1.5e6
IDLE = 0xFF & ~(1 << DP)                      # J: D- high, D+ low
DEVICE = [0x12, 1, 0x10, 1, 0, 0, 0, 8, 0x34, 0x12, 0x78, 0x56, 0, 1, 0, 0, 0, 1]
CONFIG = [9, 2, 18, 0, 1, 1, 0, 0x80, 50, 9, 4, 0, 0, 0, 0xFF, 0, 0, 0]
TURNAROUND = 7.5                              # USB 2.0 section 7.1.18, in bit times


class Bus:
    """The two wires, with the device's pull-up on D-. Drains HOST_OUT, which the program reports to."""

    def __init__(self, p, bit=BIT):
        self.p, self.host, self.contention = p, USBLSHost(bit), 0
        self.tasks = [cocotb.start_soon(self._wires()), cocotb.start_soon(self._drain())]

    async def _drain(self):
        while True:
            await self.p.pop()

    async def _wires(self):
        d = self.p.d
        while True:
            await RisingEdge(d.clk)
            await ReadOnly()
            out, oe = int(d.uio_out.value), int(d.uio_oe.value)       # int() raises on X or Z
            device = oe >> DM & 1
            assert device == oe >> DP & 1, "D+ and D- enables differ"
            self.contention += self.host.oe and device
            if self.host.oe:
                dp, dm = self.host.drive
            elif device:
                dp, dm = out >> DP & 1, out >> DM & 1
            else:
                dp, dm = 0, 1
            await FallingEdge(d.clk)
            d.uio_in.value = 0xFC | dp << DP | dm << DM
            self.host.step(dp, dm)

    async def finish(self, count, bits):
        """Wait until `count` transfers are done, then check the rules that hold for every run."""
        for _ in range(bits // 20):
            if len(self.host.results) >= count:
                break
            await ClockCycles(self.p.d.clk, int(20 * BIT))
        for task in self.tasks:
            task.cancel()
        delays = self.host.delays
        self.p.d._log.info("USB turnaround: at most %.2f bit times over %d replies", max(delays), len(delays))
        assert self.contention == 0
        assert max(delays) <= TURNAROUND, delays
        return self.host.results


async def attach(dut, program="usb_ls", bit=BIT, ui=0):
    p = await start(dut, ui=ui, uio=IDLE)
    await load(p, program)
    bus = Bus(p, bit)
    await ClockCycles(dut.clk, int(20 * BIT))
    return bus


@cocotb.test()
async def enumerate_like_a_pc(dut):
    """Device descriptor, address, both descriptors again, SET_CONFIGURATION, and silence at the old address."""
    bus = await attach(dut)
    h = bus.host
    h.get_descriptor(0, 64)
    h.set_address(0, 5)
    h.get_descriptor(5, 18)
    h.get_descriptor(5, 9, descriptor_type=2)
    h.get_descriptor(5, 256, descriptor_type=2)
    h.set_configuration(5)
    h.get_descriptor(5, 8)
    h.get_descriptor(0, 18)
    assert await bus.finish(8, 4600) == [
        ("get", 0, DEVICE), ("set", 0, []), ("get", 5, DEVICE), ("get", 5, CONFIG[:9]), ("get", 5, CONFIG),
        ("config", 5, []), ("get", 5, DEVICE[:8]), ("get", 0, None)]


@cocotb.test()
async def address_and_configuration(dut):
    """A short run, also used on the routed netlist."""
    bus = await attach(dut)
    bus.host.set_address(0, 9)
    bus.host.set_configuration(9)
    bus.host.get_descriptor(9, 8)
    assert await bus.finish(3, 1500) == [("set", 0, []), ("config", 9, []), ("get", 9, DEVICE[:8])]


@cocotb.test()
async def bad_crcs_get_no_answer(dut):
    """A bad CRC-5 in a token and a bad CRC-16 in a setup packet are ignored. The retry works."""
    bus = await attach(dut)
    bus.host.bad_token(0)
    bus.host.get_descriptor(0, 8, corrupt_setup_once=True)
    assert await bus.finish(2, 1200) == [("badtok", 0, None), ("get", 0, DEVICE[:8])]
    assert bus.host.log[0] == ("setup", None)


@cocotb.parametrize(ppm=[-15000, 15000])
async def host_clock_error(dut, ppm):
    """Low speed allows a rate error of 1.5 percent."""
    bus = await attach(dut, bit=BIT * (1 + ppm / 1e6))
    bus.host.get_descriptor(0, 8)
    bus.host.set_address(0, 9)
    bus.host.get_descriptor(9, 18)
    assert await bus.finish(3, 1600) == [("get", 0, DEVICE[:8]), ("set", 0, []), ("get", 9, DEVICE)]


@cocotb.test()
async def uart_echo_at_the_same_time(dut):
    """Lane 1 echoes back-to-back UART bytes at 460800 baud while lane 0 is enumerated."""
    bus = await attach(dut, "usb_ls_uart", ui=1)
    period, rng, sent, line = 50e6 / 460800, random.Random(7), [], []

    async def talk():
        due, clocks = 0.0, 0
        while True:
            byte = rng.randrange(256)
            sent.append(byte)
            for level in [0] + [byte >> i & 1 for i in range(8)] + [1]:
                bus.p.set_ui(0, level)
                due += period
                await ClockCycles(dut.clk, round(due) - clocks, rising=False)
                clocks = round(due)

    async def listen():
        while True:
            await FallingEdge(dut.clk)
            line.append(int(dut.uo_out.value) & 1)

    tasks = [cocotb.start_soon(talk()), cocotb.start_soon(listen())]
    bus.host.get_descriptor(0, 8)
    bus.host.set_address(0, 9)
    bus.host.get_descriptor(9, 18)
    results = await bus.finish(3, 1600)
    for task in tasks:
        task.cancel()
    assert results == [("get", 0, DEVICE[:8]), ("set", 0, []), ("get", 9, DEVICE)]

    echoed, i = [], 1
    while i < len(line) - int(10 * period):
        if line[i - 1] and not line[i]:
            frame = [line[int(i + (k + 0.5) * period)] for k in range(10)]
            assert frame[0] == 0 and frame[9] == 1, "UART framing"
            echoed.append(sum(level << k for k, level in enumerate(frame[1:9])))
            i += int(9.6 * period)
        else:
            i += 1
    assert len(echoed) > 40 and echoed == sent[:len(echoed)]
