"""Native counterpart to the frozen Issue #12 SPI target envelope roster.

Run via the ordinary chip harness, e.g. make -C test_internal/chip
COCOTB_TEST_MODULES=test_envelope_spi SIM=icarus (or SIM=verilator).
The external peer drives the real protocol pads and uses the real host SPI
poll and push service; no internal forcing or changes to production firmware.
"""

import json

import cocotb
from cocotb.triggers import ClockCycles

from chiplib import HM, TAGS, Wire, load, start
from kernels.tests.test_envelope_spi import (CASES, CORE_HZ, WirePeer, enforce,
                                              frames, inspect, pad_schedule)


async def native_frame(pins, frame):
    await pins.push(frame.miso, TAGS["DATA"])
    await ClockCycles(pins.d.clk, 100)
    peer = WirePeer(frame)

    def environment(uo, uout, uoe, bus):
        sck, mosi, cs = peer.step(bus & 1, uoe & 1)
        return {0: mosi, 1: sck, 2: cs}, None

    wire = Wire(pins, environment, {
        "mosi": lambda u, b: pins.ui & 1,
        "sck": lambda u, b: pins.ui >> 1 & 1,
        "cs": lambda u, b: pins.ui >> 2 & 1,
        "miso": lambda u, b: b & 1,
    })
    tokens = []
    empty = 0
    # Bounded drain after the final deselect; three empty polls ensures no
    # late/duplicate token is silently ignored. Host polling itself costs real
    # chip clocks, distinct from direct register-level model draining.
    for _ in range(100):
        token = await pins.pop()
        if token is None and peer.done:
            empty += 1
        elif token is not None:
            tokens.append(token)
            empty = 0
        if peer.done and empty >= 3:
            break
    else:
        raise AssertionError("SPI envelope transaction or bounded host drain incomplete")
    wire.stop()
    # Independent observation of actual source-side pad transitions confirms
    # the requested number of clocks, CS selection, and MOSI bit sequence.
    rec = wire.rec
    driven_mosi = [rec["mosi"][i] for i in range(1, len(rec["sck"]))
                   if rec["cs"][i] == 0 and rec["sck"][i] == 1 and rec["sck"][i-1] == 0]
    flags = await pins.read(HM["unit_flags"], 2)
    row = inspect(frame, peer, tokens, flags)
    assert driven_mosi == row["offered_mosi_bits"], ("stimulus mismatch", driven_mosi, row)
    # Compare the entire driven schedule independently of the peer sampler.
    # Wire records before applying each new level, hence the initial idle.
    actual = list(zip(rec["sck"], rec["mosi"], rec["cs"]))
    schedule = pad_schedule(frame)
    assert actual[1:1+len(schedule)] == schedule, "actual pad timing differs from frozen schedule"
    row["observed_mosi_bits"] = driven_mosi
    row["observed_pad_schedule_exact"] = True
    row["service_end_clocks"] = wire.clocks
    return row


@cocotb.test()
@cocotb.parametrize(case=list(CASES))
async def test_native_spi_target_envelope(dut, case):
    p = await start(dut, ui=4, uio=255)
    await load(p, "spi_target", MISO_EDGE=case.edge)
    probe, recovery = [await native_frame(p, frame) for frame in frames(case)]
    dut._log.info("SPI_ENVELOPE %s", json.dumps(dict(backend=cocotb.SIM_NAME, case=case.name,
                  core_hz=CORE_HZ, edge=case.edge, intent=case.intent,
                  sck_low_clocks=case.low, sck_high_clocks=case.high,
                  cs_setup_clocks=case.lead, probe=probe, recovery=recovery,
                  service="real stock host SPI polling, one response prequeued per transaction"),
                  sort_keys=True))
    enforce(case, probe, recovery)
