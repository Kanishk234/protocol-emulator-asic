"""Opt-in pad-only guarded I2C recovery after reset during address ACK."""
from pathlib import Path
import sys
import cocotb
from cocotb.triggers import ClockCycles, Event, FallingEdge, ReadOnly, RisingEdge, with_timeout

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "test_internal/chip"))
from chiplib import Wire, load, start
from protomodels.i2c_memory import MemoryController


def check_replay(ctrl):
    assert [r["byte"] for r in ctrl.ack_records] == [0xA0, 0xA4, 0x20, 0xA6, 0x5B, 0xA4, 0x20, 0xA5]
    assert [r["acked"] for r in ctrl.ack_records] == [False] + [True] * 7
    for r in ctrl.ack_records:
        assert r["controller_released_on_rise"] and not r.get("changed_while_high")
        assert r["sda_on_rise"] == int(not r["acked"])
    assert [record[1:] for record in ctrl.log if record[0] == "R"] == [(0xA6, True), (0x5B, False)]


def inactive(outputs, enables):
    assert not (enables & 3), (outputs, enables)


@cocotb.test()
async def warm_reset_during_guarded_address_ack(dut):
    p = await start(dut, uio=0xFF)
    await load(p, "i2c_target_eeprom_guard", **{"ADDR": 0x50})
    ctrl = MemoryController(125, 60)
    ctrl.write(0x50, [0x37])
    seen = Event()

    def pads(uo, outputs, enables, bus):
        assert not (enables & 2) and not (enables & outputs & 1)
        ack = ctrl._ack_window
        if ack and ack["byte"] == 0xA0 and wire.uio_ext & 3 == 3 and bus & 3 == 2 and enables & 1:
            seen.set()
        scl, sda = ctrl.step((bus >> 1) & 1, bus & 1)
        return {}, {0: sda, 1: scl}

    wire = Wire(p, pads, {})
    try:
        await with_timeout(seen.wait(), 100, "us")
    finally:
        wire.stop()
    await FallingEdge(dut.clk)
    assert (int(dut.uio_oe.value) & 3) == 1, "ACK ownership vanished before reset"
    dut.uio_in.value = 0xFF
    dut.rst_n.value = 0
    for _ in range(8):
        await RisingEdge(dut.clk)
        await ReadOnly()
        inactive(int(dut.uio_out.value), int(dut.uio_oe.value))
    await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    for _ in range(12):
        await RisingEdge(dut.clk)
        await ReadOnly()
        inactive(int(dut.uio_out.value), int(dut.uio_oe.value))
    assert await p.pop() is None, "stale HOST_OUT token"
    await load(p, "i2c_target_eeprom_guard", **{"ADDR": 0x52})
    ctrl = MemoryController(125, 60)
    ctrl.write(0x50, [0x20])
    ctrl.write(0x52, [0x20, 0xA6, 0x5B])
    ctrl.random_read(0x52, 0x20, 2)
    seen.clear()
    wire = Wire(p, pads, {})
    try:
        for _ in range(300):
            if ctrl.done():
                break
            await ClockCycles(dut.clk, 100)
        assert ctrl.done()
        assert not seen.is_set(), "old address acknowledged after reload"
        check_replay(ctrl)
    finally:
        wire.stop()
    assert await p.pop() is None, "unexpected HOST_OUT token after replay"
    # Detector controls only: not hardware mutations.
    for bad in (lambda: inactive(0, 1),):
        try:
            bad()
        except AssertionError:
            pass
        else:
            raise AssertionError("stale-SDA control escaped")
    original = ctrl.ack_records[0]["acked"]
    ctrl.ack_records[0]["acked"] = True
    try:
        check_replay(ctrl)
    except AssertionError:
        pass
    else:
        raise AssertionError("wrong-address ACK control escaped")
    finally:
        ctrl.ack_records[0]["acked"] = original
    dut._log.info("WARM_I2C_RECOVERY pre_reset=active_address_ACK reset_release=8 halted_release=12 old_address=NACK new_address=ACK data=A6,5B negative_oracle_controls=2")
