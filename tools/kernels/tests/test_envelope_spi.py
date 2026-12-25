"""Issue #12: generic mode-0 SPI target timing and recovery witnesses.

Frozen roster and independent wire scoreboard, also consumed by the native
chip test. The model's direct HOST_OUT drain is explicitly not equivalent to
physical host SPI capacity. Every transaction offers at most one full byte;
CS is held low after the last falling edge and high between transactions for
1024 clocks each so the native host has time to remove the CS/data markers.
No tested point establishes an unrestricted throughput or analog limit.
"""

from dataclasses import dataclass
import json

import pytest

from kernels import spi_target
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_EVENT
from tripwire_spec import HOST_MAP


PRE_IDLE = 64
CS_HOLD = 1024
CS_GAP = 1024
CORE_HZ = 50_000_000


@dataclass(frozen=True)
class Case:
    name: str
    edge: str
    lead: int
    low: int
    high: int
    # STRICT: exact positive expectation; NEGATIVE: deliberately short CS
    # must show MISO corruption while MOSI/event/flags are still correct;
    # EXPLORE: record whether the exact nominal oracle holds, not a safe claim.
    intent: str
    abort_bits: int = 0


# Declared before either backend is run. All timings are integral core cycles,
# mode 0, MSB first, 8-bit words. RISE/FALL refer to the firmware MISO update
# edge, not to a different SPI mode. Asymmetry rows are discovery, not signed-
# off limits. All rows use one isolated byte and a post-case valid transaction.
CASES = (
    Case("lead2_rise", "rise", 2, 25, 25, "NEGATIVE"),
    Case("lead3_rise", "rise", 3, 25, 25, "STRICT"),
    Case("lead4_rise", "rise", 4, 25, 25, "STRICT"),
    Case("lead4_fall", "fall", 4, 25, 25, "STRICT"),
    Case("rise_low2_high6", "rise", 4, 2, 6, "EXPLORE"),
    Case("rise_low6_high2", "rise", 4, 6, 2, "EXPLORE"),
    Case("rise_low3_high3", "rise", 4, 3, 3, "EXPLORE"),
    Case("fall_low2_high6", "fall", 4, 2, 6, "EXPLORE"),
    Case("fall_low6_high2", "fall", 4, 6, 2, "EXPLORE"),
    Case("fall_low4_high4", "fall", 4, 4, 4, "EXPLORE"),
    Case("abort1", "rise", 4, 25, 25, "STRICT", 1),
    Case("abort4", "rise", 4, 25, 25, "STRICT", 4),
    Case("abort7", "rise", 4, 25, 25, "STRICT", 7),
)


@dataclass(frozen=True)
class Frame:
    mosi: int
    miso: int
    bits: int
    lead: int
    low: int
    high: int


def frames(case):
    first = Frame(0xF0 if case.abort_bits else 0xA5,
                  0x96 if case.abort_bits else 0x5A,
                  case.abort_bits or 8, case.lead, case.low, case.high)
    # Separate caller offer, without reset/reload or flag clearing. Recovery is
    # deliberately at the known slow timing and requires a fresh MISO byte.
    recovery = Frame(0xC3, 0x69, 8, 4, 25, 25)
    return first, recovery


def bit_prefix(value, count):
    return [(value >> shift) & 1 for shift in range(7, 7 - count, -1)]


def pad_schedule(frame):
    """Pure mode-0 source: tuple of (SCK, MOSI, CS) per core clock."""
    seq = [(0, 0, 1)] * PRE_IDLE
    bits = bit_prefix(frame.mosi, frame.bits)
    for n, bit in enumerate(bits):
        seq += [(0, bit, 0)] * (frame.lead if n == 0 else frame.low)
        seq += [(1, bit, 0)] * frame.high
    # CS low, SCK idle: native host can drain the complete-byte marker
    # before the deselect marker is offered. For abort rows this leaves an
    # incomplete word until CS actually rises, never pretending it is a byte.
    seq += [(0, bits[-1], 0)] * CS_HOLD
    seq += [(0, 0, 1)] * CS_GAP
    return seq


class WirePeer:
    """Independent edge sampler: use MISO just before applying new SCK.

    A step samples wire levels/OE at the current tick and returns the next
    pad drive. The model applies it before chip.step(); chiplib.Wire applies
    on FallingEdge. Integer-cycle placement only, not analog sample margins.
    """

    def __init__(self, frame):
        self.schedule = pad_schedule(frame)
        self.index = 0
        self.prev = (0, 0, 1)
        self.miso_bits = []
        self.sample_oe = []
        self.oe_run = self.oe_max = 0

    @property
    def done(self):
        return self.index >= len(self.schedule)

    def step(self, miso, oe):
        self.oe_run = self.oe_run + 1 if self.prev[2] and oe else 0
        self.oe_max = max(self.oe_max, self.oe_run)
        nxt = self.schedule[self.index] if not self.done else (0, 0, 1)
        if not nxt[2] and nxt[0] and not self.prev[0]:
            self.miso_bits.append(int(bool(miso)))
            self.sample_oe.append(int(bool(oe)))
        self.prev = nxt
        self.index += 1
        return nxt


