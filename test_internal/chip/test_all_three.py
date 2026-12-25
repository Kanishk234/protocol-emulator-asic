"""UART, SPI target and I2C target at the same time on one chip, each in both directions.

Three reference devices run on their own clocks. Checked: every byte in both directions, that the three
transfers really overlap, and independent sigrok decodes of the recorded pins.
"""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, TAGS, Wire, hex_bytes, load, sigrok, start, write_vcd
from protomodels import uart
from protomodels.i2c import I2CController
from protomodels.spi import SPIController

DATA, CTRL, EVENT, ERR = (TAGS[n] for n in ("DATA", "CTRL", "EVENT", "ERR"))
CPB = 50_000_000 / 115200
ADDR = 0x50


async def run(dut, i2c_cpb, spi_half, name, spi_gap=3000, i2c_wait=3000):
    uart_in = list(b"three at once")                    # partner -> chip
    uart_out = list(b"TRIPWIRE")                        # chip -> partner
    spi_in = [0x9F, 0x01, 0x80, 0xFF, 0x00, 0x55, 0xAA, 0x3C, 0xC3, 0x7E]
    spi_out = [0x11, 0x22, 0x44, 0x88, 0xF0, 0x0F, 0xA5, 0x5A, 0x01, 0xFE]
    i2c_in = [[0x01, 0x02, 0xA5], [0xFF, 0x00], [0x3C]]
    i2c_value = 0x6B

    p = await start(dut, ui=1 << 2 | 1 << 3, uio=0xFF)
    await load(p, "uart_spi_i2c", run=False, ADDR=ADDR)

    line = uart.encode(uart_in, CPB, idle_bits=6)
    spi = SPIController(half=spi_half, gap=spi_gap, tcss=1500)
    spi.transfer(spi_in)
    i2c = I2CController(clocks_per_bit=i2c_cpb)
    i2c.idle(i2c_wait)
    for data in i2c_in:
        i2c.write(ADDR, data)
        i2c.write(ADDR + 1, [0x77])                     # another device's address: must be ignored
        i2c.idle(2000)
        i2c.read(ADDR, 2)
    t = 0

    def env(uo, uout, uoe, bus):
        nonlocal t
        rx = line[t] if t < len(line) else 1
        t += 1
        sck, mosi, cs = spi.step(bus >> 2 & 1)
        scl, sda = i2c.step(bus >> 1 & 1, bus & 1)
        return {0: mosi, 1: sck, 2: cs, 3: rx}, {0: sda, 1: scl}

    await p.write(HM["run"], [3])
    await p.push(i2c_value, EVENT)
    await p.push(spi_out[0])
    wire = Wire(p, env, {
        "tx": lambda uo, bus: uo & 1, "rx": lambda uo, bus: p.ui >> 3 & 1,
        "sck": lambda uo, bus: spi.sck, "mosi": lambda uo, bus: spi.mosi, "cs": lambda uo, bus: spi.cs,
        "miso": lambda uo, bus: bus >> 2 & 1,
        "scl": lambda uo, bus: bus >> 1 & 1, "sda": lambda uo, bus: bus & 1,
    })

    got = {"uart": [], "spi": [], "cs": [], "i2c": [], "bad": []}
    todo_uart, todo_spi = list(uart_out), spi_out[1:]
    uart_free = 0                                       # when the host may send the next UART byte

    def sort_host_out():
        while p.outq:
            tag, d = p.outq.pop(0)
            if tag == CTRL:
                got["uart"].append(d)
            elif tag == EVENT:
                got["cs"].append(d >> 15)
            elif tag == DATA:
                got["i2c" if d >> 15 else "spi"].append(d & 0xFF)
            else:
                got["bad"].append(d)

    quiet = 0
    while quiet < 40:
        status = await p.poll()
        sort_host_out()
        if status >> 14 & 1:
            sent = len(spi_out) - len(todo_spi)
            # One MISO byte ahead, and only once the transfer has started
            if todo_spi and got["cs"] and sent <= len(got["spi"]) + 1:
                await p.write(HM["host_in"] + DATA, [todo_spi.pop(0)])
            # One UART byte per frame time: a faster host fills HOST_IN and holds back the SPI bytes
            elif todo_uart and t >= uart_free:
                uart_free = t + round(10 * CPB)
                await p.write(HM["host_in"] + CTRL, [todo_uart.pop(0)])
        finished = spi.done() and i2c.done() and t >= len(line) and not todo_uart and not todo_spi
        quiet = quiet + 1 if finished else 0
        assert t < 400_000, ("did not finish", got)
    await ClockCycles(dut.clk, 10)
    wire.stop()
    rec = wire.rec
    write_vcd(name, rec)

    dut._log.info(f"{got} spi results {spi.results}")
    assert not got["bad"], got
    assert got["uart"] == uart_in, got["uart"]
    assert uart.decode(rec["tx"], CPB) == [(b, True) for b in uart_out]
    assert got["spi"] == spi_in and got["cs"][-2:] == [0, 1], got
    assert spi.results == [spi_out], spi.results
    assert got["i2c"] == [b for data in i2c_in for b in data], got["i2c"]
    log = [e for e in i2c.log if e[0] in "WR"]
    want = []
    for data in i2c_in:
        want += [("W", ADDR << 1, True)] + [("W", b, True) for b in data] + [("W", (ADDR + 1) << 1, False)]
        want += [("W", ADDR << 1 | 1, True), ("R", i2c_value, True), ("R", i2c_value, False)]
    assert log == want, log

    def busy(names):
        """First and last clock at which any of the named signals changes."""
        edges = [k for n in names for k in range(1, len(rec[n])) if rec[n][k] != rec[n][k - 1]]
        return min(edges), max(edges)

    spans = {"uart rx": busy(["rx"]), "uart tx": busy(["tx"]), "spi": busy(["sck"]), "i2c": busy(["scl"])}
    overlap = min(e for _, e in spans.values()) - max(s for s, _ in spans.values())
    dut._log.info(f"spans {spans}; all active together for {overlap} clocks")
    assert overlap > 10_000, spans
    flags = await p.read(HM["unit_flags"], 4)
    assert flags == [0] * 4, f"a pin unit lost or delayed something: {flags}"

    out = sigrok(name, "spi:clk=sck:mosi=mosi:miso=miso:cs=cs", "spi=mosi-data")
    if out is not None:
        assert hex_bytes(out, r"spi-\d+: ") == spi_in, out[:300]
        out = sigrok(name, "spi:clk=sck:mosi=mosi:miso=miso:cs=cs", "spi=miso-data")
        assert hex_bytes(out, r"spi-\d+: ") == spi_out, out[:300]
        out = sigrok(name, "i2c:scl=scl:sda=sda", "i2c")
        assert hex_bytes(out, "Data read: ") == [i2c_value] * 2 * len(i2c_in), out[:300]


@cocotb.test()
async def test_all_three_100k(dut):
    """UART 115200, I2C 100 kHz, SPI about 167 kHz."""
    await run(dut, 500, 150, "all_three_100k.vcd")


@cocotb.test()
async def test_all_three_400k(dut):
    """UART 115200, I2C 400 kHz, SPI 200 kHz."""
    await run(dut, 125, 125, "all_three_400k.vcd")


@cocotb.test()
async def test_all_three_shifted_spi(dut):
    """The 400 kHz case with SPI starting later, so other events coincide."""
    await run(dut, 125, 125, "all_three_shift_spi.vcd", spi_gap=4711)


@cocotb.test()
async def test_all_three_shifted_i2c(dut):
    """The 400 kHz case with I2C starting later."""
    await run(dut, 125, 125, "all_three_shift_i2c.vcd", i2c_wait=5381)
