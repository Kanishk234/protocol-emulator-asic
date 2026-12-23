"""Load firmware over host SPI and check the protocol at the RTL ports."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import Wire, load, start
from protomodels import uart


@cocotb.test()
async def test_max7219_register_latch(dut):
    host = await start(dut)
    await load(host, "max7219_display")
    wire = Wire(host, lambda *_: ({}, None), {
        "sck": lambda uo, bus: uo & 1,
        "din": lambda uo, bus: (uo >> 1) & 1,
        "load": lambda uo, bus: (uo >> 2) & 1,
    })
    commands = [0x090F, 0x0C01, 0x0107]
    for word in commands:
        await host.push(word)
    await ClockCycles(dut.clk, 2000)
    wire.stop()

    words, bits = [], []
    previous_sck, previous_load = 0, 1
    for sck, din, latch in zip(wire.rec["sck"], wire.rec["din"], wire.rec["load"]):
        if sck and not previous_sck:
            assert not latch
            bits.append(din)
        if latch and not previous_load:
            assert len(bits) == 16 and not sck
            words.append(int("".join(map(str, bits)), 2))
            bits.clear()
        previous_sck, previous_load = sck, latch
    assert words == commands
    assert not bits


@cocotb.test()
async def test_midi_note_commands(dut):
    host = await start(dut)
    await load(host, "midi_note_tx", CHANNEL=16)
    wire = Wire(host, lambda *_: ({}, None), {"tx": lambda uo, bus: uo & 1})
    await host.push((99 << 7) | 60)
    await host.push((1 << 15) | (64 << 7) | 60)
    await ClockCycles(dut.clk, 110_000)
    wire.stop()
    assert uart.decode(wire.rec["tx"], 1600) == [
        (value, True) for value in (0x9F, 60, 99, 0x8F, 60, 64)
    ]
