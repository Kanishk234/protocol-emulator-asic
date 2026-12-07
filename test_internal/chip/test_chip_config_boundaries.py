"""Native chip SPI configuration writes with explicit internal RTL observation.

This is white-box RTL evidence, not a routed/top-port-only functional test.
Units remain inactive; no protocol timing or physical-pin claim is made.
"""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ReadOnly, FallingEdge
from chiplib import start, S, HM

ROOT=Path(__file__).resolve().parents[2]
WORDS=22
INPUTS=sorted({str(p.relative_to(ROOT)) for p in (ROOT/'src').glob('*.v*')}) + [
    'test_internal/chip/test_chip_config_boundaries.py','test_internal/chip/chiplib.py',
    'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
    'tools/tripwire_spec.py','spec/tripwire.yaml']
INPUTS += sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools/host').glob('*.py'))
INPUTS += ['macro/RM_IHPSG13_1P_512x16_c2_bm_bist/'+n for n in [
    'RM_IHPSG13_1P_core_behavioral_bm_bist.v','RM_IHPSG13_1P_512x16_c2_bm_bist.v']]


def stamp():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


def mask_for(unit):
    excluded={name for feature,(fields,_) in S.PIN_FEATURES.items()
              if feature not in S.PIN_UNIT_FEATURES[unit] for name in fields}
    return sum(((1<<width)-1)<<bit for name,(bit,width,_) in S.PIN_CFG_FIELDS.items() if name not in excluded)


@cocotb.test()
async def test_host_configuration_banks_and_cached_boundaries(dut):
    before=stamp()
    assert len(S.PIN_UNIT_FEATURES)==4
    host=await start(dut,uio=255)
    units=[dut.u_chip.g_unit[i] for i in range(4)]
    masks=[mask_for(i) for i in range(4)]
    expected=[0]*4
    rises=[0]*4;falls=[0]*4
    bursts=checks=0
    # Initialize every unreset latch before observing any configuration vector.
    for unit in range(4):
        await host.write(HM['pin_cfg']+S.PIN_CFG_STRIDE*unit,[0]*WORDS)

    async def check():
        nonlocal checks
        await ReadOnly()
        for index,unit in enumerate(units):
            actual=int(unit.cfg.value)
            assert actual==expected[index],('bank',index,hex(actual),hex(expected[index]))
            fields={name:(actual>>bit)&((1<<width)-1) for name,(bit,width,_) in S.PIN_CFG_FIELDS.items()}
            assert int(unit.sample_delta.value)==(fields['sampleofs']-fields['period'])&((1<<25)-1)
            assert int(unit.carrier_active.value)==int(index==0 and fields['carrier']>=512)
            active=index==0 and fields['txmode']==4 and fields['rxmode']==3
            assert int(unit.bitsync_active.value)==int(active)
            checks+=4
        assert int(dut.u_chip.live.value)==0
        await FallingEdge(dut.clk)

    await check()
    patterns=[[v]*WORDS for v in [0xffff,0,0xaaaa,0x5555,0]]
    for complement in [0,0xffff]:
        patterns.append([((0x1d3b*(word+1))^complement)&0xffff for word in range(WORDS)])
    for words in patterns:
        for unit in range(4):
            old=expected[unit]
            block=sum(value<<(16*w) for w,value in enumerate(words))&masks[unit]
            await host.write(HM['pin_cfg']+S.PIN_CFG_STRIDE*unit,words)
            expected[unit]=block
            rises[unit]|=block&~old
            falls[unit]|=old&~block
            bursts+=1
            await check()  # All four banks: detect unintended cross-unit writes.
    assert rises==masks and falls==masks
    assert await host.read(HM['run'])==[0]
    assert await host.read(HM['unit_flags'],4)==[0]*4
    assert stamp()==before,'Chip configuration sources changed during simulation'
    result=dict(bursts=bursts,word_writes=bursts*WORDS,checks=checks,
        unit_stored_bits=[m.bit_count() for m in masks],
        unit_rising_bits=[m.bit_count() for m in rises],unit_falling_bits=[m.bit_count() for m in falls],
        source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Native chip host SPI writes with internal cfg/cache monitoring, inactive units and bank isolation. Not routed, waveform, analog, per-instance toggle closure or whole Phase4 acceptance.')
    path=os.environ.get('TRIPWIRE_CHIP_CONFIG_RESULT')
    if path:
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        Path(path).write_text(json.dumps(result,indent=2)+'\n')
