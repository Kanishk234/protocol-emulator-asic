"""Switching programs (BUGS #157): a halt keeps a waiting routine, so a load needs a reset before it."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, ROOT, S, load_sequence, start, tripc

PERIOD = 50                                   # UART at 1 Mbaud
HEXDIGIT = ROOT / "writeup/source/examples/hexdigit.trw"
UART = ROOT / "programs/uart.trw"


async def reset(dut):
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)


async def switch(dut, with_reset):
    """hexdigit answers two bytes that nobody reads, so its routine waits. Then load the UART program."""
    p = await start(dut, ui=1)
    first, _ = tripc.compile_file(HEXDIGIT)
    for address, words in load_sequence(first):
        await p.write(address, words)
    for byte in (0x0A, 0x05):
        await p.write(HM["host_in"], [byte])
        await ClockCycles(dut.clk, 400)
    live = (await p.read(HM["run"]))[0] >> S.HOST_RUN_LIVE_BIT & 1
    assert live, "tools/host relies on this bit to refuse the load"
    if with_reset:
        await reset(dut)
        assert not (await p.read(HM["run"]))[0] >> S.HOST_RUN_LIVE_BIT & 1

    second, _ = tripc.compile_file(UART, {"BAUD": 1000000})
    *setup, run = load_sequence(second)
    for address, words in setup:
        await p.write(address, words)
    frames = []

    async def listen():
        previous = 1
        while True:
            await FallingEdge(dut.clk)
            level = int(dut.uo_out.value) & 1
            if previous and not level:
                await ClockCycles(dut.clk, PERIOD + PERIOD // 2, rising=False)
                bits = []
                for _ in range(9):
                    bits.append(int(dut.uo_out.value) & 1)
                    await ClockCycles(dut.clk, PERIOD, rising=False)
                frames.append((sum(b << i for i, b in enumerate(bits[:8])), bits[8]))
                level = 1
            previous = level

    task = cocotb.start_soon(listen())
    await p.write(*run)
    await ClockCycles(dut.clk, 3000)
    before = list(frames)
    await p.push(0x55)
    await ClockCycles(dut.clk, 1500)
    task.cancel()
    return before, frames


@cocotb.test()
async def reset_before_the_second_load(dut):
    assert await switch(dut, True) == ([], [(0x55, 1)])


@cocotb.test()
async def halt_alone_is_not_enough(dut):
    """The old routine wakes up in the new program and sends bytes. Kept so the documented limit stays true."""
    before, _ = await switch(dut, False)
    assert before, "a halted routine no longer survives: update BUGS #157 and the host's guard"
