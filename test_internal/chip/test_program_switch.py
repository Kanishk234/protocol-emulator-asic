"""Switching programs (BUGS #157): a halt keeps a waiting routine, so a load needs a reset or a clear before it."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, ROOT, S, load_sequence, start, tripc
from host.host import clear_sequence

PERIOD = 50                                   # UART at 1 Mbaud
HEXDIGIT = ROOT / "writeup/source/examples/hexdigit.trw"
UART = ROOT / "programs/uart.trw"


async def reset(dut):
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 10)
    dut.rst_n.value = 1
    await ClockCycles(dut.clk, 5)


async def switch(dut, how):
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
    if how == "clear":
        for address, words in clear_sequence():
            await p.write(address, words)
    if how == "reset":
        await reset(dut)
    if how:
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
    assert await switch(dut, "reset") == ([], [(0x55, 1)])


@cocotb.test()
async def clear_before_the_second_load(dut):
    """§14 H2a. Not on v1.1.0."""
    assert await switch(dut, "clear") == ([], [(0x55, 1)])


SPIN = """program spin
routine store:
    ldi r0, 100
    ldi r1, 63
  again:
    st r1, r0, 0
    br again

lane L0:
    states GO BUSY
    slot: when GO do CALL store then BUSY
"""


@cocotb.test()
async def clear_drops_a_store_that_waits(dut):
    """A program that stores without end is halted at 40 different clocks. After the clear, a run of the same lane
    without slots does not touch the SRAM."""
    first = tripc.compile_text(SPIN)[0]
    p = None
    for wait in range(40):
        p = await start(dut, clock=p is None)
        for address, words in load_sequence(first):
            await p.write(address, words)
        await ClockCycles(dut.clk, 100 + wait)
        for address, words in clear_sequence():
            await p.write(address, words)
        await p.write(HM["sram"] + 100, [0x1234])
        for slot in range(12):
            await p.write(HM["slots"] | slot << 4, [0] * 4)
        await p.write(HM["run"], [1])
        await ClockCycles(dut.clk, 50)
        await p.write(HM["run"], [0])
        assert (await p.read(HM["sram"] + 100))[0] == 0x1234, wait


@cocotb.test()
async def host_out_never_drops(dut):
    """BUGS #167: HOST_OUT is blocking even if the host asks for a tap, so two words are read in order."""
    p = await start(dut)
    echo = tripc.compile_text("""program echo
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot: when I0 is DATA do MOV O0 <- I0, deq
""")[0]
    for address, words in load_sequence(echo):
        await p.write(address, words)
    port = HM["ports"] + S.FABRIC_CONSUMERS.index("HOST_OUT")
    await p.write(port, [(await p.read(port))[0] | 2])
    assert (await p.read(port))[0] & 3 == 1
    for word in (0x1111, 0x2222):
        await p.write(HM["host_in"], [word])
        await ClockCycles(dut.clk, 40)
    assert [await p.pop(), await p.pop()] == [(0, 0x1111), (0, 0x2222)]


@cocotb.test()
async def halt_alone_is_not_enough(dut):
    """The old routine wakes up in the new program and sends bytes. Kept so the documented limit stays true."""
    before, _ = await switch(dut, None)
    assert before, "a halted routine no longer survives: update BUGS #157 and the host's guard"
