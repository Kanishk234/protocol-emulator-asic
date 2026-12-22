"""All-slot action field boundaries and explicit readiness conditions."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from test_lane import Lane,slot,ready,OP,DST,ASRC,BSEL

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['src/trw_lane.v','src/trw_alu.v','src/trw_defs.vh','src/trw_assert.vh',
    'test_internal/lane/test_lane_slot_fields.py','test_internal/lane/test_lane.py',
    'test_internal/lane/tb_lane.v','test_internal/lane/Makefile','spec/tripwire.yaml','tools/tripwire_spec.py']


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
async def test_all_slot_fields_and_conditions(dut):
    before=stamp();h=await Lane.start(dut);actions=conditions=fired=blocked=0
    await h.tick()
    for index in range(12):
        for source in range(2):
            for sink in range(2):
                for df in range(4):
                    for kt in range(2):
                        for immediate in [0,255]:
                            for next_state in [0,15]:
                                tag=(index+df)&3;head_tag=tag^3
                                words=[0]*12;words[index]=slot(OP=OP['MOVB'],ASRC=ASRC[f'I{source}'],DST=DST[f'O{sink}'],
                                    BSEL=BSEL['imm'],IMM=immediate,DQ=1,OT=tag,KT=kt,NSE=1,NS=next_state,DFE=1,DF=df)
                                h.set_slots(words)
                                prior=h.recs[-1]['dbg_flags'] & 7
                                r=await h.tick(step=1,in_avail=1<<source,in_head=((head_tag<<16)|0xa55a)<<(18*source),out_all_taken=3)
                                assert r['in_take']==1<<source
                                ex=await h.tick(in_avail=0);assert ex['out_load']==1<<sink
                                committed=await h.tick();expected_tag=head_tag if kt else tag
                                assert (committed['out_tok']>>(18*sink))&0x3ffff == (expected_tag<<16)|immediate
                                assert committed['dbg_state']==next_state
                                expected_flags=prior if df==3 else (prior & ~(1<<df)) | (int(immediate==0)<<df)
                                assert committed['dbg_flags']&7==expected_flags
                                assert committed['dbg_pend']==0
                                actions+=1
        # One selected index, both inputs and both head bits. Architectural
        # readiness is computed from explicit current state/flags and the token.
        for source in range(2):
            for hs in range(2):
                for wanted_tag in range(4):
                    for mismatch in range(4):
                        await h.tick(host=(4,15));current=await h.tick()
                        tag=wanted_tag if mismatch!=1 else wanted_tag^1
                        data=0x8001 if mismatch!=2 else 0
                        state_match=int(mismatch!=3)
                        fields=dict(OP=OP['MOVB'],ASRC=ASRC[f'I{source}'],DST=DST['O0'],BSEL=BSEL['imm'],IMM=0xff,
                            DQ=1,TE=1,TAG=wanted_tag,HE=1,HV=1,HS=hs,SE=1,SV=15 if state_match else 0,
                            FM=15 if mismatch==0 else 0,FV=current['dbg_flags'] if mismatch==0 else 15)
                        word=slot(**fields);words=[0]*12;words[index]=word;h.set_slots(words)
                        head=((tag<<16)|data)<<(18*source)
                        expected=ready(word,current['dbg_state'],current['dbg_flags'],0,1<<source,head)
                        r=await h.tick(step=1,in_avail=1<<source,in_head=head,out_all_taken=3)
                        assert r['in_take']==((1<<source) if expected else 0)
                        ex=await h.tick(in_avail=0);assert ex['out_load']==int(expected)
                        committed=await h.tick();assert committed['dbg_state']==15
                        if expected:assert committed['out_tok']&0x3ffff == 0xff
                        conditions+=1;fired+=int(expected);blocked+=int(not expected)
    assert (actions,conditions,fired,blocked)==(1536,768,192,576)
    assert stamp()==before
    result=dict(actions=actions,conditions=conditions,fired=fired,blocked=blocked,source_sha256=before,
        simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Every reflex index, both inputs/outputs, IMM 0/255, next-state 0/15, all flag destinations, kept/static tags; checked tag/head/state/flag readiness. Native STEP traffic with free outputs; no routine or chip inference.')
    destination=os.environ.get('TRIPWIRE_LANE_SLOT_RESULT')
    if destination:Path(destination).write_text(json.dumps(result,indent=2)+'\n')


@cocotb.test()
async def test_wide_sram_routines_and_busy_calls(dut):
    from test_lane import ctrl,SYS
    before=stamp();h=await Lane.start(dut);cases=[]
    constants=[0xffff,0,0xaaaa,0x5555];h.set_k(constants)
    for case,(word,address) in enumerate(zip([0xffff,0,0xaaaa,0x5555],[0x140,0x1c0,0x100,0x180])):
        h.set_slots([0]*12);await h.tick(run=0,in_avail=0);await h.tick(host=(4,0))
        for index in range(4):await h.tick(host=(index,word if index==1 else 0))
        await h.mem_write(3,[0xc0])
        await h.mem_write(0xc0,[ctrl('LDI',rd=0,imm=address),ctrl('ST',rd=1,ra=0,off=0),
            ctrl('LD',rd=2,ra=0,off=0),ctrl('OUT',port=0,tag=case,ra=2),
            ctrl('SYS',fn=SYS['GETK'],arg=(case<<2)|2),ctrl('LDI',rd=3,imm=0x3ff),
            ctrl('LDIH',rd=3,imm=0x3f),ctrl('SYS',fn=SYS['RET'],arg=0)])
        await h.tick()
        blocked_call=slot(SE=1,SV=1,OP=OP['CALL'],IMM=3,DST=DST['none'],NSE=1,NS=2)
        words=[blocked_call]*12;words[0]=slot(SE=1,SV=0,OP=OP['CALL'],IMM=3,DST=DST['none'],NSE=1,NS=1)
        h.set_slots(words);start=len(h.recs);saw_busy=False;preempt=False;preemptions=0
        for _ in range(180):
            r=await h.tick(run=1,out_all_taken=3,in_avail=int(preempt),in_head=0)
            if preempt:
                assert r['in_take']==1
                preemptions+=1;preempt=False;h.set_slots(words)
            if r['mem_en'] and not r['mem_we'] and r['mem_addr']==0xc5:
                # An urgent token wins the cycle after this fetch. The native
                # routine word must be retained in RIR and executed later.
                competing=words.copy();competing[11]=slot(U=1,ASRC=ASRC['I0'],DQ=1,OP=OP['MOV'],DST=DST['none'])
                h.set_slots(competing);preempt=True
            saw_busy |= bool(r['dbg_flags']&8)
            # Remove the competing CALLs after the final data operation,
            # before RET. A fresh CALL after RB clears is legal.
            if r['dbg_flags']&8 and r['regs'][3]==0xffff:h.set_slots([0]*12)
            if saw_busy and not r['dbg_flags']&8:break
        else:raise AssertionError('Native SRAM routine did not return')
        # Halt at the next driven edge; inspect the already completed routine.
        h.set_slots([0]*12);await h.tick(run=0)
        rows=h.recs[start:];stores=[r for r in rows if r['mem_en'] and r['mem_we']]
        assert len(stores)==1 and stores[0]['mem_addr']==address
        assert all(r['tnow']%4==0 for r in rows if r['mem_en'])
        assert all(r['dbg_state']==1 for r in rows if r['dbg_flags']&8)
        assert any(r['dbg_flags']&8 for r in rows)
        assert preemptions==1 and any(r['dbg_rir_valid'] for r in rows)
        loaded=[i for i,r in enumerate(rows) if r['out_load']&1];assert len(loaded)==1
        assert rows[loaded[0]+1]['out_tok']&0x3ffff == (case<<16)|word
        assert rows[-1]['regs']==[address,word,constants[case],0xffff]
        assert await h.mem_read(address)==word
        cases.append(dict(word=word,address=address,returned=True,stores=1,outputs=1,getk=constants[case],ldih=65535,preemptions=preemptions))
    # Exercise ALU F-selected shifts through the lane with explicit bit oracles.
    shifts=[]
    for operation in ['EXT','SHOR']:
        await h.tick(host=(0,0xa55a));await h.tick(host=(1,0x1234))
        for encoded in [0,255]:
            h.set_slots([slot(OP=OP[operation],ASRC=ASRC['r0'],DST=DST['O0'],IMM=encoded,BSEL=BSEL['reg'])])
            await h.tick(step=1);await h.tick();r=await h.tick()
            # F=0 EXT selects one bit; F=255 selects the whole high-width
            # shifted field. SHOR selects RF=r0 or r3 from F[5:4].
            shift=encoded&15
            if operation=='EXT':expected=(0xa55a>>shift)&((1<<(((encoded>>4)&15)+1))-1)
            else:expected=((0xa55a<<shift)&65535) | (0xa55a if encoded==0 else 65535)
            assert r['out_tok']&65535==expected
            shifts.append(dict(operation=operation,encoded=encoded,result=expected))
    h.set_slots([0]*12);dut.rst_n.value=0
    await h.tick(run=0,in_avail=0);await h.tick()
    reset=await h.tick();assert reset['regs']==[0]*4 and reset['dbg_rpc']==0 and not reset['dbg_rir_valid'] and reset['dbg_flags']==0
    dut.rst_n.value=1;await h.tick()
    assert stamp()==before
    result=dict(cases=cases,shifts=shifts,reset_checked=True,source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Actual routine entry/fetch/load/store/return on native rotation slots; four wide SRAM words/addresses, GETK/LDIH, busy CALL exclusion at all indices and F-selected ALU operations. No chip inference.')
    destination=os.environ.get('TRIPWIRE_LANE_SLOT_RESULT')
    if destination:Path(destination+'-routines.json').write_text(json.dumps(result,indent=2)+'\n')
