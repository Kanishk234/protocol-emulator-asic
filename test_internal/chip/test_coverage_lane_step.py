"""Use host STEP to retain instructions and load results in each lane's RIR."""

import cocotb
from cocotb.triggers import ClockCycles

from host.host import slot_addr
from test_chip import DST, HM, OP, S, boot, lane_addr, slot, slot_words
from test_coverage_lane_routine import control


@cocotb.test()
async def halted_lanes_buffer_sram_returns(dut):
    host = await boot(dut)
    for lane in range(2):
        call = slot(SE=1, SV=0, OP=OP["CALL"], IMM=lane, NSE=1, NS=1, DST=DST["none"])
        await host.write(slot_addr(lane, 0, 0), slot_words(call))
        for index in range(1, 12):
            await host.write(slot_addr(lane, index, 0), slot_words(0))
        code = 0x180 + 0x10 * lane
        await host.write(HM["sram"] + lane, [code])
        await host.write(HM["sram"] + code, [
            control("LD", rd=1, ra=0, off=0x20),
            control("LD", rd=2, ra=0, off=0x21),
            control("LD", rd=3, ra=0, off=0x22),
            control("SYS", fn=S.SYS["SETST"], arg=2),
            control("SYS", fn=S.SYS["RET"], arg=0),
        ])
    await host.write(HM["sram"] + 0x20, [0xFFFF, 0, 0xA55A])

    seen_returns = [set(), set()]
    for _ in range(96):
        # The SPI frame length is a multiple of the SRAM rotation. The extra
        # clock shifts successive STEP pulses through all four grant phases.
        await ClockCycles(dut.clk, 1)
        await host.write(HM["step"], [3])
        done = []
        for lane in range(2):
            state, flags, _, rir_status, rir = await host.read(lane_addr(lane, "state"), 5)
            if rir_status & 0x8000:
                seen_returns[lane].add(rir)
            done.append(state == 2 and not (flags & 8))
        if all(done):
            break
    assert all(done), "both routines must return within 96 STEP pulses"
    for lane in range(2):
        assert {0xFFFF, 0, 0xA55A} <= seen_returns[lane]
        assert await host.read(lane_addr(lane, "r1"), 3) == [0xFFFF, 0, 0xA55A]
