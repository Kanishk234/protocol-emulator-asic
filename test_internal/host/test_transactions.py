"""Directed host transactions through real SPI and native owner/token registers."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles
from test_host import Host, HM, NL, NU, NC, S

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ['src/trw_host.v', 'src/trw_spi.v', 'src/trw_sync.v', 'src/trw_pins.v',
          'src/trw_chan_prod.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
          'spec/tripwire.yaml', 'tools/tripwire_spec.py',
          'test_internal/host/Makefile', 'test_internal/host/tb_host.v',
          'test_internal/host/test_host.py', 'test_internal/host/test_transactions.py']
HASHES = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
async def test_owners_irq_masks_and_token_extremes(dut):
    host = await Host.start(dut)
    assert len(dut.run) == NL and len(dut.overrun) == NU
    assert len(dut.port_state) == 10 * NC
    owner_checks = []
    for pad in range(S.HOST_MAP['owners'][1]):
        for owner in [*range(NU), 7]:
            await host.write(HM['owners'] + pad, [owner])
            expected = 7 if pad in (3, 6) else owner
            assert await host.read(HM['owners'] + pad) == [expected]
            owner_checks.append([pad, owner, expected])

    dut.overrun.value = (1 << NU) - 1
    dut.late.value = (1 << NU) - 1
    dut.hout_avail.value = 1
    dut.dropped.value = 255 << (8 * (NC - 1))
    status = ((1 << NU) - 1) | (1 << S.HOST_IRQ_BITS['host_out'])
    status |= (1 << S.HOST_IRQ_BITS['host_in']) | (1 << S.HOST_IRQ_BITS['dropped'])
    assert await host.read(HM['irq_status']) == [status]
    irq_masks = [0, 0xFFFF, *(1 << bit for bit in range(11)), 0]
    for mask in irq_masks:
        await host.write(HM['irq_en'], [mask])
        assert await host.read(HM['irq_en']) == [mask & 0x7FF]
        await ClockCycles(dut.clk, 2)
        assert int(dut.irq.value) == bool(status & mask)
    dut.overrun.value = 0
    dut.late.value = 0
    dut.hout_avail.value = 0
    dut.dropped.value = 0

    dut.hin_all_taken.value = 1
    tokens = []
    for tag in [0, 1, 2, 3, 0]:
        for payload in [0, 0xFFFF, 0]:
            before = len(host.events('hin_load'))
            await host.write(HM['host_in'] + tag, [payload])
            token = (tag << 16) | payload
            assert int(dut.hin_valid.value) == 1
            assert int(dut.hin_q.value) == token
            assert len(host.events('hin_load')) == before + 1
            tokens.append(token)
    dut.hin_all_taken.value = 0
    await ClockCycles(dut.clk, 2)
    before = len(host.events('hin_load'))
    await host.write(HM['host_in'] + 3, [0xA55A])
    assert int(dut.hin_q.value) == tokens[-1]
    assert len(host.events('hin_load')) == before
    assert not ((await host.read(HM['host_status']))[0] >> 14) & 1
    dut.hin_all_taken.value = 1
    assert ((await host.read(HM['host_status']))[0] >> 14) & 1

    live = False
    for run in [0, (1 << NL) - 1, 0]:
        await host.write(HM['run'], [run])
        live |= bool(run)
        assert int(dut.run.value) == run
        assert int(dut.live.value) == live
        assert await host.read(HM['run']) == [run | (int(live) << S.HOST_RUN_LIVE_BIT)]

    last_sram = S.HOST_MAP['sram'][1] - 1
    sentinels = [(last_sram, 0x5AA5), (0, 0xA55A)]
    for offset, value in sentinels:
        await host.write(HM['sram'] + offset, [value])
        assert await host.read(HM['sram'] + offset) == [value]
    unmapped = [0x0200, 0x0400, 0x0800, 0xFFFF]
    for address in unmapped:
        before = len(host.ev)
        await host.write(address, [0xA55A])
        assert len(host.ev) == before, 'Unmapped write produced a native strobe'
        assert await host.read(address) == [0]
        assert await host.read(HM['run']) == [1 << S.HOST_RUN_LIVE_BIT]
        assert await host.read(HM['irq_en']) == [0]
        for offset, value in sentinels:
            assert await host.read(HM['sram'] + offset) == [value]
    assert await host.read(HM['owners'], S.HOST_MAP['owners'][1]) == [7] * 16
    assert int(dut.hin_q.value) == tokens[-1]
    lane_masks = []
    for lane in range(NL):
        mask = 1 << lane
        for name, address in [('slot_we', HM['slots'] + (lane << 8)),
                              ('lane_hwe', HM['lanes'] + lane * S.HOST_LANE_STRIDE),
                              ('step', HM['step'])]:
            before = len(host.events(name))
            await host.write(address, [mask if name == 'step' else 0])
            events = host.events(name)
            assert len(events) == before + 1 and events[-1][2] == mask
        lane_masks.append(mask)
    assert await host.read(HM['run']) == [1 << S.HOST_RUN_LIVE_BIT]

    assert HASHES == {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in INPUTS}
    result = dict(scope='Native SPI host transactions: all owner registers and legal '
                  'owners, protected host pads, IRQ enable/status masks, all HOST_IN '
                  'payload/tag bits and backpressure, RUN/live, SRAM endpoints and '
                  'four unmapped addresses. Peripheral '
                  'status inputs are test-driven; no full-chip reachability claim.',
                  owner_checks=owner_checks, irq_masks=irq_masks, tokens=tokens,
                  blocked_push_checked=True, run_patterns=[0, (1 << NL) - 1, 0],
                  units=NU, lanes=NL, ports=NC, sram_sentinels=sentinels,
                  unmapped_addresses=unmapped, lane_masks=lane_masks,
                  source_sha256=HASHES, phase4_gate_complete=False)
    Path(os.environ['TRIPWIRE_HOST_TRANSACTIONS_RESULT']).write_text(json.dumps(result, indent=2) + '\n')
