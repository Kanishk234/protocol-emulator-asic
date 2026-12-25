"""Finite 8N1 RX clock-offset grid for issue #12 (frozen before execution).

This qualification is deliberately sparse, not a sustainable-throughput test.
The transmitter uses its own integer clocks/bit and an independent 8N1 peer;
the receiver is always configured to 1 Mbaud at a 50 MHz chip clock.  Phase is
an initial whole-core-clock offset, NOT analog/sub-cycle phase or CDC evidence.
The two stages are separated by at least 12 idle nominal bit periods, then a
known-good recovery transfer is sent without resetting the receiver.

Nominal rows are normative assertions; mismatched rows explore behavior and
classify observable data/status/recovery without treating a pass as a safe
maximum or requiring loss-free behavior outside the documented envelope.
The same row definitions and assessor are imported by the native test.
"""

from dataclasses import dataclass
import json

import pytest

from kernels import load_program
from protomodels import uart
from tripsim import Chip
from tripsim.isa import TAG_DATA, TAG_ERR


CORE_HZ = 50_000_000
BAUD = 1_000_000
NOMINAL_CPB = 50
PAYLOAD = (0x55, 0x96, 0x00, 0xFF)
RECOVERY = (0x69, 0xA6)
DRAIN_CLOCKS = 12 * NOMINAL_CPB
# Additional idle clocks after the waveform before the finite observation
# window closes. Native serial-host service is a distinct premise from model
# direct host FIFO service; this grid cannot claim equivalence of host timing.
POST_DRAIN_CLOCKS = 2 * NOMINAL_CPB


@dataclass(frozen=True)
class Row:
    cpb: int
    phase: int
    bad_stop: bool = False

    @property
    def case_id(self):
        return f"uart-rx-cpb{self.cpb}-offset{self.phase}-bad{int(self.bad_stop)}"

    @property
    def normative(self):
        return self.cpb == NOMINAL_CPB


# Freeze the exact roster, nominal requirements and exploratory scope now;
# no adaptive search or post-observation selection of a passing row.
ROWS = tuple(Row(cpb, phase) for cpb in range(47, 54) for phase in (0, 3)) + (
    Row(45, 1), Row(55, 1), Row(50, 0, True), Row(50, 3, True),
)


def sparse_wave(data, cpb, phase=0, bad_stop=False):
    """Generate whole-cycle pad levels; idle gaps isolate wire sampling.

    Independent encoder frames each byte with two idle bits on either side;
    bad-stop control corrupts byte index 1 only and supplies a return to idle.
    """
    wave = [1] * phase
    for i, byte in enumerate(data):
        wave.extend(uart.encode([byte], cpb, idle_bits=2,
                                bad_stop={0} if bad_stop and i == 1 else ()))
    return wave


def expected_tokens(data, bad_stop=False):
    return [(TAG_ERR, byte << 1) if bad_stop and i == 1 else (TAG_DATA, byte)
            for i, byte in enumerate(data)]


def assess(row, offered, recovery, flags_before, flags_after):
    """Exact ordered token oracle; all status flags must be observed and zero."""
    exp = expected_tokens(PAYLOAD, row.bad_stop)
    recovery_exp = expected_tokens(RECOVERY)
    flags_before, flags_after = list(flags_before), list(flags_after)
    offered, recovery = list(offered), list(recovery)
    # Distinguish correct wire-delivered tokens and sticky status; missing or
    # wrong tokens are not inferred to be overrun without explicit evidence.
    burst_exact = offered == exp
    recovery_exact = recovery == recovery_exp
    clean_status = flags_before == flags_after == [0] * 4
    passed = burst_exact and recovery_exact and clean_status
    return dict(case_id=row.case_id, normative=row.normative,
                configured_baud=BAUD, core_clock_hz=CORE_HZ,
                offered_clocks_per_bit=row.cpb, offered_baud=CORE_HZ / row.cpb,
                offered_baud_offset_percent=100 * (NOMINAL_CPB / row.cpb - 1),
                phase_offset_core_clocks=row.phase, bad_stop=row.bad_stop,
                idle_bits_between_frames=4, drain_clocks=DRAIN_CLOCKS,
                post_drain_clocks=POST_DRAIN_CLOCKS,
                expected=exp, observed=offered, expected_recovery=recovery_exp,
                observed_recovery=recovery, flags_after_probe=flags_before,
                flags_after_recovery=flags_after, burst_exact=burst_exact,
                recovery_exact=recovery_exact, clean_status=clean_status,
                classification="PASS" if passed else "FAIL")


def _run_stage(chip, wave):
    for level in wave:
        chip.ui_in = level
        chip.step()
    chip.ui_in = 1
    chip.run_for(DRAIN_CLOCKS + POST_DRAIN_CLOCKS)
    tokens = list(chip.host_out)
    chip.host_out.clear()
    # Match chip host register encoding: OVERRUN bit0, LATE bit1.
    flags = [int(p.flags["OVERRUN"]) | (int(p.flags["LATE"]) << 1) for p in chip.pins]
    return tokens, flags


@pytest.mark.parametrize("fire_period", [1, 2])
@pytest.mark.parametrize("row", ROWS, ids=lambda r: r.case_id)
def test_uart_clock_offset_model(row, fire_period):
    chip = Chip(lanes=1, fire_period=fire_period)
    chip.settle_inputs(ui=1)
    load_program(chip, "uart", BAUD=BAUD)
    wave = sparse_wave(PAYLOAD, row.cpb, row.phase, row.bad_stop)
    assert uart.decode(wave, row.cpb) == [(b, not (row.bad_stop and i == 1))
                                         for i, b in enumerate(PAYLOAD)]
    offered, flags_before = _run_stage(chip, wave)
    wave = sparse_wave(RECOVERY, NOMINAL_CPB)
    assert uart.decode(wave, NOMINAL_CPB) == [(b, True) for b in RECOVERY]
    recovery, flags_after = _run_stage(chip, wave)
    result = assess(row, offered, recovery, flags_before, flags_after)
    result.update(backend="tripsim", fire_period=fire_period,
                  service="direct host FIFO, depth16; drain after each finite stage")
    print("UART_ENVELOPE " + json.dumps(result, sort_keys=True))
    assert result["recovery_exact"], result
    if row.normative:
        assert result["classification"] == "PASS", result


def test_uart_envelope_oracle_negative_controls():
    row = Row(NOMINAL_CPB, 0)
    exp = expected_tokens(PAYLOAD)
    rec = expected_tokens(RECOVERY)
    flags = [0] * 4
    assert assess(row, exp, rec, flags, flags)["classification"] == "PASS"
    wrong_data = [(TAG_DATA, PAYLOAD[0] ^ 1)] + exp[1:]
    wrong_tag = [(TAG_ERR, PAYLOAD[0])] + exp[1:]
    for mutation in (wrong_data, wrong_tag, exp[:-1], exp + exp[:1], exp[::-1]):
        assert assess(row, mutation, rec, flags, flags)["classification"] == "FAIL"
    assert assess(row, exp, rec[:-1], flags, flags)["classification"] == "FAIL"
    assert assess(row, exp, rec, [0, 1, 0, 0], [0, 1, 0, 0])["classification"] == "FAIL"
    malformed = Row(NOMINAL_CPB, 0, True)
    assert assess(malformed, expected_tokens(PAYLOAD, True), rec, flags, flags)["classification"] == "PASS"
    assert assess(malformed, exp, rec, flags, flags)["classification"] == "FAIL"
