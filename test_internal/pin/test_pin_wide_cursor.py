"""Wide timed LEVEL/GAP delays with prescaled prefix, execution and restart checks."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import PAD,PinTb,ctrl,encode,enum,level

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_wide_cursor.py','test_internal/pin/pinlib.py','test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt','spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
@cocotb.parametrize(kind=['level','gap'],pattern=[0,1,2,3])
async def test_prescaled_cursor_and_restart(dut,kind,pattern):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    delays=[2047,1365,682,1] if kind=='level' else [4095,2730,1365,1];delay=delays[pattern]
    await tb.start(encode(txmode=enum('txmode','level'),idle=0,pin_a=pad,presc=255))
    tokens=[level(1),level(0,delay)] if kind=='level' else [level(1),ctrl('GAP',delay),level(0)]
    tb.send(*tokens,at=10);await tb.until(300)
    assert tb.takes==[(10+i,*token) for i,token in enumerate(tokens)]
    # PRESC=255 gives 256-clock ticks. Delay=1 completes inside this run;
    # larger delays are deliberately observed as finite pending prefixes.
    falling_edge=11+delay*256
    for clock in range(5,301):assert tb.line(pad,clock)==int(12<=clock<=falling_edge),(kind,delay,clock)
    await tb.write(encode(txmode=enum('txmode','level'),idle=0,pin_a=pad));await tb.until(tb.n+5)
    assert all(tb.line(pad,c)==0 for c in range(tb.n-3,tb.n+1))
    assert not tb.loads and all(not row['late'] and not row['ovr'] for row in tb.log)
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_CURSOR_RESULT')
    if prefix:Path(prefix+f'-{kind}{pattern}.json').write_text(json.dumps(dict(full=bool(int(os.environ['FULL'])),kind=kind,pattern=pattern,delay=delay,checks=300,takes=tb.takes,source_sha256=before,
        simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Finite native prescaled cursor waveforms/restart. Delay1 completes; larger LEVEL/GAP delays are prefixes, not complete duration or physical timing evidence.'),indent=2)+'\n')
