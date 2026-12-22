"""Replay existing pin oracles with a separate native activity collector.

No source test or driver is edited. The wrapper adds read-only observation and
requires every original full-unit case to complete before accepting its bins.
"""
import hashlib
import importlib
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, ReadOnly
import pinlib
from pinlib import S, CTRL, DATA

ROOT=Path(__file__).resolve().parents[2]
MODULE_CASE_COUNTS = {
    'test_pin_tx': 54,
    'test_pin_rx': 19,
    'test_pin_full': 4,
    'test_pin_bs': 3,
    'test_pin_bs_frame': 6,
    'test_pin_bs_tx': 5,
    'test_pin_bs_b3': 14,
    'test_pin_event_phase_reset': 1,
}
HITS=dict(tx_ops=set(),rx_modes=set(),linked_edges=set(),events=set())
COMPLETED=[]
INPUTS=sorted(set(['spec/tripwire.yaml','scripts/ci/promoted_rtl.vlt']+
    [str(p.relative_to(ROOT)) for folder in ['src','tools','test_internal/pin']
     for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ['.py','.v','.vh']]+
    ['test_internal/pin/Makefile']))
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}


def cfg(raw,name):
    bit,width,_=S.PIN_CFG_FIELDS[name]
    return raw >> bit & ((1<<width)-1)


class ObservedPinTb(pinlib.PinTb):
    async def start(self,*args,**kwargs):
        await super().start(*args,**kwargs)
        cocotb.start_soon(self.collect())

    async def collect(self):
        d=self.dut
        last_shift=None
        while True:
            await FallingEdge(d.clk)
            await ReadOnly()
            if not int(d.rst_n.value) or not int(d.live.value):
                last_shift=None
                continue
            raw=int(d.cfg.value)
            mode=cfg(raw,'rxmode')
            if int(d.tx_take.value) and int(d.tx_tag.value)==CTRL:
                data=int(d.tx_data.value)
                code=data >> 12
                bitsync=(cfg(raw,'txmode')==S.PIN_CFG_ENUMS['txmode']['bitsync'] or
                         mode==S.PIN_CFG_ENUMS['rxmode']['bitsync'])
                for name,value in S.PIN_CMD.items():
                    if code!=value:continue
                    if bitsync:
                        meaningful=(name in {'FRAME','LINE','JAM','SYNC'} or
                            name=='SETN' and bool(data & 32) or
                            name=='WAIT' and bool(data & 2))
                    else:
                        meaningful=name not in {'FRAME','LINE','JAM'}
                        if name=='CLK':
                            meaningful=(cfg(raw,'txmode')==S.PIN_CFG_ENUMS['txmode']['clkgen']
                                        and bool(data & 255))
                    if meaningful:HITS['tx_ops'].add(name)
            if mode==S.PIN_CFG_ENUMS['rxmode']['off']:
                HITS['rx_modes'].add('off')
            if int(d.rx_ld.value) and int(d.rx_tok.value) >> 16==DATA:
                for name,value in S.PIN_CFG_ENUMS['rxmode'].items():
                    if mode==value:HITS['rx_modes'].add(name)
                if mode==S.PIN_CFG_ENUMS['rxmode']['linked_rx']:
                    HITS['linked_edges'].add('fall' if cfg(raw,'rx_edge') else 'rise')
                if mode==S.PIN_CFG_ENUMS['rxmode']['shift_rx']:
                    if last_shift is not None and last_shift[1]==raw and cfg(raw,'autorearm'):
                        delta=self.n-last_shift[0]
                        if 0 < (delta<<8) <= cfg(raw,'period')*cfg(raw,'rx_nbits')+256:
                            HITS['events'].add('autorearm_back_to_back')
                    last_shift=(self.n,raw)
            if int(d.we.value):last_shift=None
            if int(d.late.value):HITS['events'].add('late')
            if int(d.overrun.value):HITS['events'].add('overrun')
            if cfg(raw,'stretch') and int(d.u_unit.u_tx.p_sw.value):
                HITS['events'].add('stretch_wait')


CASES=[]
for name, expected_count in MODULE_CASE_COUNTS.items():
    module=importlib.import_module(name)
    module.PinTb=ObservedPinTb
    start=len(CASES)
    for value in vars(module).values():
        if isinstance(value,cocotb._decorators.Test) and value.module==name:
            CASES.append(value)
        elif isinstance(value,cocotb._decorators.Parameterized) and value.test_template.module==name:
            CASES.extend(value.generate_tests())
    if len(CASES)-start != expected_count:
        raise ValueError(f'Review changed native pin oracle inventory: {name}')
if any(case.skip or case.expect_fail or case.expect_error for case in CASES):
    raise ValueError('Native pin oracle inventory contains a skipped or expected failure case')


def wrap(case):
    async def observed(dut):
        await case.func(dut)
        COMPLETED.append(case.fullname)
    return cocotb.test(name=case.name)(observed)


for i,case in enumerate(CASES):
    globals()[f'observed_{i}']=wrap(case)
# Avoid also discovering the final loop's original Test through module globals.
del case,value


@cocotb.test(stage=99)
async def test_accept_native_pin_bins(dut):
    assert os.environ.get('FULL')=='1','Full-unit closure requires FULL=1'
    assert len(COMPLETED)==len(CASES) and len(set(COMPLETED))==len(CASES)
    expected=dict(tx_ops=set(S.PIN_CMD),rx_modes=set(S.PIN_CFG_ENUMS['rxmode']),
        linked_edges={'rise','fall'},events={'late','overrun','stretch_wait','autorearm_back_to_back'})
    missing={name:sorted(domain-HITS[name]) for name,domain in expected.items()}
    assert not any(missing.values()),missing
    assert HASHES=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in INPUTS}
    report=dict(scope=f'Read-only native pin activity during all {len(CASES)} full-unit '
        'oracle cases; final case verifies every runtime bin. RX overrun is observed '
        'in addition to the channel pressure bins. No full Phase 4 coverage claim.',
        source_sha256=HASHES,completed_oracles=COMPLETED,
        groups={name:dict(hit=len(HITS[name]),total=len(domain),missing=missing[name],
                         hit_bins=sorted(HITS[name])) for name,domain in expected.items()},
        phase4_gate_complete=False)
    Path(os.environ['TRIPWIRE_PIN_FUNCTIONAL_RESULT']).write_text(json.dumps(report,indent=2)+'\n')
