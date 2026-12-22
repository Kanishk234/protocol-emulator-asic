"""Reassert reset after a live pad owner has driven an output."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, ReadOnly


@cocotb.test()
async def test_reset_releases_a_live_owner(dut):
    cocotb.start_soon(Clock(dut.clk,20,unit='ns').start())
    for name in ['own_we','own_waddr','own_wdata','own_raddr','a_out','a_oe','n_out','n_oe','pin_a','pin_n']:
        getattr(dut,name).value=0
    dut.rst_n.value=0
    for _ in range(2):await RisingEdge(dut.clk)
    await FallingEdge(dut.clk)
    dut.rst_n.value=1
    dut.pin_a.value=8
    dut.a_out.value=1
    dut.a_oe.value=1
    dut.own_we.value=1
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.pad_oe.value)&1 and int(dut.pad_out.value)&1
    await FallingEdge(dut.clk)
    dut.own_we.value=0
    dut.rst_n.value=0
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.pad_oe.value)==0 and int(dut.pad_out.value)==0
    assert int(dut.own_q.value)==7
    await FallingEdge(dut.clk)
    dut.rst_n.value=1
    await RisingEdge(dut.clk)
    await ReadOnly()
    assert int(dut.pad_oe.value)==0 and int(dut.own_q.value)==7
