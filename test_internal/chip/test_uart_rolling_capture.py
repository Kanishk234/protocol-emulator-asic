"""RTL smoke: simultaneous UART commits and stock-host SPI reads/releases."""
import cocotb
from cocotb.triggers import ClockCycles
from chiplib import HM, TAGS, Wire, load, start, load_sequence, tripc, ROOT
from protomodels import uart

RING, COMMIT, RELEASE, ARM = (0x8020, 0x80A0, 0x80A1, 0x80A2)
CTRL = HM["host_in"] + TAGS["CTRL"]


def start_wire(p, data):
    wave = uart.encode(data, 24)
    levels = iter(wave)
    return Wire(p, lambda *_: ({0: next(levels, 1)}, None), {}), len(wave)


@cocotb.test()
async def test_rolling_wrap_under_concurrent_reads(dut):
    p = await start(dut, ui=1)
    await load(p, "uart_rolling_capture", PERIOD=24, ARM_ID=123)
    messages = bytes(i * 31 & 0xff for i in range(176))
    wire, n = start_wire(p, messages)
    got = []
    cursor = 0
    try:
        await ClockCycles(dut.clk, 32 * 240)
        while cursor < len(messages):
            committed, released, arm = await p.read(COMMIT, 3)
            assert released == cursor and arm == 123
            assert cursor <= committed <= len(messages)
            assert committed - cursor <= 128
            if committed == cursor:
                await ClockCycles(dut.clk, 2000)
                continue
            first = min(committed - cursor, 128 - (cursor & 127))
            got.extend(await p.read(RING + (cursor & 127), first))
            cursor += first
            assert (await p.read(HM["host_status"], 1))[0] & 0x4000
            await p.write(CTRL, [cursor])
        assert wire.clocks >= n
        assert await p.read(COMMIT, 3) == [176, 176, 123]
        assert await p.read(HM["unit_flags"], 1) == [0]
        assert got == [0x200 | value << 1 for value in messages]
    finally:
        wire.stop()


@cocotb.test()
async def test_full_never_overwrites_and_invalid_release(dut):
    p = await start(dut, ui=1)
    await load(p, "uart_rolling_capture", PERIOD=24, ARM_ID=124)
    messages = bytes(i * 41 & 0xff for i in range(132))
    wire, n = start_wire(p, messages)
    try:
        await ClockCycles(dut.clk, n + 96)
        await p.write(CTRL, [129])  # cannot release unpublished input
        assert await p.read(COMMIT, 3) == [128, 0, 124]
        assert await p.read(HM["unit_flags"], 1) == [1]
        got = await p.read(RING, 128)
        assert got == [0x200 | value << 1 for value in messages[:128]]
        await p.write(CTRL, [1])
        # One pending pin word may be captured only after releasing slot 0.
        assert await p.read(COMMIT, 3) == [129, 1, 124]
        await p.write(CTRL, [0])  # stale backwards release must not move state
        assert await p.read(COMMIT, 3) == [129, 1, 124]
        assert await p.read(RING, 2) == [0x200 | messages[128] << 1, got[1]]
    finally:
        wire.stop()


@cocotb.test()
async def test_cursor_exhaustion_no_wrap_preseeded(dut):
    p = await start(dut, ui=1)
    image, _ = tripc.compile_file(ROOT / "programs/uart_rolling_capture.trw",
                                  {"PERIOD": 24, "ARM_ID": 125})
    image["lanes"]["L0"]["regs"][:2] = [65534, 65534]
    image["sram"][160:162] = [65534, 65534]
    for addr, words in load_sequence(image, True):
        await p.write(addr, words)
    wire, n = start_wire(p, bytes((0xA5, 0x5A, 0x33)))
    try:
        await ClockCycles(dut.clk, n + 96)
        assert await p.read(COMMIT, 3) == [65535, 65534, 125]
        assert await p.read(RING + 126, 2) == [0x34A, 0]
        assert await p.read(HM["unit_flags"], 1) == [1]
        await p.write(CTRL, [65535])
        assert await p.read(COMMIT, 3) == [65535, 65535, 125]
        assert await p.read(RING, 1) == [0]
    finally:
        wire.stop()


@cocotb.test()
async def test_quiet_reset_and_rearm_new_epoch(dut):
    for arm in (126, 127):
        p = await start(dut, ui=1, clock=arm == 126)
        await load(p, "uart_rolling_capture", PERIOD=24, ARM_ID=arm)
        assert await p.read(COMMIT, 3) == [0, 0, arm]
        message = bytes((arm,))
        wire, n = start_wire(p, message)
        try:
            await ClockCycles(dut.clk, n + 96)
            assert await p.read(COMMIT, 3) == [1, 0, arm]
            assert await p.read(RING, 1) == [0x200 | arm << 1]
            await p.write(CTRL, [1])
            assert await p.read(COMMIT, 3) == [1, 1, arm]
        finally:
            wire.stop()
