"""Exercise stored configuration bits and cached predicates through native writes.

No protocol waveform claim: the unit stays inactive while configuration changes.
Expected masks/arithmetic come from the generated hardware contract.
"""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, ReadOnly
from pinlib import PinTb, encode, S, WORDS

ROOT = Path(__file__).resolve().parents[2]
FULL = bool(int(os.environ.get('FULL', '0')))
INPUTS = ['test_internal/pin/test_pin_config_boundaries.py', 'test_internal/pin/pinlib.py',
          'test_internal/pin/tb_pin.v', 'test_internal/pin/Makefile',
          'scripts/ci/promoted_rtl.vlt', 'spec/tripwire.yaml', 'tools/tripwire_spec.py',
          'src/trw_pin_cfg.v', 'src/trw_pin_io.v', 'src/trw_pin_tx.v', 'src/trw_pin_rx.v',
          'src/trw_pin_bs.v', 'src/trw_pin_unit.v', 'src/trw_defs.vh', 'src/trw_assert.vh']


def source_stamp():
    return {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


def storage_mask():
    optional = {name for fields, _ in S.PIN_FEATURES.values() for name in fields}
    mask = 0
    for name, (bit, width, _) in S.PIN_CFG_FIELDS.items():
        if FULL or name not in optional:
            mask |= ((1 << width) - 1) << bit
    return mask


@cocotb.test()
async def test_configuration_storage_and_cached_boundaries(dut):
    before = source_stamp()
    tb = PinTb(dut)
    words = encode()
    mask = storage_mask()
    await tb.start(words, live=False)
    expected = sum(w << (16*i) for i, w in enumerate(words)) & mask
    assert int(dut.cfg.value) == expected
    seen_rise = seen_fall = 0
    checks = writes = 0

    async def write(word, value):
        nonlocal expected, seen_rise, seen_fall, checks, writes
        previous = expected
        await FallingEdge(dut.clk)
        dut.we.value = 1
        dut.waddr.value = word
        dut.wdata.value = value
        await RisingEdge(dut.clk)
        await ReadOnly()
        if word < WORDS:
            word_mask = 0xffff << (16*word)
            expected = (expected & ~word_mask) | ((value << (16*word)) & mask & word_mask)
        assert int(dut.cfg.value) == expected, (word, value, hex(expected), hex(int(dut.cfg.value)))
        seen_rise |= expected & ~previous
        seen_fall |= previous & ~expected
        writes += 1
        await FallingEdge(dut.clk)
        dut.we.value = 0
        for _ in range(2):
            await RisingEdge(dut.clk)
        await ReadOnly()
        assert int(dut.cfg.value) == expected
        fields = {name: (expected >> bit) & ((1 << width)-1)
                  for name, (bit, width, _) in S.PIN_CFG_FIELDS.items()}
        delta = (fields['sampleofs'] - fields['period']) & ((1 << 25)-1)
        assert int(dut.sample_delta.value) == delta, (word, value, 'sample_delta')
        assert int(dut.carrier_active.value) == int(FULL and fields['carrier'] >= 512)
        joint = FULL and fields['txmode'] == S.PIN_CFG_ENUMS['txmode']['bitsync'] and fields['rxmode'] == S.PIN_CFG_ENUMS['rxmode']['bitsync']
        assert int(dut.bitsync_active.value) == int(joint)
        assert int(dut.tx_take.value) == 0 and int(dut.rx_ld.value) == 0
        checks += 6

    # Both directions of every stored bit, reserved-bit masking and bank isolation.
    for value in [0, 0xffff, 0, 0xaaaa, 0x5555, 0]:
        for word in range(WORDS):
            await write(word, value)
    # Field arithmetic carry/borrow at fractional, byte and upper-width limits.
    for word in [4, 5, 6, 7, 13, 14]:
        for value in [1, 0xff, 0x100, 0x1ff, 0x200, 0x7fff, 0x8000, 0xffff, 0]:
            await write(word, value)
    for value in [0x1c, 0, 0x1c, 1, 0]:
        await write(0, value)
    for word in range(WORDS, 32):
        await write(word, 0xffff)
    assert seen_rise == mask and seen_fall == mask
    assert before == source_stamp(), 'Configuration-test sources changed during execution'
    result = dict(full=FULL, writes=writes, checks=checks,
                  stored_bits=mask.bit_count(), rising_bits=seen_rise.bit_count(), falling_bits=seen_fall.bit_count(),
                  source_sha256=before, simulator=cocotb.SIM_NAME, simulator_version=cocotb.SIM_VERSION,
                  scope='Inactive native configuration writes, isolation, reserved/optional masks, sample delta and cached mode/carrier flags; not protocol timing or historical toggle credit')
    path = os.environ.get('TRIPWIRE_PIN_CONFIG_RESULT')
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(json.dumps(result, indent=2)+'\n')
