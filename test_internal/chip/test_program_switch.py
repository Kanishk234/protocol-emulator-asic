"""Switching programs (BUGS #157): a halt keeps a waiting routine, so a load needs a reset before it."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, ROOT, S, load_sequence, start, tripc
from host.host import Host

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


OLD = ("program old\npin U3: pin_a=uo0 txmode=level idle=0\nown uo0 U3\n"
       "lane L0:\n    slot: when I0 is DATA do MOV r0 <- I0, deq\n")


def host(p, transfers=None):
    """tools/host over the pins of the chip. After `transfers` transfers the cable comes loose."""
    left = [transfers]

    def exchange(data):
        if left[0] is not None:
            if not left[0]:
                raise ConnectionError
            left[0] -= 1
        return cocotb.task.resume(p.xfer)(data)
    return Host(exchange)


async def spi_after(p, dut, load_first, mode=0, transfers=None):
    """Load the old program as `load_first` says, then the SPI controller. Its answers to two bytes, with MISO at 1010 0101."""
    if load_first is not None:
        try:
            await cocotb.task.bridge(host(p, transfers).load)(tripc.compile_text(OLD)[0], load_first)
        except ConnectionError:
            pass
        else:
            assert transfers is None
    text = (ROOT / "programs/spi_controller.trw").read_text()
    if mode == 3:
        for a, b in (("txmode=clkgen period=PERIOD idle=0", "txmode=clkgen period=PERIOD idle=1"), ("tx_preload=true", "tx_preload=false")):
            assert a in text
            text = text.replace(a, b)
    await cocotb.task.bridge(host(p).load)(tripc.compile_text(text)[0])

    async def device():
        first, then = (1, 0) if mode == 0 else (0, 1)                       # mode 3: the data changes when the clock falls
        for i in reversed(range(8)):
            if mode == 0:
                p.set_ui(0, 0xA5 >> i & 1)
            while int(dut.uo_out.value) & 1 != first:
                await FallingEdge(dut.clk)
            if mode == 3:
                p.set_ui(0, 0xA5 >> i & 1)
            while int(dut.uo_out.value) & 1 != then:
                await FallingEdge(dut.clk)

    answers = []
    for _ in range(2):
        task = cocotb.start_soon(device())
        await p.write(HM["host_in"], [0x3C])
        await ClockCycles(dut.clk, 400)
        task.cancel()
        answers.append(await p.pop())
    return answers


@cocotb.test()
async def load_after_a_load_without_a_run(dut):
    """The chip does not count as started, but the old settings are there. The second write of the settings helps here too."""
    assert await spi_after(await start(dut), dut, False) == [(0, 0xA5)] * 2


@cocotb.test()
async def spi_mode_3_after_a_reset(dut):
    """BUGS #207: the clock pad rises to its idle level when its unit gets it. The receiver must not count this as a bit."""
    assert await spi_after(await start(dut), dut, None, mode=3) == [(0, 0xA5)] * 2


@cocotb.test()
async def a_program_without_lanes_works(dut):
    """BUGS #208: the host sends words to a pin unit directly."""
    p = await start(dut)
    image = tripc.compile_text("program wires\npin U0: pin_a=uo0 txmode=shift nbits=8 period=16.0\nown uo0 U0\nconnect U0.tx <- HOST_IN\n")[0]
    h = host(p)
    await cocotb.task.bridge(h.load)(image)
    for _ in range(4):
        assert await cocotb.task.bridge(h.push)(0x55)
        await ClockCycles(dut.clk, 200)
