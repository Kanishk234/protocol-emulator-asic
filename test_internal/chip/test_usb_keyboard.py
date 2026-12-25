"""programs/usb_ls_keyboard.trw through the chip's pads: a simulated PC enumerates it and reads key presses.

The PC is tools/protomodels/usb_hid.py: ideal levels, with bus resets and keep-alives. Endpoint 0 and endpoint 1
only, and not a claim of USB support (docs/CLAIMS.md).
"""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from chiplib import load, start
from protomodels.usb_hid import USBKeyboardHost

DM, DP = 0, 1
BIT = 50e6 / 1.5e6
IDLE = 0xFF & ~(1 << DP)
TURNAROUND = 7.5                              # USB 2.0 section 7.1.18, in bit times
DEVICE = [0x12, 1, 0x10, 1, 0, 0, 0, 8, 0x09, 0x12, 0x01, 0x00, 0, 1, 0, 0, 0, 1]
CONFIG = [9, 2, 34, 0, 1, 1, 0, 0xC0, 50, 9, 4, 0, 0, 1, 3, 1, 1, 0, 9, 0x21, 0x10, 1, 0, 1, 0x22, 45, 0,
          7, 5, 0x81, 3, 8, 0, 10]
HID_REPORT = [0x05, 0x01, 0x09, 0x06, 0xA1, 0x01, 0x05, 0x07, 0x19, 0xE0, 0x29, 0xE7, 0x15, 0x00, 0x25, 0x01,
              0x75, 0x01, 0x95, 0x08, 0x81, 0x02, 0x95, 0x01, 0x75, 0x08, 0x81, 0x01, 0x95, 0x06, 0x75, 0x08,
              0x15, 0x00, 0x25, 0x65, 0x05, 0x07, 0x19, 0x00, 0x29, 0x65, 0x81, 0x00, 0xC0]


def get(kind, length, index=0, recipient=0x80, lang=0):
    return [recipient, 6, index, kind, lang & 0xFF, lang >> 8, length & 0xFF, length >> 8]


def report(value):
    return [value >> 8, 0, value & 0xFF, 0, 0, 0, 0, 0]


class Bus:
    """The two wires, with the pull-up on D-."""

    def __init__(self, p, bit):
        self.p, self.host, self.contention = p, USBKeyboardHost(bit), 0
        self.task = cocotb.start_soon(self._wires())

    async def _wires(self):
        d = self.p.d
        while True:
            await RisingEdge(d.clk)
            await ReadOnly()
            out, oe = int(d.uio_out.value), int(d.uio_oe.value)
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

    async def results(self, count, bits):
        for _ in range(bits // 20):
            if len(self.host.results) >= count:
                break
            await ClockCycles(self.p.d.clk, int(20 * BIT))
        assert len(self.host.results) >= count, self.host.results
        return self.host.results

    def check_wires(self):
        self.task.cancel()
        delays = self.host.delays
        self.p.d._log.info("USB turnaround: at most %.2f bit times over %d replies", max(delays), len(delays))
        assert self.contention == 0, "both ends drove the bus"
        assert max(delays) <= TURNAROUND, max(delays)


async def attach(dut, bit=BIT):
    p = await start(dut, uio=IDLE)
    await load(p, "usb_ls_keyboard")
    bus = Bus(p, bit)
    await ClockCycles(dut.clk, int(20 * BIT))
    return bus


def enumerate_pc(h, address):
    """The order a PC uses: reset, a first look, reset, address, all descriptors, odd questions, configure."""
    want = []

    def ask(addr, setup, result):
        h.request(addr, setup)
        want.append(result)

    h.reset()
    want.append(("reset",))
    ask(0, get(1, 64), ("ok", DEVICE))
    h.reset()
    want.append(("reset",))
    ask(0, [0, 5, address, 0, 0, 0, 0, 0], ("ok", []))
    ask(address, get(1, 18), ("ok", DEVICE))
    ask(address, get(2, 9), ("ok", CONFIG[:9]))
    ask(address, get(2, 255), ("ok", CONFIG))
    ask(address, get(3, 255, lang=0), ("stall",))                          # string languages
    ask(address, get(6, 10), ("stall",))                                   # device qualifier
    ask(address, [0x80, 0, 0, 0, 0, 0, 2, 0], ("stall",))                  # GET_STATUS
    ask(address, [0, 9, 1, 0, 0, 0, 0, 0], ("ok", []))                     # SET_CONFIGURATION
    ask(address, [0x21, 0x0A, 0, 0, 0, 0, 0, 0], ("ok", []))               # SET_IDLE
    ask(address, get(0x22, 45 + 64, recipient=0x81), ("ok", HID_REPORT))
    return want


@cocotb.test()
async def pc_reads_typed_keys(dut):
    """Enumerate, then type Shift+H, i. One report is not acknowledged, so the same one must come again."""
    bus = await attach(dut)
    h, addr = bus.host, 23
    want = enumerate_pc(h, addr)
    got = await bus.results(len(want), 16000)
    assert got == want, got
    h.poll(addr)
    want.append(("nak",))
    await bus.results(len(want), 1000)
    for i, value in enumerate([0x020B, 0x0000, 0x000C, 0x0000]):
        await bus.p.push(value)
        if i == 2:
            h.poll(addr, drop_ack=True)
            want.append(("report", report(value)))
        h.poll(addr)
        want.append(("report", report(value)))
        h.poll(addr)
        want.append(("nak",))
        got = await bus.results(len(want), 2000)
        assert got == want, got[-4:]
    h.poll(addr + 1)                                                       # another device: silence
    h.poll(addr, endp=2)                                                   # no such endpoint: silence
    want += [("none",), ("none",)]
    assert await bus.results(len(want), 1000) == want
    bus.check_wires()


@cocotb.test()
async def replug_starts_again(dut):
    """A long bus reset after use: the old address is silent, address 0 answers, and typing works again."""
    bus = await attach(dut)
    h = bus.host
    h.request(0, [0, 5, 9, 0, 0, 0, 0, 0])
    h.request(9, [0, 9, 1, 0, 0, 0, 0, 0])
    await bus.results(2, 2000)
    await bus.p.push(0x0004)
    h.poll(9)
    h.reset(ms=1.0)
    h.request(9, get(1, 8))
    h.request(0, get(1, 8))
    h.request(0, [0, 5, 77, 0, 0, 0, 0, 0])
    h.request(77, [0, 9, 1, 0, 0, 0, 0, 0])
    want = [("ok", []), ("ok", []), ("report", report(4)), ("reset",), ("none", "setup"), ("ok", DEVICE[:8]),
            ("ok", []), ("ok", [])]
    got = await bus.results(len(want), 8000)
    assert got == want, got
    await bus.p.push(0x0005)
    h.poll(77)
    want.append(("report", report(5)))
    assert await bus.results(len(want), 1000) == want
    bus.check_wires()


@cocotb.parametrize(ppm=[-15000, 15000])
async def pc_clock_error(dut, ppm):
    """The low-speed limit: a rate error of 1.5 percent."""
    bus = await attach(dut, BIT * (1 + ppm / 1e6))
    want = enumerate_pc(bus.host, 5)
    got = await bus.results(len(want), 16000)
    assert got == want, got
    bus.check_wires()
