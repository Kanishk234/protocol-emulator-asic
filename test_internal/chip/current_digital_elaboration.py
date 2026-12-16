"""Check effective chip selectors independently of tests' requested-mode environment."""
import os

import cocotb
from cocotb.triggers import Timer


@cocotb.test()
async def effective_selectors(dut):
    await Timer(1, unit="ns")
    for parameter, expected in (
        ("RX_EXTRA_SLOT_UNIT", "TRW_CI_EXPECT_SLOT"),
        ("RX_EVENT_FENCE_UNIT", "TRW_CI_EXPECT_FENCE"),
    ):
        value = dut.u_chip[parameter].value
        # Both Verilog integer parameters are signed 32-bit.
        observed = int(value) if isinstance(value, int) else value.to_signed()
        assert observed == int(os.environ[expected]), (parameter, observed, os.environ[expected])
