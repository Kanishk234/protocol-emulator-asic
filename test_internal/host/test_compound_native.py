"""Real SPI v1 compound reads, unchanged registers, live status and SRAM grants."""
import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, RisingEdge

from test_host import Host, NU


@cocotb.test()
async def test_compound_word_mapping_and_side_effects(dut):
    host = await Host.start(dut)
    sram_grants = []

    async def monitor():
        while True:
            await RisingEdge(dut.clk)
            if int(dut.mem_en.value):
                sram_grants.append((int(dut.mem_addr.value), int(dut.mem_we.value)))

    task = cocotb.start_soon(monitor())
    try:
        await host.write(0x80a0, [0x1234, 0xabcd, 7, 0x7654, 0x4321, 0x6767])
        await host.write(0x81fc, [0x1111, 0x2222, 0x3333, 0x4444])
        await host.write(0x8000, [0x5555])
        dut.late.value = 1
        dut.overrun.value = 1 << (NU - 1)
        dut.hout_avail.value = 1
        dut.hout_head.value = 0x155aa
        status = 0xb040 | (1 << (NU - 1))
        before = len(host.ev)
        sram_grants.clear()
        assert await host.read(0x90a0, 4) == [0x1234, 0xabcd, 7, status]
        assert all(not write for _, write in sram_grants)
        assert [addr for addr, _ in sram_grants] == [160, 161, 162, 164, 165]
        assert not host.events("hout_take")
        assert len(host.ev) == before

        assert await host.read(0x91fc, 5) == [0x1111, 0x2222, 0x3333, status, 0]
        assert await host.read(0x80a0, 4) == [0x1234, 0xabcd, 7, 0x7654]
        assert await host.read(0x81fc, 4) == [0x1111, 0x2222, 0x3333, 0x4444]
        assert await host.read(0x8000, 1) == [0x5555]
        assert await host.read(0x0010) == [2]
        assert await host.read(0x0010 + NU - 1) == [1]
        assert await host.read(0x6004) == [0xc001]

        before = len(host.ev)
        sram_grants.clear()
        await host.write(0x90a0, [0xffff] * 4)
        assert not sram_grants and len(host.ev) == before
        assert await host.read(0x80a0, 4) == [0x1234, 0xabcd, 7, 0x7654]
        assert await host.read(0x90a3) == [status]
    finally:
        task.cancel()


@cocotb.test()
async def test_compound_samples_live_footer_after_metadata(dut):
    host = await Host.start(dut)
    await host.write(0x80a0, [32, 16, 7])
    dut.hin_all_taken.value = 0
    await host.write(0x6001, [17])
    assert not ((await host.read(0x6004))[0] & 0x4000)

    async def transition():
        # Wait until the third SRAM word has been loaded for this SPI
        # transaction. This is before the distinct fourth-word observation.
        while True:
            await RisingEdge(dut.clk)
            if int(dut.u_host.rd_ack.value) and int(dut.u_host.ra.value) == 0x90a2:
                await FallingEdge(dut.clk)
                dut.overrun.value = 1
                dut.hin_all_taken.value = 1
                return

    edge = cocotb.start_soon(transition())
    assert await host.read(0x90a0, 4) == [32, 16, 7, 0xb001]
    await edge
    assert await host.read(0x0010) == [1]
    assert (await host.read(0x6004))[0] & 0x4000
    # A fresh next burst must sample the changed status again.
    dut.late.value = 1
    assert await host.read(0x90a0, 4) == [32, 16, 7, 0xb041]
