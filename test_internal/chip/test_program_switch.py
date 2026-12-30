"""Switching programs (BUGS #157): a halt keeps a waiting routine, so a load needs a reset or a clear before it."""

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge

from chiplib import HM, ROOT, S, load_sequence, start, tripc
from host.host import Host, clear_sequence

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


HDLC_IN = """pin U0: pin_a=uo0 pin_s=ui0 txmode=bitsync rxmode=bitsync period=50 sampleofs=0.5 sjw=12 idle=1 idle_bits=8 \
order=lsb nbits=8 rx_nbits=8 stuff_n=5 stuff_lvl=1 delim=flag
own uo0 U0
"""


@cocotb.test()
async def waiting_word_does_not_reach_the_next_program(dut):
    """BUGS #200: nobody reads, so U0 holds one word and a second one waits in its engine. After the clear the host
    writes the ports before the pin settings. The next program must not get the word that waited."""
    p = await start(dut, ui=1)
    old = tripc.compile_text("program old\n" + HDLC_IN + "connect HOST_OUT <- U0.rx\n"
                             "lane L0:\n    slot: when I0 is DATA do MOV r0 <- I0, deq\n")[0]
    new = tripc.compile_text("program new\n" + HDLC_IN + "connect L0.I0 <- U0.rx\nconnect HOST_OUT <- L0.O0\n"
                             "lane L0:\n    slot: when I0 is DATA do MOV O0 <- I0, deq\n")[0]

    async def receive():
        await ClockCycles(dut.clk, 700)
        for byte in (0x7E, 0x11, 0x22, 0x33, 0x44):
            for i in range(8):
                p.set_ui(0, byte >> i & 1)
                await ClockCycles(dut.clk, 50)
        p.set_ui(0, 1)

    for address, words in load_sequence(old):
        await p.write(address, words)
    await receive()
    assert (await p.read(HM["unit_flags"]))[0] & 1, "OVERRUN: two words were kept and the third was lost"
    writes = load_sequence(new)
    writes.sort(key=lambda write: write[0] != HM["ports"])                  # the ports first
    for address, words in clear_sequence() + writes:
        await p.write(address, words)
    await ClockCycles(dut.clk, 500)
    assert await p.pop() is None
    await receive()
    assert await p.pop() == (0, 0x11)


async def one_spi_byte(p, dut, before):
    """Load `before`, clear, load the SPI controller. Its answer to one byte, with MISO at 1010 0101."""
    for address, words in load_sequence(before):
        await p.write(address, words)
    await ClockCycles(dut.clk, 100)
    for address, words in clear_sequence() + load_sequence(tripc.compile_file(ROOT / "programs/spi_controller.trw")[0]):
        await p.write(address, words)

    async def device():
        for i in reversed(range(8)):
            p.set_ui(0, 0xA5 >> i & 1)
            while not int(dut.uo_out.value) & 1:
                await FallingEdge(dut.clk)
            while int(dut.uo_out.value) & 1:
                await FallingEdge(dut.clk)

    task = cocotb.start_soon(device())
    await p.write(HM["host_in"], [0x3C])
    await ClockCycles(dut.clk, 400)
    task.cancel()
    return await p.pop()


@cocotb.test()
async def pads_of_the_old_program_are_not_received(dut):
    """BUGS #203: the old program holds uo0 low with U3. While the SPI controller is loaded, U3 gets IDLE = 1 before its
    new pin, so uo0 rises once. U2 already listens to uo0 as its clock. It must not count this as a bit."""
    p = await start(dut)
    old = tripc.compile_text("program old\npin U3: pin_a=uo0 txmode=level idle=0\nown uo0 U3\n"
                             "lane L0:\n    slot: when I0 is DATA do MOV r0 <- I0, deq\n")[0]
    assert await one_spi_byte(p, dut, old) == (0, 0xA5)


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
    """BUGS #206: the chip does not count as started, but the old settings are there."""
    assert await spi_after(await start(dut), dut, False) == [(0, 0xA5)] * 2


WHOLE = len(clear_sequence()) + 1 + len(load_sequence(tripc.compile_text(OLD)[0]))


@cocotb.test()
@cocotb.parametrize(transfers=[1, 3, WHOLE // 2, WHOLE - 1])
async def load_after_a_load_that_was_broken_off(dut, transfers):
    """BUGS #206: the cable comes loose in the first load."""
    assert await spi_after(await start(dut), dut, True, transfers=transfers) == [(0, 0xA5)] * 2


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
