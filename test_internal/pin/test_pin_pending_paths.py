"""Native P3/P4/P18/P32 pending actions and bounded cursor backpressure."""
import hashlib
import json
import os
from pathlib import Path
import cocotb
from pinlib import DATA, PAD, PinTb, ctrl, encode, enum, level

ROOT=Path(__file__).resolve().parents[2]
SOURCES=['test_internal/pin/test_pin_pending_paths.py','test_internal/pin/pinlib.py',
        'test_internal/pin/tb_pin.v','test_internal/pin/Makefile','scripts/ci/promoted_rtl.vlt',
        'spec/tripwire.yaml','tools/tripwire_spec.py']+['src/'+n for n in
        ['trw_pin_cfg.v','trw_pin_io.v','trw_pin_tx.v','trw_pin_rx.v','trw_pin_bs.v',
         'trw_pin_unit.v','trw_defs.vh','trw_assert.vh']]

def stamp():return {n:hashlib.sha256((ROOT/n).read_bytes()).hexdigest() for n in SOURCES}

def receipt(name,before,**observations):
    assert stamp()==before,'Pending-path test inputs changed'
    prefix=os.environ.get('TRIPWIRE_PIN_REMAINING_RESULT')
    if prefix:
        Path(prefix+'-'+name+'.json').write_text(json.dumps(dict(source_sha256=before,
            full=bool(int(os.environ['FULL'])),simulator=cocotb.SIM_NAME,
            simulator_version=cocotb.SIM_VERSION,**observations),indent=2)+'\n')

@cocotb.test()
@cocotb.parametrize(order=[0,1])
async def test_future_shift_and_rx_restart(dut,order):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','shift'),idle=0,pin_a=pad,
        period=3*256,nbits=15,order=order))
    # SYNC anchors11, GAP20 moves to31; DATA is admitted at12 but starts31.
    tb.send(ctrl('SYNC'),ctrl('GAP',20),(DATA,65535),at=10)
    await tb.until(90)
    assert [t for t,tag,value in tb.takes]==[10,11,12],tb.takes
    assert all(tb.line(pad,n)==int(32<=n<=79) for n in range(5,91))
    # Future SETN rx executes at111, then a second at131; both respect P3.
    # Native manual samples independently establish the actual RX word length.
    tb.send(ctrl('SYNC'),ctrl('GAP',10),ctrl('SETN',32+16),
        ctrl('GAP',20),ctrl('SETN',32),at=100)
    await tb.until(140)
    assert [t for t,tag,value in tb.takes[3:]]==[100,101,102,110,111],tb.takes
    tb.send(*[ctrl('SAMPLE') for _ in range(16)],at=150)
    await tb.until(180)
    assert len(tb.loads)==1 and tb.loads[0][1:]==(DATA,0),tb.loads
    assert not any(r['late'] or r['ovr'] for r in tb.log)
    receipt('pending'+str(order),before,order=order,takes=tb.takes,publications=tb.loads,
        shift_start_edge=31,shift_end_edge=79,restart_edges=[111,131],
        scope='Finite native future SHIFT and ordered RX restart, exact pad waveform and sixteen manual samples yielding one word. No chip timing or unbounded claim.')

@cocotb.test()
async def test_cursor_future_horizon_backpressure(dut):
    before=stamp();tb=PinTb(dut);pad=PAD['uo0']
    await tb.start(encode(txmode=enum('txmode','level'),idle=0,pin_a=pad))
    # Nine GAPs target36866. P32 admits the last only within32768 ticks.
    tb.send(ctrl('SYNC'),*[ctrl('GAP',4095) for _ in range(9)],ctrl('SYNC'),level(1),at=10)
    await tb.until(4120)
    expected=[10]+list(range(11,19))+[4098,4099,4100]
    assert [t for t,tag,value in tb.takes]==expected,(tb.takes,expected)
    # SYNC at4099 anchors4100; LEVEL at4100 acts at earliest edge4101.
    assert all(tb.line(pad,n)==int(n>=4102) for n in range(5,4121))
    assert not tb.loads and not any(r['late'] or r['ovr'] for r in tb.log)
    receipt('horizon',before,takes=tb.takes,future_target=36866,horizon_ticks=32768,
        first_admissible_clock=4098,
        scope='Finite native P32 exact signed-horizon backpressure and SYNC/LEVEL recovery. No chip or unbounded claim.')
