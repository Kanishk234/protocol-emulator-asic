"""Host-level co-sim. Test-driven SRAM cursors and flags, actual host/SPI/producer RTL."""
import cocotb
from cocotb.task import bridge, resume
from cocotb.triggers import ClockCycles
from test_host import Host as Pins
from host import Host
from host.rolling_core import Batch, StreamFault, open_uart_ring


@cocotb.test()
async def test_faults(dut):
    pins = await Pins.start(dut)
    for irq in (False, True):
        for case in ('lost', 'before', 'confirmation', 'rearm', 'successor'):
            # F6 keeps valid asserted even after take. Reset before a new independent arm.
            dut.rst_n.value = 0
            await ClockCycles(dut.clk, 5)
            dut.rst_n.value = 1
            dut.hin_all_taken.value = 1
            dut.overrun.value = 0
            dut.late.value = 1   # U0 late alone must not masquerade as capture loss
            await ClockCycles(dut.clk, 5)
            dut.hin_all_taken.value = 0
            await pins.write(0x80a0, [133,117,7])
            await pins.write(0x8095, range(117,128))
            await pins.write(0x8020, range(128,133))
            writes, reads = [], []
            loads = len(pins.events('hin_load'))

            @resume
            async def exchange(frame):
                addr = int.from_bytes(frame[1:3],'big')
                bits = [bit for byte in frame for bit in pins._bits(byte, 8)]
                reply = await pins._xfer(bits, 0)
                if frame[0] == 0x80:
                    writes.append(frame)
                    if case == 'lost':
                        raise OSError("response lost after actual SPI write")
                else:
                    reads.append(addr)
                    if case == 'successor' and addr == 0x8020:
                        dut.overrun.value = 1
                return bytes(int("".join(map(str,reply[i:i+8])),2) for i in range(0,len(reply),8))

            reader = await bridge(lambda:open_uart_ring(Host(exchange), arm_id=7, burst=8, irq_release=irq))()
            first = await bridge(reader.read)()
            assert first == Batch(7,117,tuple(range(117,125)))
            assert not writes
            fused = bridge(reader.release_accepted_and_read)
            if case == 'before':
                dut.overrun.value = 1
            else:
                if case == 'lost':
                    try:
                        await fused(first)
                    except OSError:
                        pass
                    else:
                        raise AssertionError("lost write treated as success")
                else:
                    assert await fused(first) == (False, None)
                assert reader.pending is first
                # Host input producer still occupied. Confirmation absent.
                assert await fused(first) == (False, None)
                assert reader.pending is first
                assert writes == [bytes.fromhex("80 60 01 00 7d")]
                assert int(dut.hin_q.value)==0x1007d
                dut.hin_all_taken.value = 1
                if case == 'rearm':
                    dut.rst_n.value = 0
                    await ClockCycles(dut.clk, 5)
                    dut.rst_n.value = 1
                await pins.write(0x80a1, [125,8 if case=='rearm' else 7])
                if case == 'confirmation':
                    dut.overrun.value = 1
            if case == 'lost':
                assert await fused(first) == (True,Batch(7,125,tuple(range(125,133))))
            else:
                try:
                    await fused(first)
                except StreamFault:
                    pass
                else:
                    raise AssertionError("delivered despite "+case)
                assert reader.pending is (None if case == 'successor' else first)
            assert (4 in reads) == irq
            assert (0x8020 in reads) == (case in ('successor','lost'))
            assert len(pins.events('hin_load'))-loads == len(writes) == int(case!='before')
            assert not pins.events('clr_overrun')
            dut._log.info("HOST_BOUNDARY irq=%s case=%s loads=%d checked",irq,case,len(writes))
