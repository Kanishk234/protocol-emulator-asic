"""Check host writes into both halted native slot/constant banks and isolation."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from cocotb.triggers import ReadOnly, FallingEdge
from chiplib import start, S, HM

ROOT = Path(__file__).resolve().parents[2]
INPUTS = sorted(str(p.relative_to(ROOT)) for p in (ROOT/'src').glob('*.v*')) + [
    'test_internal/chip/test_chip_lane_config.py','test_internal/chip/chiplib.py',
    'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
    'tools/tripwire_spec.py','spec/tripwire.yaml']
INPUTS += sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools/host').glob('*.py'))
INPUTS += ['macro/RM_IHPSG13_1P_512x16_c2_bm_bist/'+name for name in [
    'RM_IHPSG13_1P_core_behavioral_bm_bist.v','RM_IHPSG13_1P_512x16_c2_bm_bist.v']]


def stamp(): return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
async def test_halted_lane_slot_constant_banks(dut):
    before=stamp();host=await start(dut,uio=255)
    lanes=[dut.u_chip.g_lane[index] for index in range(2)]
    expected_slots=[[0]*12 for _ in lanes];expected_k=[0,0]
    checks=bursts=0
    # Initialize all unreset stores before comparing any vector.
    for bank in range(2):
        for index in range(13):
            await host.write(HM['slots'] | (bank<<8) | (index<<4),[0]*4)
    async def check():
        nonlocal checks
        await ReadOnly()
        for bank,lane in enumerate(lanes):
            expected=sum(word << (S.SLOT_BITS*index) for index,word in enumerate(expected_slots[bank]))
            assert int(lane.slots.value)==expected,('slots',bank)
            assert int(lane.kk.value)==expected_k[bank],('constants',bank)
            checks+=2
        assert int(dut.u_chip.live.value)==0
        await FallingEdge(dut.clk)
    await check()
    slot_mask=(1<<S.SLOT_BITS)-1
    for pattern in [0xffff,0,0xaaaa,0x5555,0]:
        for bank in range(2):
            for index in range(13):
                words=[pattern]*4
                await host.write(HM['slots'] | (bank<<8) | (index<<4),words)
                packed=sum(word<<(16*i) for i,word in enumerate(words))
                if index<12: expected_slots[bank][index]=packed&slot_mask
                else: expected_k[bank]=packed
                bursts+=1
                await check() # Every store in both banks: preserve other slots/K.
    assert (bursts,checks)==(130,524)
    assert await host.read(HM['run'])==[0]
    assert stamp()==before,'Chip lane store inputs changed during run'
    result=dict(bursts=bursts,word_writes=520,checks=checks,slot_bits=S.SLOT_BITS,
        lanes=2,slots_per_lane=12,constants_per_lane=4,
        source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Native host SPI writes and white-box halted slot/constant bank/isolation checks, including last-word padding. No lane execution, protocol, physical timing or per-instance toggle closure claim.')
    destination=os.environ.get('TRIPWIRE_CHIP_LANE_CONFIG_RESULT')
    if destination:Path(destination).write_text(json.dumps(result,indent=2)+'\n')
