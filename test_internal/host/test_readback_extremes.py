"""Exercise every native host boundary bit with asserted readback and strobes."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from test_host import Host, HM, NL, NU, NC, LDW, S, pack_lane

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ['src/trw_host.v', 'src/trw_spi.v', 'src/trw_sync.v', 'src/trw_pins.v',
          'src/trw_chan_prod.v', 'src/trw_defs.vh', 'src/trw_assert.vh',
          'spec/tripwire.yaml', 'tools/tripwire_spec.py',
          'test_internal/host/Makefile', 'test_internal/host/tb_host.v',
          'test_internal/host/test_host.py', 'test_internal/host/test_readback_extremes.py']
HASHES = {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in INPUTS}


@cocotb.test()
async def test_boundary_extremes_and_every_write_select(dut):
    host = await Host.start(dut)
    widths = dict(regs=64, state=4, flags=4, pend=3, rpc=9, rir_v=1,
                  rir=16, rz=1, ov=2, os=2, otok=36, iav=2, ihead=36)
    words = dict(r0=0xFFFF, r1=0xFFFF, r2=0xFFFF, r3=0xFFFF, state=15,
                 flags=0x7F, rpc=511, rir_status=0xC000, rir=0xFFFF,
                 channels=0x3F, i0_tag=3, i0_data=0xFFFF, i1_tag=3,
                 i1_data=0xFFFF, o0_tag=3, o0_data=0xFFFF, o1_tag=3, o1_data=0xFFFF)
    assert set(words) == set(S.HOST_LANE_WORDS)
    for high in (False, True, False):
        fields = {name: (1 << width) - 1 if high else 0 for name, width in widths.items()}
        dut.lane_dbg.value = sum(pack_lane(fields) << (LDW * k) for k in range(NL))
        dut.port_state.value = (1 << (10 * NC)) - 1 if high else 0
        dut.dropped.value = (1 << (8 * NC)) - 1 if high else 0
        dut.overrun.value = (1 << NU) - 1 if high else 0
        dut.late.value = (1 << NU) - 1 if high else 0
        dut.hout_avail.value = int(high)
        dut.hout_head.value = (1 << 18) - 1 if high else 0
        for lane in range(NL):
            got = await host.read(HM['lanes'] + lane * S.HOST_LANE_STRIDE, len(S.HOST_LANE_WORDS))
            assert got == [words[name] if high else 0 for name in S.HOST_LANE_WORDS]
        assert await host.read(HM['ports'], NC) == [0x3FF if high else 0] * NC
        assert await host.read(HM['dropped'], NC) == [255 if high else 0] * NC
        assert await host.read(HM['unit_flags'], NU) == [3 if high else 0] * NU
        assert await host.read(HM['host_out']) == [0xFFFF if high else 0]
    port_masks = []
    for port in range(NC):
        await host.write(HM['ports'] + port, [0x3FF])
        assert host.events('port_we')[-1][2] == 1 << port
        assert host.events('port_we')[-1][6] == 0x3FF
        await host.write(HM['dropped'] + port, [0])
        assert host.events('clr_dropped')[-1][2] == 1 << port
        port_masks.append(1 << port)
    unit_masks = []
    for unit in range(NU):
        await host.write(HM['pin_cfg'] + 32 * unit + 31, [0xA55A])
        event = host.events('pcfg_we')[-1]
        assert (event[2], event[5], event[6]) == (1 << unit, 31, 0xA55A)
        await host.write(HM['unit_flags'] + unit, [3])
        assert host.events('clr_late')[-1][2] == 1 << unit
        assert host.events('clr_overrun')[-1][2] == 1 << unit
        unit_masks.append(1 << unit)
    assert HASHES == {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in INPUTS}
    result = dict(scope='Native host component boundary readback at zero/all-one/zero '
                  'and every port/unit write select. Test-driven peripheral inputs; '
                  'not a claim that these concurrent states are reachable in the full chip.',
                  patterns=3, lanes=NL, ports=NC, units=NU,
                  port_masks=port_masks, unit_masks=unit_masks, source_sha256=HASHES,
                  phase4_gate_complete=False)
    Path(os.environ['TRIPWIRE_HOST_EXTREMES_RESULT']).write_text(json.dumps(result, indent=2) + '\n')
