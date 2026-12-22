"""Complete fractional CLK trains, 511-cycle state and extension backpressure."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import PAD,PinTb,ctrl,encode,enum

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_clock_boundaries.py','test_internal/pin/pinlib.py','test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt','spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
@cocotb.parametrize(period=[1025,1283,1537])
async def test_fractional_clock_extension_capacity(dut,period):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','clkgen'),idle=0,pin_a=pad,period=period))
    commands=[ctrl('CLK',count) for count in [255,255,1,255]];tb.send(*commands,at=10)
    start=11;cycles=766;end=start+(cycles*period)//256
    await tb.until(end+10)
    last_take=start+(509*period)//512+1
    assert tb.takes==[(clock,*command) for clock,command in zip([10,11,12,last_take],commands)],tb.takes
    actions={start+(half*period)//512:int(half%2==1) for half in range(1,2*cycles+1)}
    value=0
    for clock in range(5,end+11):
        value=actions.get(clock-1,value)
        assert tb.line(pad,clock)==value,(period,clock,tb.line(pad,clock),value)
    assert not tb.loads and all(not row['late'] and not row['ovr'] for row in tb.log)
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_CLOCK_BOUNDARY_RESULT')
    if prefix:Path(prefix+f'-{period}.json').write_text(json.dumps(dict(full=bool(int(os.environ['FULL'])),period=period,cycles=cycles,end=end,checks=end+6,takes=tb.takes,
        source_sha256=before,simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='Complete native fractional CLK waveform and extension capacity/backpressure, both parameter sets. No chip/physical or whole protocol timing claim.'),indent=2)+'\n')
