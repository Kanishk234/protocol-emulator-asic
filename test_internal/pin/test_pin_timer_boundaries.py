"""Checked full-unit carrier boundaries and wide pulse-prefix/restart behavior."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA,PAD,PinTb,encode,enum,level

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_timer_boundaries.py','test_internal/pin/pinlib.py',
    'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
    'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in [
    'trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
    'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
@cocotb.parametrize(carrier=[0xffffff,0xaaaaaa,0x555555,512])
async def test_wide_carrier_prefix(dut,carrier):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','level'),idle=0,pin_a=pad,carrier=carrier))
    tb.send(level(1),level(0,32),at=10)
    await tb.until(60)
    assert tb.takes==[(10,*level(1)),(11,*level(0,32))]
    # P-G26: transitions t+floor(k*CARRIER/512), ending at the cursor's
    # explicitly scheduled idle edge. Check every observed pad clock.
    actions={11:1,43:0}
    k=1
    while (k*carrier)//512<32:
        actions[11+(k*carrier)//512]=int(k%2==0);k+=1
    expected=0
    for clock in range(5,61):
        expected=actions.get(clock-1,expected)
        assert tb.line(pad,clock)==expected,(carrier,clock,tb.line(pad,clock),expected)
    assert not tb.loads and all(not r['late'] and not r['ovr'] for r in tb.log)
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_TIMER_RESULT')
    if prefix:Path(prefix+f'-carrier{carrier}.json').write_text(json.dumps(dict(kind='carrier',carrier=carrier,
        checks=56,takes=tb.takes,source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION),indent=2)+'\n')


@cocotb.test()
@cocotb.parametrize(ticks=[4095,4094,2730])
async def test_wide_pulse_prefix_and_restart(dut,ticks):
    assert int(os.environ['FULL'])==1
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','pulse'),idle=0,pin_a=pad,nbits=0,presc=255,
        sym0_first=1,sym0_t1=ticks,sym0_t2=ticks,sym1_first=1,sym1_t1=ticks,sym1_t2=ticks))
    tb.send((DATA,0),at=10)
    await tb.until(50)
    assert tb.takes==[(10,DATA,0)]
    for clock in range(5,51):assert tb.line(pad,clock)==int(clock>=12),(ticks,clock)
    # A host configuration rewrite restarts the unit; no wait for the long
    # symbol is assumed. This checks a finite prefix/restart, not its full end.
    await tb.write(encode(txmode=enum('txmode','level'),idle=0,pin_a=pad))
    await tb.until(tb.n+5)
    assert all(tb.line(pad,c)==0 for c in range(tb.n-3,tb.n+1))
    assert not tb.loads and all(not r['late'] and not r['ovr'] for r in tb.log)
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_TIMER_RESULT')
    if prefix:Path(prefix+f'-pulse{ticks}.json').write_text(json.dumps(dict(kind='pulse_prefix_restart',ticks=ticks,
        checks=50,takes=tb.takes,source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION),indent=2)+'\n')