def exact_expected(frame):
    return [(TAG_EVENT, 0)] + ([(TAG_DATA, frame.mosi)] if frame.bits == 8 else []) + [(TAG_EVENT, 1)]


def inspect(frame, peer, tokens, flags):
    """One oracle for both backends; retain raw event timestamps in receipts."""
    ledger = [(t, (d >> 15) if t == TAG_EVENT else d) for t, d in tokens]
    event_times = [d & 0x7fff for t, d in tokens if t == TAG_EVENT]
    cs_duration = sum(1 for _, _, cs in peer.schedule if not cs)
    event_duration = ((event_times[1] - event_times[0]) & 0x7fff
                      if len(event_times) == 2 else None)
    checks = dict(
        mo_ledger=ledger == exact_expected(frame),
        cs_ticks=event_duration == cs_duration,
        mi_bits=peer.miso_bits == bit_prefix(frame.miso, frame.bits),
        mi_driven=peer.sample_oe == [1] * frame.bits,
        deselected_release=peer.oe_max <= 3,
        zero_unit_flags=flags == [0, 0],
    )
    return dict(classification="PASS" if all(checks.values()) else "FAIL",
                check=checks, offer_bits=frame.bits, tx_byte=frame.miso,
                input_byte=frame.mosi, offered_mosi_bits=bit_prefix(frame.mosi, frame.bits),
                sample_miso_bits=peer.miso_bits, sampled_miso_oe=peer.sample_oe,
                expected_tokens=exact_expected(frame), host_tokens=tokens,
                cs_duration_clocks=cs_duration, event_delta_clocks=event_duration,
                flags=flags, max_deselected_oe_clocks=peer.oe_max)


def enforce(case, probe, recovery):
    assert recovery["classification"] == "PASS", (case.name, "recovery", recovery)
    if case.intent == "STRICT":
        assert probe["classification"] == "PASS", (case.name, probe)
    elif case.intent == "NEGATIVE":
        # Detect a deliberately too-short CS setup. Do not pass the envelope
        # row merely because the test successfully demonstrates the failure.
        assert not probe["check"]["mi_bits"], (case.name, "negative not detected", probe)
        assert all(v for k, v in probe["check"].items() if k not in {"mi_bits", "mi_driven"}), probe
    else:
        assert case.intent == "EXPLORE"


def model_frame(chip, frame):
    chip.host_push(frame.miso)
    chip.run_for(100)  # same explicit prequeue settling premise as native
    peer = WirePeer(frame)
    tokens = []
    while not peer.done:
        _, uio, oe = chip.outputs()
        sck, mosi, cs = peer.step((uio & 1) if (oe & 1) else 1, oe & 1)
        chip.ui_in = mosi | sck << 1 | cs << 2
        chip.step()
        # Model-only direct register-level service, one token at each clock.
        if chip.host_out:
            tokens.append(chip.host_out.popleft())
    flags = [chip.host_read(HOST_MAP["unit_flags"][0] + i) for i in range(2)]
    return inspect(frame, peer, tokens, flags)


@pytest.mark.parametrize("fire_period", [1, 2])
@pytest.mark.parametrize("case", CASES, ids=lambda c: c.name)
def test_spi_target_envelope_model(case, fire_period):
    chip = Chip(fire_period=fire_period)
    chip.settle_inputs(ui=4)
    spi_target.load(chip, miso_edge=case.edge)
    probe, recovery = [model_frame(chip, frame) for frame in frames(case)]
    print("SPI_ENVELOPE " + json.dumps(dict(backend="tripsim", case=case.name,
          core_hz=CORE_HZ, model_fire_period=chip.lanes[0].fire_period,
          edge=case.edge, intent=case.intent,
          sck_low_clocks=case.low, sck_high_clocks=case.high,
          cs_setup_clocks=case.lead, probe=probe, recovery=recovery,
          service="one direct HOST_OUT token per core clock"), sort_keys=True))
    enforce(case, probe, recovery)


@pytest.mark.parametrize("fault", ["corrupt", "missing", "duplicate", "reorder", "flag"])
def test_spi_envelope_oracle_negative_controls(fault):
    frame = frames(CASES[2])[0]
    peer = WirePeer(frame)
    peer.miso_bits = bit_prefix(frame.miso, frame.bits)
    peer.sample_oe = [1] * frame.bits
    duration = sum(1 for _, _, cs in peer.schedule if not cs)
    tokens = [(TAG_EVENT, 1), (TAG_DATA, frame.mosi), (TAG_EVENT, 0x8000 | (1 + duration))]
    flags = [0, 0]
    assert inspect(frame, peer, tokens, flags)["classification"] == "PASS"
    if fault == "corrupt":
        tokens[1] = (TAG_DATA, frame.mosi ^ 1)
    elif fault == "missing":
        del tokens[1]
    elif fault == "duplicate":
        tokens.insert(1, tokens[1])
    elif fault == "reorder":
        tokens[0], tokens[1] = tokens[1], tokens[0]
    elif fault == "flag":
        flags[0] = 1
    assert inspect(frame, peer, tokens, flags)["classification"] == "FAIL"
