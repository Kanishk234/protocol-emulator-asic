"""Phase 2 compound status: actual overrun during successor read."""
import cocotb
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles
import pytest

from test_uart_ring_service import (
    ARM_ID, HM, Host, StreamFault, Wire, load_sequence, mixed_image, open_uart_ring,
    start, uart, cycle,
)


@cocotb.test()
async def loss_after_confirmation(dut):
    """Hold the return of the successor read until actual UART overflow."""
    p = await start(dut, ui=129)
    for addr, words in load_sequence(mixed_image()):
        await p.write(addr, words)
    writes, stalled = [], []

    @resume
    async def exchange(frame):
        reply = await p.xfer(frame)
        if frame[0]:
            writes.append(frame)
        if frame[1:3] == bytes.fromhex("8050"):  # second batch starts at 32+48
            stalled.append(True)
            await ClockCycles(dut.clk, 130*240)
        return reply

    from host.age_policy import AgePolicy
    reader = await bridge(lambda: open_uart_ring(
        Host(exchange), arm_id=ARM_ID, burst=48, irq_release=True,
        compound_status=True, age_policy=AgePolicy(48,48000,clock=lambda:cycle()*20)))()
    data = bytes(range(240))
    wave = iter(uart.encode(data, 24))
    wire = Wire(p, lambda *_: ({0: next(wave, 1)}, None),
                {"uart": lambda *_: int(dut.ui_in.value) & 1})
    try:
        await ClockCycles(dut.clk, 18880)
        first = await bridge(reader.read)(min_words=48)
        assert first.words == tuple(512 + 2*i for i in range(48))
        release = bridge(reader.release_accepted_and_read)
        assert await release(first, min_words=48) == (False, None)
        with pytest.raises(StreamFault, match="reported capture loss"):
            await release(first, min_words=48)
        assert reader.pending is None and reader.cursor == 48
        assert len(writes) == len(stalled) == 1
        assert await p.read(0x80a0, 3) == [176, 48, ARM_ID]
        assert await p.read(HM["unit_flags"], 1) == [1]
        assert uart.decode(wire.rec["uart"], 24) == [(x, True) for x in data]
    finally:
        wire.stop()
