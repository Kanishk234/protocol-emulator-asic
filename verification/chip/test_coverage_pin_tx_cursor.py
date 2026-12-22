"""Fill the scheduled cursor range and check that the host token can retire."""

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, S, TAGS, start
from host import load_sequence, port_word
from tripc.compiler import compile_text


@cocotb.test()
async def gap_retries_when_cursor_range_is_full(dut):
    lines = ["program delayed_cursor_range"]
    for unit in range(4):
        lines.extend((
            f"pin U{unit}: txmode=level presc=1",
            f"connect U{unit}.tx <- HOST_IN accept=CTRL",
        ))
    host = await start(dut)
    for address, words in load_sequence(compile_text("\n".join(lines) + "\n")[0], run=False):
        await host.write(address, words)
    await host.write(HM["step"], [1])

    gap = (S.PIN_CMD["GAP"] << 12) | 0xFFF
    ports = [S.FABRIC_CONSUMERS.index(f"U{unit}.tx") for unit in range(4)]
    await host.write(HM["ports"] + ports[0], [0] * 4)
    for unit, port in enumerate(ports):
        name = f"U{unit}.tx"
        await host.write(HM["ports"] + port, [port_word(name, "HOST_IN", accept=1 << TAGS["CTRL"])])
        await host.push(S.PIN_CMD["SYNC"] << 12, TAGS["CTRL"])
        assert (await host.read(HM["host_status"]))[0] & 0x4000
        for _ in range(16):
            await host.write(HM["host_in"] + TAGS["CTRL"], [gap])
            status = (await host.read(HM["host_status"]))[0]
            if not status & 0x4000:
                break
        else:
            raise AssertionError(f"U{unit}'s full cursor range never held HOST_IN busy")

        # At most one maximum GAP needs to elapse, plus the fabric release edge.
        await ClockCycles(dut.clk, 8200)
        assert (await host.read(HM["host_status"]))[0] & 0x4000
        await host.write(HM["ports"] + port, [0])
    assert await host.read(HM["unit_flags"], 4) == [0] * 4
