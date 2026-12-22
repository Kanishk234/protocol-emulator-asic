"""Directed lane coverage sampled from real EVAL activity, not loaded images."""
import hashlib
import itertools
import os
from pathlib import Path
import sys

import cocotb
from cocotb.triggers import FallingEdge, ReadOnly

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts/ci'))
from functional_coverage import LaneCoverage
from test_lane import Lane, S, slot, ctrl, OP, DST, ASRC, BSEL, SYS


async def monitor(dut, coverage):
    lane=dut.u_lane
    while True:
        await FallingEdge(dut.clk)
        await ReadOnly()
        if not int(dut.rst_n.value):
            continue
        raw=int(dut.slots.value)
        coverage.sample(words=[raw >> (53*i) & ((1<<53)-1) for i in range(12)],
            ready=int(lane.ready.value), selected=int(lane.onehot.value), fire=int(lane.fire.value),
            flags=dict(state=int(dut.dbg_state.value),value=int(dut.dbg_flags.value)),
            pending=int(dut.dbg_pend.value), input_available=int(dut.in_avail.value),
            output_free=int(lane.ofree.value), waiting=bool(int(lane.st_v.value)),
            evaluating=bool(int(dut.run.value) or int(dut.step.value)))


@cocotb.test()
async def test_runtime_lane_bins(dut):
    files=['src/trw_lane.v','src/trw_alu.v','src/trw_defs.vh','src/trw_assert.vh',
        'spec/tripwire.yaml','tools/tripwire_spec.py','test_internal/lane/tb_lane.v',
        'test_internal/lane/test_lane.py','test_internal/lane/test_functional_coverage.py',
        'scripts/ci/functional_coverage.py']
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files}
    h=await Lane.start(dut)
    coverage=LaneCoverage(S.SLOT_FIELDS,call_op=OP['CALL'],
        input_sources=(ASRC['I0'],ASRC['I1']),output_dests=(DST['O0'],DST['O1']))
    task=cocotb.start_soon(monitor(dut,coverage))
    await h.mem_write(0,[32])
    await h.mem_write(32,[ctrl('SYS',fn=SYS['RET'])])
    h.set_k([0,0,0,0])
    for op,dest,source,bsel in itertools.product(*(range(1 << S.SLOT_FIELDS[n][1])
            for n in ['OP','DST','ASRC','BSEL'])):
        h.set_slots([slot(OP=op,DST=dest,ASRC=source,BSEL=bsel,IMM=0,
                          U=(op+dest+source+bsel)%2)])
        before=coverage.fires
        await h.tick(run=0,step=1,in_avail=3,in_head=0,out_all_taken=3)
        assert coverage.fires==before+1, (op,dest,source,bsel)
        if op==OP['CALL']:
            # A second CALL while busy is observed but cannot fire.
            await h.tick(run=0,step=1)
            h.set_slots([])
            for _ in range(32):
                r=await h.tick(run=1)
                if not r['dbg_flags'] & 8:
                    break
            else: raise AssertionError('Coverage fixture routine failed to return')
            await h.tick(run=0)
        else:
            await h.tick(run=0)
    for te,he in itertools.product(range(2),repeat=2):
        h.set_slots([slot(OP=OP['MOV'],DST=DST['none'],ASRC=ASRC['I0'],TE=te,HE=he,TAG=0,HV=0)])
        await h.tick(run=0,step=1,in_avail=1,in_head=0)
        await h.tick()
    for count in range(1,13):
        h.set_slots([slot(OP=OP['MOV'],DST=DST['none'])]*count)
        await h.tick(step=1)
        await h.tick()
    for winner in range(12):
        h.set_slots([0]*winner+[slot(OP=OP['MOV'],DST=DST['none'])])
        await h.tick(step=1)
        await h.tick()
    h.set_slots([slot(OP=OP['MOV'],ASRC=ASRC['I0'],DST=DST['none'])])
    await h.tick(step=1,in_avail=0)
    h.sub=lambda _: False
    h.sub_last=int(dut.out_seq.value)&1
    h.set_slots([slot(OP=OP['MOV'],DST=DST['O0'])])
    await h.tick(step=1)
    await h.tick()
    await h.tick(step=1)
    h.set_slots([])
    h.sub=lambda _: True
    await h.tick()
    await h.tick()
    h.sub=None
    await h.tick(out_all_taken=3)
    await h.tick(host=(4,0))
    h.set_slots([
        slot(SE=1,SV=0,OP=OP['MOVB'],DST=DST['none'],BSEL=BSEL['imm'],IMM=1,
             DFE=1,DF=0,NSE=1,NS=1),
        slot(SE=1,SV=1,FM=1,FV=0,OP=OP['MOV'],DST=DST['none'],NSE=1,NS=2)])
    await h.tick(step=1)
    await h.tick(step=1)
    await h.tick(step=1)
    h.set_slots([])
    await h.tick()
    # Keep a real stand-in subscriber blocked on O0. A routine OUT waits
    # while unrelated normal and urgent reflexes can execute.
    await h.mem_write(32,[ctrl('OUT',port=0,tag=0,ra=0),ctrl('SYS',fn=SYS['RET'])])
    h.sub=lambda _: False
    h.sub_last=int(dut.out_seq.value)&1
    h.set_slots([slot(OP=OP['MOV'],DST=DST['O0'])])
    await h.tick(step=1)
    await h.tick()
    h.set_slots([slot(OP=OP['CALL'],DST=DST['none'],IMM=0)])
    await h.tick(step=1)
    h.set_slots([])
    for _ in range(32):
        await h.tick(run=1)
        if int(dut.u_lane.st_v.value):
            break
    else: raise AssertionError('No waiting routine OUT')
    for urgent in (0,1):
        h.set_slots([slot(OP=OP['MOV'],DST=DST['none'],U=urgent)])
        before=coverage.fires
        await h.tick(run=1)
        assert coverage.fires==before+1
    h.set_slots([])
    h.sub=lambda _: True
    for _ in range(32):
        r=await h.tick(run=1)
        if not r['dbg_flags']&8:
            break
    else: raise AssertionError('Waiting routine did not resume')
    await h.tick(run=0)
    task.cancel()
    assert hashes=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files}
    result=coverage.write(os.environ['TRIPWIRE_FUNCTIONAL_RESULT'],hashes)
    for name in coverage.domains:
        row=result['groups'][name]
        assert row['hit']==row['total'],(name,row['missing'])
    dut._log.info('Runtime lane coverage: %s', {n:(r['hit'],r['total']) for n,r in result['groups'].items()})
