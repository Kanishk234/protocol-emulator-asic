"""Exercise the chip enable input while checking the SPI host remains live."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, S, start


@cocotb.test()
async def spi_host_remains_live_when_enable_falls(dut):
    host = await start(dut)
    assert await host.read(HM["id"]) == [S.HOST_ID]
    await FallingEdge(dut.clk)
    dut.ena.value = 0
    await ClockCycles(dut.clk, 4)
    assert await host.read(HM["id"]) == [S.HOST_ID]
    await host.write(HM["sram"] + 0x1FF, [0xB6D3])
    assert await host.read(HM["sram"] + 0x1FF) == [0xB6D3]
