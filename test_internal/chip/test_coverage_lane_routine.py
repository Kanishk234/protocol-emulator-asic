"""Exercise routine fetch contention, register writes and SRAM on both lanes."""

import cocotb
from cocotb.triggers import ClockCycles

from host.host import slot_addr
from test_chip import ASRC, BSEL, DST, HM, OP, S, boot, lane_addr, slot, slot_words


def control(name, **fields):
    opcode, layout = S.ROUTINE_CTRL[name]
    return 0x8000 | opcode << 12 | sum(value << layout[field][1] for field, value in fields.items())


@cocotb.test()
async def buffered_routine_words_and_data(dut):
    host = await boot(dut)
    for lane in range(2):
        k = (0xEDCB, 0xA55A)[lane]
        base = 0x100 + 0x20 * lane
        code = 0x40 + 0x20 * lane
        k_offset = 4 * lane
        await host.write(slot_addr(lane, 12, 0), [0] * lane + [k] + [0] * (3 - lane))
        await host.write(lane_addr(lane, "r0"), [base, 0, 0, 0])
        for index, state in enumerate(range(1, 11)):
            urgent = slot(U=1, SE=1, SV=state, OP=OP["MOV"], ASRC=ASRC["zero"],
                          BSEL=BSEL["imm"], IMM=0x88, DST=DST["r3"], NSE=1, NS=state + 1)
            await host.write(slot_addr(lane, 11 - index, 0), slot_words(urgent))
        for state, slot_index, routine in ((0, 0, lane), (12, 1, 2 + lane)):
            call = slot(SE=1, SV=state, OP=OP["CALL"], IMM=routine,
                        NSE=1, NS=1, DST=DST["none"])
            await host.write(slot_addr(lane, slot_index, 0), slot_words(call))
        await host.write(HM["sram"] + lane, [code])
        await host.write(HM["sram"] + 2 + lane, [code + 16])
        await host.write(HM["sram"] + code, [
            control("SYS", fn=S.SYS["GETK"], arg=k_offset + 1),
            control("ST", rd=1, ra=0, off=3),
            control("LD", rd=2, ra=0, off=3),
            control("SYS", fn=S.SYS["GETT"], arg=3),
            control("SYS", fn=S.SYS["SETST"], arg=12),
            control("SYS", fn=S.SYS["RET"], arg=0),
        ])
        await host.write(HM["sram"] + code + 16, [
            control("LDI", rd=1, imm=0),
            control("ST", rd=1, ra=0, off=4),
            control("SYS", fn=S.SYS["SETST"], arg=13),
            control("SYS", fn=S.SYS["RET"], arg=0),
        ])
        await host.write(HM["sram"] + base + 4, [0xFFFF])

    await host.write(HM["run"], [3])
    await ClockCycles(dut.clk, 200)
    await host.write(HM["run"], [0])

    for lane, k in enumerate((0xEDCB, 0xA55A)):
        base = 0x100 + 0x20 * lane
        assert await host.read(lane_addr(lane, "r0"), 3) == [base, 0, k]
        assert await host.read(lane_addr(lane, "state")) == [13]
        assert await host.read(HM["sram"] + base + 3, 2) == [k, 0]
