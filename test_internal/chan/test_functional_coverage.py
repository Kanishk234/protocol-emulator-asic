"""Count subscriber topology only when native RTL accepts a real token."""
import hashlib
import itertools
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, ReadOnly
from test_chan import Harness, HOST_IN, NC, SRC, subscribers_of

ROOT=Path(__file__).resolve().parents[2]


async def monitor(dut, hits, events):
    previous=None
    while True:
        await FallingEdge(dut.clk)
        await ReadOnly()
        if not int(dut.rst_n.value):
            previous=None
            continue
        state=int(dut.port_state.value)
        blocking=taps=0
        for c in range(NC):
            config=state >> (10*c) & 1023
            sel=config >> 2 & 15
            if config & 1 and sel < len(SRC[c]) and SRC[c][sel]==HOST_IN:
                if config & 2: taps+=1
                else: blocking+=1
        if int(dut.load.value) >> HOST_IN & 1:
            hits.add((blocking,taps))
        if (int(dut.load_req.value) >> HOST_IN & 1 and
                not (int(dut.free.value) >> HOST_IN & 1)):
            events.add('producer_stall')
        dropped=int(dut.dropped.value)
        if previous is not None:
            for c in range(NC):
                if (dropped >> (8*c) & 255) > (previous >> (8*c) & 255):
                    events.add('tap_drop')
        previous=dropped


@cocotb.test()
async def test_runtime_channel_bins(dut):
    inputs=['src/trw_chan_prod.v','src/trw_chan_port.v','src/trw_fabric.v',
        'src/trw_defs.vh','src/trw_assert.vh','spec/tripwire.yaml','tools/tripwire_spec.py',
        'test_internal/chan/Makefile','test_internal/chan/tb_chan.v',
        'test_internal/chan/test_chan.py','test_internal/chan/test_functional_coverage.py']
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    hits,events=set(),set()
    task=cocotb.start_soon(monitor(dut,hits,events))
    domain=set(itertools.product(range(5),range(3)))
    for index,(blocking,taps) in enumerate(sorted(domain)):
        h=await Harness.start(dut,clock=index==0)
        ports=subscribers_of(HOST_IN)
        assert len(ports)>=blocking+taps
        for c in ports[:blocking]: await h.connect(c,HOST_IN)
        for c in ports[blocking:blocking+taps]: await h.connect(c,HOST_IN,tap=True)
        await h.clock(load={HOST_IN:0x35})
        await h.clock(load={HOST_IN:0x53})  # block or overwrite unread taps
        await h.clock(take=sum(1<<c for c in ports[:blocking]))
        await h.clock(load={HOST_IN:0xA5})
        await h.clock()
    task.cancel()
    assert hits==domain,(domain-hits)
    assert events=={'producer_stall','tap_drop'},events
    assert hashes=={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in inputs}
    report=dict(scope='Native accepted HOST_IN loads across all 0-4 blocking / 0-2 tap '
        'topologies, actual producer stalls and tap counter increments. Harness checks '
        'all native channel outputs every clock. RX overrun is a separate pin-unit obligation.',
        source_sha256=hashes,topology=dict(hit=len(hits),total=len(domain),missing=[]),
        events=sorted(events),phase4_gate_complete=False)
    Path(os.environ['FUNCTIONAL_COVERAGE_JSON']).write_text(json.dumps(report,indent=2)+'\n')
