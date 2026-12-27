"""The HDMI-input and USB wiring of the PYNQ-Z2 adapter, with a simulated PC on each plug."""

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge

from host.cec import Wire, quiet, words
from host.edid import edid
from protomodels.cec import CecDevice
from protomodels.i2c_memory import MemoryController
from protomodels.usb_hid import USBKeyboardHost
from test_partners import Bench
from tripwire_spec import TAGS

MONITOR, USB = 6, 7
TV_PLUG, TV_WIRE = 6, 1 << 6


@cocotb.test()
async def monitor_plug(dut):
    """The PC sees the hot-plug wire rise, reads the first 24 bytes and finds nothing on Pmod B."""
    bench = Bench(dut)
    await bench.start(MONITOR, "edid_monitor")
    assert dut.hdmi_hpd.value == 0
    dut.control.value = bench.control | 1 << 5
    pc = MemoryController(500)
    pc.idle(200)
    pc.random_read(0x50, 0, 24)
    for _ in range(150_000):
        await RisingEdge(dut.clk50)
        if pc.done():
            break
        assert int(dut.pmodb.value) & 0x50 == 0x50, "Pmod B must stay released"
        await FallingEdge(dut.clk50)
        wires = int(dut.ddc.value)
        scl, sda = pc.step(wires >> 1, wires & 1)
        dut.pc_ddc_low.value = (1 - scl) << 1 | (1 - sda)
    assert pc.done() and dut.hdmi_hpd.value == 1
    assert [e[1] for e in pc.log if e[0] == "R"] == edid()[:24]


@cocotb.test()
async def usb_plug(dut):
    """Bus reset, SET_ADDRESS and the device descriptor through the USB pins."""
    await Bench(dut).start(USB, "usb_ls_keyboard")
    pc = USBKeyboardHost()
    pc.reset()
    pc.request(0, [0, 5, 7, 0, 0, 0, 0, 0])
    pc.request(7, [0x80, 6, 0, 1, 0, 0, 18, 0])
    for _ in range(150_000):
        await RisingEdge(dut.clk50)
        if len(pc.results) == 3:
            break
        await FallingEdge(dut.clk50)
        wires = int(dut.usb.value)
        dp, dm, drive = pc.step(wires >> 1, wires & 1)
        dut.pc_usb.value, dut.pc_usb_drive.value = dp << 1 | dm, drive
    assert [r[0] for r in pc.results] == ["reset", "ok", "ok"], pc.results
    assert pc.results[2][1][8:12] == [0x09, 0x12, 0x01, 0x00]


@cocotb.test()
async def tv_plug(dut):
    """TRIPWIRE and a TV at the HDMI output ask each other "are you there?", and both confirm.

    Between the two, short spikes on the wire must change nothing. One microsecond is 1 clock here instead of 50,
    because CEC is slow: this takes 80 ms.
    """
    us = 1
    await (bench := Bench(dut)).start(TV_PLUG, "hdmi_cec", extra=TV_WIRE, TICK=us)
    tv = CecDevice(0, us, lambda frame: [b"\x04"])
    for tag, word in [(TAGS["CTRL"], quiet(3, us))] + [(TAGS["DATA"], w) for w in words(b"\x40")]:
        await bench.axi_write(8, tag << 16 | word)
    fall, spike, spikes = FallingEdge(dut.clk50), False, 0
    for clock in range(100_000 * us):
        await fall
        low = not tv.step(1 if spike else int(dut.cec.value))       # the TV itself does not see the spikes
        spike = bool(tv.frames) and not tv._tx and clock % 500 < 8
        spikes += spike and clock % 500 == 0
        dut.tv_cec_low.value = int(low or spike)
        assert int(dut.ddc.value) == 3 and dut.hdmi_hpd.value == 0
        if tv.sent:
            break
    assert tv.sent == [(b"\x04", "ok")] and tv.frames[0] == (b"\x40", [0])
    assert spikes > 10 and not tv.errors
    tokens, wire = await bench.pop(4), Wire()
    assert [f for f in (wire.take(*token) for token in tokens) if f] == [
        (b"\x40", True, True), (b"\x04", True, True)]
