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


@cocotb.test()
async def test_spi_memory_half32_long(dut):
    """Replay the four original long reads at each starting offset."""
    transfers = [
        (read_request(cmd, addr, 12, dummy=dummy), None)
        for cmd, addr, dummy in [(3, 0, 0), (11, 0xFE, 0xA5),
                                 (3, 0x12347F, 0), (11, 1, 0xFF)]
    ]
    for delay in range(4):
        pins = await start(dut, ui=4, clock=delay == 0)
        await load(pins, "spi_target_flash")
        if delay:
            await ClockCycles(dut.clk, delay)
        await replay(dut, pins, transfers, 32, f"half32_delay{delay}_long")
