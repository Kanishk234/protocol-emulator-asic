"""Wide timed SHIFT prefixes and real configuration-restart release checks."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA,PAD,PinTb,encode,enum

ROOT=Path(__file__).resolve().parents[2]
INPUTS=['test_internal/pin/test_pin_long_periods.py','test_internal/pin/pinlib.py','test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt','spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+name for name in ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v','trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]


def stamp():return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in INPUTS}


@cocotb.test()
@cocotb.parametrize(period=[0xffffff,0xffff00,0xaaaaaa,0x555555])
async def test_wide_shift_prefix_restart(dut,period):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','shift'),idle=0,pin_a=pad,nbits=1,period=period))
    tb.send((DATA,3),at=10);await tb.until(270)
    assert tb.takes==[(10,DATA,3)]
    for clock in range(5,271):assert tb.line(pad,clock)==int(clock>=12),(period,clock,tb.line(pad,clock))
    await tb.write(encode(txmode=enum('txmode','level'),idle=0,pin_a=pad))
    await tb.until(tb.n+5)
    assert all(tb.line(pad,c)==0 for c in range(tb.n-3,tb.n+1))
    assert not tb.loads and all(not r['late'] and not r['ovr'] for r in tb.log)
    assert stamp()==before
    prefix=os.environ.get('TRIPWIRE_LONG_PERIOD_RESULT')
    if prefix:Path(prefix+f'-{period}.json').write_text(json.dumps(dict(full=bool(int(os.environ['FULL'])),period=period,checks=270,takes=tb.takes,source_sha256=before,
        simulator=cocotb.SIM_NAME,simulator_version=cocotb.SIM_VERSION,
        scope='270 checked finite prefix/restart pad observations. Long SHIFT burst not completed; no full-duration/rate or physical timing claim.'),indent=2)+'\n')
