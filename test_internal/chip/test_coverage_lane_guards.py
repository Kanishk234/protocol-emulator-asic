"""Exercise guarded reflex flags, CALL exclusion and a blocking output."""

import cocotb

from host import port_word
from host.host import slot_addr
from test_chip import ASRC, BSEL, DATA, DST, HM, OP, S, boot, lane_addr, slot, slot_words
from test_coverage_lane_routine import control


@cocotb.test()
async def guards_observe_busy_flag_and_output_ownership(dut):
    host = await boot(dut)
    for lane in range(2):
        slots = {
            0: slot(SE=1, SV=0, OP=OP["CALL"], IMM=lane, NSE=1, NS=1, DST=DST["none"]),
            1: slot(U=1, SE=1, SV=1, FM=8, FV=8, OP=OP["MOV"], ASRC=ASRC["zero"],
                    DFE=1, DF=2, DST=DST["r1"], NSE=1, NS=2),
            2: slot(U=1, SE=1, SV=2, FM=4, FV=4, OP=OP["MOV"], ASRC=ASRC["r0"],
                    DFE=1, DF=2, DST=DST["r1"], NSE=1, NS=3),
        }
        for index in (4, 6, 10):
            slots[index] = slot(SE=1, SV=15, OP=OP["CALL"], IMM=lane, DST=DST["none"])
        if lane == 1:
            slots[3] = slot(SE=1, SV=3, OP=OP["MOVB"], ASRC=ASRC["zero"], BSEL=BSEL["imm"],
                            IMM=0x35, DST=DST["O0"], NSE=1, NS=4)
            slots[11] = slot(SE=1, SV=4, OP=OP["MOVB"], ASRC=ASRC["zero"], BSEL=BSEL["imm"],
                             IMM=0x76, DST=DST["O0"], NSE=1, NS=5)
        for index in range(12):
            await host.write(slot_addr(lane, index, 0), slot_words(slots.get(index, 0)))
        await host.write(lane_addr(lane, "r0"), [1])
        code = 0x180 + 0x10 * lane
        await host.write(HM["sram"] + lane, [code])
        await host.write(HM["sram"] + code - 1, [
            control("SYS", fn=S.SYS["RET"], arg=0),
            control("BR", cond=S.BR_COND["always"], off=0x1FE),
        ])

    output = S.FABRIC_CONSUMERS.index("HOST_OUT")
    await host.write(HM["ports"] + output, [port_word("HOST_OUT", "L1.O0")])
    await host.write(HM["run"], [3])
    assert await host.read(lane_addr(1, "state")) == [4]
    for expected in (0x35, 0x76):
        status, payload = await host.read(HM["host_status"], 2)
        assert (status >> 15, status & 3, payload) == (1, DATA, expected)
    await host.write(HM["run"], [0])

    for lane, state in enumerate((3, 5)):
        assert await host.read(lane_addr(lane, "state"), 2) == [state, 0]
        assert await host.read(lane_addr(lane, "r1")) == [1]
    assert (await host.read(HM["host_status"]))[0] >> 15 == 0
