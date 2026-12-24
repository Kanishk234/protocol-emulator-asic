"""UART and I2C at the same time on the two lanes, each with its own simulated device."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import TAGS, Wire, start
from host import load_sequence
from host.partners import build_together
from protomodels import uart
from protomodels.i2c import I2CTarget

DATA, CTRL, EVENT = (TAGS[name] for name in ("DATA", "CTRL", "EVENT"))
TEXT = b"Two protocols, one chip! " * 2
BAUD = 115200


@cocotb.test()
async def test_uart_and_i2c(dut):
    p = await start(dut, uio=0xFF)
    dut.ui_drv.value = int(dut.ui_drv.value) | 1
    for address, words in load_sequence(build_together(BAUD=BAUD, PERIOD=130)):
        await p.write(address, words)
    rounds = 8
    replies = [i * 37 & 0xFF for i in range(1, 3 * rounds + 1)]
    target = I2CTarget(0x50, read_data=replies)
    sending = iter(uart.encode(TEXT, 50e6 / BAUD))
    level = [1]

    def devices(uo, uout, uoe, bus):
        level[0] = next(sending, 1)
        scl, sda = target.step(bus >> 1 & 1, bus & 1)
        return {0: level[0]}, {1: scl, 0: sda}

    wire = Wire(p, devices, {"rx": lambda uo, bus: level[0], "tx": lambda uo, bus: uo & 1, "scl": lambda uo, bus: bus >> 1 & 1})
    begin, stop = (0, EVENT), (0x8000, EVENT)
    for i in range(rounds):
        for word, tag in [begin, (0xA0, DATA), (i, DATA), (i ^ 0xFF, DATA), stop,
                          begin, (0xA0, DATA), (5, DATA), begin, (0xA1, DATA), (0, CTRL), (0, CTRL), (1, CTRL), stop]:
            await p.push(word, tag)
    for _ in range(600):
        if len(p.outq) >= 9 * rounds:
            break
        await p.poll()
    i2c_end = wire.clocks
    while wire.clocks < (len(TEXT) + 3) * 10 * 50e6 / BAUD:
        await ClockCycles(dut.clk, 500)
    wire.stop()

    expected = [word for i in range(rounds) for word in [0] * 6 + replies[3 * i:3 * i + 3]]
    assert [word for _, word in p.outq] == expected
    assert target.received == [byte for i in range(rounds) for byte in (i, i ^ 0xFF, 5)]
    assert uart.decode(wire.rec["tx"], 50e6 / BAUD) == [(byte ^ 0x20, True) for byte in TEXT]
    assert not any(await p.read(0x0010, 4))
    # Both really overlap: UART edges in both directions between the first and last SCL edges.
    edges = {name: [i for i in range(1, len(s)) if s[i] != s[i - 1]] for name, s in wire.rec.items()}
    first, last = edges["scl"][0], edges["scl"][-1]
    shared = {name: sum(first < i < last for i in edges[name]) for name in ("rx", "tx")}
    dut._log.info("I2C ran from clock %d to %d (ended by %d), UART edges meanwhile %s", first, last, i2c_end, shared)
    assert min(shared.values()) > 100
