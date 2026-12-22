"""Observe every native SRAM request-demand combination through real host traffic."""
import hashlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly
from chiplib import S,start
from host import HM,slot_words
from test_rot import slot,ctrl,NL

ROOT=Path(__file__).resolve().parents[2]


@cocotb.test()
async def test_native_requester_combinations(dut):
    assert NL==2,'Review the requester domain for a changed qualified lane count'
    inputs=sorted(set([str(p.relative_to(ROOT)) for folder in ['src','tools','macro']
        for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.v','.vh']]+
        ['spec/tripwire.yaml','test_internal/chip/chiplib.py','test_internal/chip/test_rot.py',
         'test_internal/chip/tb_chip.v','test_internal/chip/Makefile',
         'test_internal/chip/test_rotation_coverage.py']))
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    p=await start(dut)
    c=dut.u_chip
    # Each lane repeatedly fetches one unconditional branch. Traffic remains
    # active until RUN is cleared; no force/deposit bypasses a native requester.
    await p.write(HM['sram'],[0x40,0x50])
    for k,entry in enumerate([0x40,0x50]):
        await p.write(HM['sram']+entry,[ctrl('BR',cond=S.BR_COND['always'],off=-1)])
        call=slot(SE=1,SV=0,OP=S.OPS['CALL'],IMM=k,NSE=1,NS=1,DST=S.DST['none'])
        for index in range(12):
            await p.write(HM['slots'] | k<<8 | index<<4,slot_words(call if index==0 else 0))
        await p.write(HM['slots'] | k<<8 | 12<<4,[0,0,0,0])
    seen=set()
    slot_counts=[0]*4

    async def watch():
        while True:
            await FallingEdge(dut.clk)
            await ReadOnly()
            requests=[]
            for k in range(NL):
                lane=c.g_lane[k].u_lane
                demand=bool(int(lane.eval_en.value)) and (bool(int(lane.acc_v.value)) or
                    bool(int(lane.rb.value)) and not int(lane.st_v.value) and not int(lane.ex_rt.value))
                requests.append(int(demand))
            host=c.u_host
            requests.append(int(bool(int(host.hp_v.value)) and
                (not int(host.hp_we.value) or not int(c.run.value))))
            mask=sum(v<<i for i,v in enumerate(requests))
            seen.add(mask)
            rotation=int(c.slot.value)
            slot_counts[rotation]+=1
            expected_lanes=sum(requests[k]<<k for k in range(NL) if rotation==k)
            expected_host=requests[NL] if rotation==3 else 0
            assert int(c.l_en.value)==expected_lanes
            assert int(c.h_en.value)==expected_host
            assert int(c.s_en.value)==bool(expected_lanes or expected_host)
    task=cocotb.start_soon(watch())
    for mask in range(8):
        await p.write(HM['run'],[mask & 3])
        await ClockCycles(dut.clk,32)
        if mask & 4:
            for attempt in range(12):
                await ClockCycles(dut.clk,attempt+1)
                assert await p.read(HM['sram']+0x40)==[ctrl('BR',cond=S.BR_COND['always'],off=-1)]
                if mask in seen:break
        else:
            await ClockCycles(dut.clk,128)
        assert mask in seen,('Requested native demand combination not observed',mask,seen)
    await p.write(HM['run'],[0])
    task.cancel()
    assert seen==set(range(8)),seen
    assert all(slot_counts),slot_counts
    assert hashes=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    receipt=dict(scope='All eight combinations of ungated native lane0/lane1/host SRAM '
        'demand observed during real host-loaded looping routines and SPI SRAM reads. '
        'Every sampled native grant and mux-enable checked against the current rotation '
        'slot. No forced internal request, RTL change or memory-isolation claim.',
        source_sha256=hashes,requester_names=['lane0','lane1','host'],
        masks_observed=sorted(seen),slot_samples=slot_counts,phase4_gate_complete=False)
    Path(os.environ['TRIPWIRE_ROTATION_RESULT']).write_text(json.dumps(receipt,indent=2)+'\n')
