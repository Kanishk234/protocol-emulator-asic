import cocotb
from cocotb.triggers import ClockCycles
from cocotb.utils import get_sim_time
from test_spi_flash import start, load, replay, read_request


@cocotb.test()
async def test_spi_781250_hz(dut):
    pins = await start(dut, ui=4)
    await load(pins, "spi_target_flash")
    transfers = [(read_request(cmd, addr, 12, dummy=dummy), None)
                 for cmd, addr, dummy in [(3, 0, 0), (11, 0xFE, 0xA5),
                                         (3, 0x12347F, 0), (11, 1, 0xFF)]]
    initial_cycle = int(get_sim_time(unit="ns")) // 20
    for phase in range(4):
        # Keep CS inactive between captures and shift the phase by one clock
        # relative to the four-clock native SRAM rotation each time.
        current_cycle = int(get_sim_time(unit="ns")) // 20
        await ClockCycles(dut.clk, 128 + (phase - (current_cycle - initial_cycle)) % 4)
        await replay(dut, pins, transfers, 32, f"rate_32_{phase}")
