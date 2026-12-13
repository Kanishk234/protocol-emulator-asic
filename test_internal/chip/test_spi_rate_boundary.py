"""Exercise consecutive SPI memory reads across all SRAM rotations."""
import cocotb
from cocotb.triggers import ClockCycles

from chiplib import load, start
from protomodels.spi_flash import read_request
from test_spi_flash import replay


@cocotb.test()
async def test_spi_memory_half32(dut):
    transfers = [(read_request(cmd, 0xFE, 4, dummy=0xA5), None) for cmd in (3, 11)]
    for delay in range(4):
        pins = await start(dut, ui=4, clock=delay == 0)
        await load(pins, "spi_target_flash")
        if delay:
            await ClockCycles(dut.clk, delay)
        await replay(dut, pins, transfers, 32, f"half32_delay{delay}")
