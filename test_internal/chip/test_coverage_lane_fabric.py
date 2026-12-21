"""Drive CTRL token edges through each lane ingress and check tag filtering."""

import cocotb

from host import port_word
from host.host import slot_addr
from test_chip import ASRC, BSEL, CTRL, DATA, DST, HM, OP, S, boot, slot, slot_words


@cocotb.test()
async def each_lane_ingress_preserves_tag(dut):
    host = await boot(dut)
    for index in range(12):
        await host.write(slot_addr(1, index, 0), slot_words(0))
    for lane in range(2):
        for ingress in range(2):
            name = f"L{lane}.I{ingress}"
            port = S.FABRIC_CONSUMERS.index(name)
            out = S.FABRIC_CONSUMERS.index("HOST_OUT")
            source = f"L{lane}.O0"
            accept = 1 << DATA if name == "L1.I0" else 0xF
            forward = slot(OP=OP["MOV"], DST=DST["O0"], ASRC=ASRC[f"I{ingress}"],
                           DQ=1, KT=1, BSEL=BSEL["imm"])
            await host.write(slot_addr(lane, 0, 0), slot_words(forward))
            await host.write(HM["ports"] + port, [port_word(name, "HOST_IN", accept=accept)])
            await host.write(HM["ports"] + out, [port_word("HOST_OUT", source)])
            await host.write(HM["run"], [1 << lane])

            await host.write(HM["host_in"] + CTRL, [0x8000 | port])
            if accept & (1 << CTRL):
                status, data = await host.read(HM["host_status"], 2)
                assert (status >> 15, status & 3, data) == (1, CTRL, 0x8000 | port)
            else:
                assert (await host.read(HM["host_status"]))[0] >> 15 == 0

            await host.write(HM["host_in"] + DATA, [0x1230 | port])
            status, data = await host.read(HM["host_status"], 2)
            assert (status >> 15, status & 3, data) == (1, DATA, 0x1230 | port)
            await host.write(HM["run"], [0])
            await host.write(HM["ports"] + port, [0])
