"""Check every native pad input with pin selection disabled."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from pinlib import PinTb, encode

ROOT = Path(__file__).resolve().parents[2]
INPUTS = [
    'test_internal/pin/test_pin_pad_inputs.py', 'test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v', 'test_internal/pin/Makefile',
    'scripts/ci/promoted_rtl.vlt', 'spec/tripwire.yaml', 'tools/tripwire_spec.py',
] + ['src/' + name for name in [
    'trw_pin_cfg.v', 'trw_pin_io.v', 'trw_pin_tx.v', 'trw_pin_rx.v',
    'trw_pin_bs.v', 'trw_pin_unit.v', 'trw_defs.vh', 'trw_assert.vh',
]]
PATTERNS = [value for bit in range(24) for value in (1 << bit, 0)] + [0xffffff, 0]


def stamp():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
async def test_passive_pad_inputs(dut):
    before = stamp()
    tb = PinTb(dut)
    # Every pin selector is NONE. External inputs must remain observable even
    # when the unit is inactive, without any RX publication or TX consumption.
    await tb.start(encode(), live=False, pads=0)
    observations = []
    for index, value in enumerate(PATTERNS):
        clock = 5 + 6 * index
        for bit in range(24):
            tb.drive(clock, bit, (value >> bit) & 1)
        await tb.until(clock + 4)
        assert int(dut.line.value) == value, (index, 'external line')
        assert int(dut.pads.value) == value, (index, 'settled synchronized inputs')
        observations.append([clock + 4, value])
    assert not tb.loads and not tb.takes
    assert all(not row['late'] and not row['ovr'] for row in tb.log)
    assert stamp() == before, 'Pad test sources changed during simulation'
    result = dict(
        full=bool(int(os.environ['FULL'])), observations=observations,
        source_sha256=before, simulator=cocotb.SIM_NAME,
        simulator_version=cocotb.SIM_VERSION,
        scope='Finite native component input-path checks, all 24 pads, inactive unit and NONE selectors; no chip ownership or protocol timing claim.',
    )
    destination = os.environ.get('TRIPWIRE_PAD_INPUT_RESULT')
    if destination:
        Path(destination).write_text(json.dumps(result, indent=2) + '\n')
