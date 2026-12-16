"""Tripc binding applied to the actual multicast fabric, with a slow observer."""
import cocotb

from test_chan import CONS, HOST_IN, Harness
from tripc import compile_text


@cocotb.test()
async def test_required_delivery_multicast(dut):
    h = await Harness.start(dut)
    image, _ = compile_text("""program two_readers
connect L0.I0 <- HOST_IN require_delivery
connect L1.I0 <- HOST_IN tap
""")
    for port, producer, mode, accept in image["connect"]:
        assert producer == "HOST_IN"
        await h.connect(CONS.index(port), HOST_IN, tap=mode == "tap", accept=accept)
    required, observer = map(CONS.index, ("L0.I0", "L1.I0"))
    assert (await h.clock(load={HOST_IN: 0x11}))["load"] == [(HOST_IN, 0x11)]
    r = await h.clock(load={HOST_IN: 0x22}, take=1 << required)
    assert not r["load"]  # Offered replacement is rejected even on take edge.
    assert r["take"] == [(required, 0x11)]
    assert (await h.clock(load={HOST_IN: 0x22}))["load"] == [(HOST_IN, 0x22)]
    r = await h.clock(take=(1 << required) | (1 << observer))
    assert r["take"] == [(required, 0x22), (observer, 0x22)]
    assert h.m.dropped[required] == 0 and h.m.dropped[observer] == 1
    assert not (await h.clock(take=(1 << required) | (1 << observer)))["take"]
