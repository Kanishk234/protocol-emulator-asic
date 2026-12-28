"""Native host/fabric traffic: saturate, clear and refill every tap counter. HOST_OUT cannot be a tap (F8): it
delivers every token."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from cocotb.triggers import FallingEdge,ReadOnly
from chiplib import start,S,HM
from host import port_word,slot_words

ROOT=Path(__file__).resolve().parents[2]
INPUTS=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'src').glob('*.v*'))+[
    'test_internal/chip/test_chip_tap_saturation.py','test_internal/chip/chiplib.py',
    'test_internal/chip/tb_chip.v','test_internal/chip/Makefile','tools/tripwire_spec.py','spec/tripwire.yaml']
INPUTS+=sorted(str(p.relative_to(ROOT)) for p in (ROOT/'tools/host').glob('*.py'))
INPUTS+=['macro/RM_IHPSG13_1P_512x16_c2_bm_bist/'+name for name in [
    'RM_IHPSG13_1P_core_behavioral_bm_bist.v','RM_IHPSG13_1P_512x16_c2_bm_bist.v']]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
async def test_all_tap_counters_saturate_clear_refill(dut):
    before=stamp();host=await start(dut,uio=255)
    # Halted lanes, known stores and paused linked TX words. Real host STEP
    # forwards one token per batch; no internal signal is forced.
    for lane in range(2):
        for index in range(13):await host.write(HM['slots'] | lane<<8 | index<<4,[0]*4)
    fields=dict(pin_a=31,pin_b=31,pin_c=31,pin_s=31,pin_n=31,
        txmode=S.PIN_CFG_ENUMS['txmode']['shift'],tx_edge=S.PIN_CFG_ENUMS['tx_edge']['rise'],idle=1,nbits=15,period=256)
    block=sum(value<<S.PIN_CFG_FIELDS[name][0] for name,value in fields.items())
    for unit in range(4):await host.write(HM['pin_cfg']+S.PIN_CFG_STRIDE*unit,[(block>>(16*i))&65535 for i in range(22)])
    fields=dict(V=1,OP=S.OPS['MOV'],DST=S.DST['O0'],ASRC=S.ASRC['I0'],DQ=1,OT=S.TAGS['DATA'])
    instruction=sum(value<<S.SLOT_FIELDS[name][0] for name,value in fields.items())
    await host.write(HM['slots'],slot_words(instruction))
    ports=list(S.FABRIC_CONSUMERS);sources=['L0.O0' if name=='HOST_OUT' else 'HOST_IN' for name in ports]
    words=[port_word(name,source,mode='tap',accept=15) for name,source in zip(ports,sources)]
    await host.write(HM['ports'],words)
    out=ports.index('HOST_OUT');blocking=port_word('HOST_OUT','L0.O0',mode='blocking',accept=15)
    assert await host.read(HM['ports'],9)==[blocking if port==out else word for port,word in enumerate(words)]
    assert await host.read(HM['dropped'],9)==[0]*9
    producer_indices=[list(S.FABRIC_PRODUCERS).index(source) for source in sources]
    expected=[0]*9;loads=[0]*len(S.FABRIC_PRODUCERS);drop_events=[0]*9;clears=[0]*9
    async def monitor():
        while True:
            await FallingEdge(dut.clk);await ReadOnly()
            published=int(dut.u_chip.p_load.value);available=int(dut.u_chip.avail.value)
            taken=int(dut.u_chip.take.value);clear=int(dut.u_chip.clr_dropped.value)
            for producer in range(len(loads)):loads[producer]+=(published>>producer)&1
            for port,producer in enumerate(producer_indices):
                # Architectural F4 loss event. Counter arithmetic/readback
                # implementation is not used as the reference.
                drop=bool((available>>port)&1 and not ((taken>>port)&1) and ((published>>producer)&1))
                if drop:expected[port]=min(expected[port]+1,255);drop_events[port]+=1
                elif (clear>>port)&1:expected[port]=0;clears[port]+=1
    task=cocotb.start_soon(monitor())
    for batch in range(257):
        # HOST_IN's four contiguous words are DATA/CTRL/EVENT/ERR. Unknown
        # CTRL=0 is ignored; linked DATA stays paused without pin-B clocks.
        await host.write(HM['host_in'],[0]*4)
        await host.write(HM['step'],[1])
        assert await host.pop()==(S.TAGS['DATA'],0),batch
        if (batch+1)%64==0:dut._log.info('Tap saturation batch %d/257',batch+1)
    saturated=await host.read(HM['dropped'],9)
    full=[0 if port==out else 255 for port in range(9)]
    assert saturated==expected==full and drop_events[out]==0,(saturated,expected,drop_events)
    assert loads[list(S.FABRIC_PRODUCERS).index('HOST_IN')]==1028
    assert loads[list(S.FABRIC_PRODUCERS).index('L0.O0')]==257
    await host.write(HM['dropped'],[65535]*9)
    cleared=await host.read(HM['dropped'],9)
    assert cleared==expected==[0]*9,(cleared,expected)
    assert clears==[1]*9
    await host.write(HM['host_in'],[0]*4);await host.write(HM['step'],[1])
    refilled=await host.read(HM['dropped'],9)
    assert refilled==expected and refilled[out]==0 and all(1<=value<=4 for port,value in enumerate(refilled) if port!=out),(refilled,expected)
    # One token waits for the host. Another step cannot push it out or go past it.
    await host.write(HM['host_in'],[0]*4);await host.write(HM['step'],[1])
    assert loads[list(S.FABRIC_PRODUCERS).index('L0.O0')]==258
    assert (await host.read(HM['dropped'],9))[out]==0
    assert await host.read(HM['run'])==[32768]
    assert await host.pop()==(S.TAGS['DATA'],0)
    task.cancel()
    assert stamp()==before
    result=dict(batches=257,ports=ports,host_tokens=1028,steps=257,
        saturated=saturated,cleared=cleared,refilled=refilled,reference_refilled=expected,
        drop_events=drop_events,clear_events=clears,producer_loads=loads,
        source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Real native SPI/multicast/STEP traffic; the eight tap counters saturate, clear and refill against independent F4 interface-event history; HOST_OUT stays blocking (F8) and delivers all 258 tokens. Paused linked units; no protocol timing or arbitrary backpressure theorem.')
    destination=os.environ.get('TRIPWIRE_TAP_SATURATION_RESULT')
    if destination:Path(destination).write_text(json.dumps(result,indent=2)+'\n')
