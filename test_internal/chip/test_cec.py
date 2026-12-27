"""programs/hdmi_cec.trw through the chip's pads, against a reference TV written from the HDMI specification.

CEC is slow, so one microsecond is 1 clock here instead of 50. The recording is given to sigrok's CEC decoder in
real time units, which checks the length of every pulse itself.
"""

import pathlib

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, TAGS, Wire, load, sigrok, start, write_vcd
from host.cec import GIVE_VENDOR, VENDOR, explain, quiet, words
from host.cec import Wire as Frames
from protomodels.cec import CecDevice

US = 1


async def plug_in(dut, name, frames, count, respond=None, queue=()):
    p = await start(dut, uio=0xFF)
    await load(p, "hdmi_cec", TICK=US)
    tv = CecDevice(0, US, respond)
    tv.queue += queue
    wire = Wire(p, lambda uo, uout, uoe, bus: ({}, {0: tv.step(bus & 1)}), {"cec": lambda uo, bus: bus & 1})
    for frame in frames:
        await p.push(quiet(5, US), TAGS["CTRL"])
        for word in words(frame):
            await p.push(word)
    seen, decoder = [], Frames()
    while len(seen) < count:
        assert wire.clocks < 300_000 * US, (seen, tv.frames, tv.errors)
        await ClockCycles(dut.clk, 500)                     # a block takes 24,000
        token = await p.pop()
        frame = token and decoder.take(*token)
        if frame:
            seen.append(frame)
    await ClockCycles(dut.clk, 5000 * US)                   # sigrok shows the last frame after 4.1 ms
    flags = await p.read(HM["unit_flags"], 4)
    wire.stop()
    assert flags == [0] * 4 and not tv.errors, (flags, tv.errors)
    write_vcd(name, wire.rec)
    path = pathlib.Path(name)
    path.write_text(path.read_text().replace("$timescale 20 ns", f"$timescale {1000 // US} ns", 1))
    out = sigrok(name, "cec:cec=cec", "cec=frames:warnings")
    if out is not None:
        assert [line.split(": ")[1] for line in out.splitlines()] == [f[0].hex(":") for f in seen], out
    return tv, seen


@cocotb.test()
async def tv_says_who_made_it(dut):
    """We ask, the TV confirms and answers to everyone."""
    lg = bytes([0x0F, VENDOR, 0x00, 0xE0, 0x91])
    tv, seen = await plug_in(dut, "cec_vendor.vcd", [bytes([0x40, GIVE_VENDOR])], 2,
                             lambda frame: [lg] if frame[1:] == bytes([GIVE_VENDOR]) else None)
    assert seen == [(b"\x40\x8c", True, True), (lg, True, True)]
    assert explain(lg) == "I am made by LG"
    assert tv.sent == [(lg, "ok")]


@cocotb.test()
async def tv_presses_a_button(dut):
    """The TV sends us a key of its remote. We confirm it, and nothing that is for another device."""
    tv, seen = await plug_in(dut, "cec_button.vcd", [], 2, queue=[b"\x04\x44\x41", b"\x05"])
    assert seen == [(b"\x04\x44\x41", True, True), (b"\x05", False, True)]
    assert [result for _, result in tv.sent] == ["ok", "nack"]
