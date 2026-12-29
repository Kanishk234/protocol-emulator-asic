"""Adjacent sampled I2C target recovery profiles; shared native/model case contract.

All timing is in 20 ns ideal digital core clocks. This is NOT electrical
conformance, arbitrary phase, target stretching, or simultaneous traffic.
The frozen nominal examples are existing directed anchors. New adjacent
high/low and initial idle offsets are explicitly exploratory before any run.
P6 is an RTL elaboration option, not represented by the software model.
"""
from dataclasses import dataclass
import json

import pytest
import tripc
from kernels import PROGRAMS
from protomodels.i2c_recovery import RecoveryController
from tripsim import Chip


@dataclass(frozen=True)
class Case:
    name: str
    program: str
    period: int
    high: int
    phase: int
    kind: str
    bits: int
    restart: bool
    idle: int | None
    expectation: str  # strict-pass, known-legacy-loss, exploratory


LEGACY = 'i2c_target_eeprom'
GUARD = 'i2c_target_eeprom_guard'

# Freeze before the first run: all adjacent points are legal Fm+ digital
# bit periods at 50 MHz (low >=25, high >=13, total >=50).
# Offsets denote extra whole idle clocks, not analog clock phase.
DEFAULT_CASES = (
    Case('legacy_partial_anchor', LEGACY, 50, 13, 0, 'address', 6, False, None, 'strict-pass'),
    Case('late_stop_anchor', LEGACY, 50, 13, 0, 'address', 7, False, 0, 'strict-pass'),       # the answer fence of U1 (P46)
    Case('late_write_anchor', LEGACY, 50, 13, 0, 'write', 7, False, 0, 'strict-pass'),
    Case('late_adjacent_low', LEGACY, 51, 13, 1, 'address', 7, False, 0, 'exploratory'),
    Case('late_adjacent_high', LEGACY, 51, 26, 2, 'write', 7, False, 0, 'exploratory'),
    Case('guard_late_stop_anchor', GUARD, 50, 13, 0, 'address', 7, False, 0, 'strict-pass'),
    Case('guard_late_write_anchor', GUARD, 50, 25, 3, 'write', 7, False, 0, 'strict-pass'),
    Case('legacy_adjacent_low', LEGACY, 51, 13, 1, 'address', 6, False, None, 'exploratory'),
    Case('legacy_adjacent_high', LEGACY, 51, 26, 2, 'write', 6, False, None, 'exploratory'),
    Case('guard_adjacent_low', GUARD, 51, 13, 1, 'address', 7, False, 0, 'exploratory'),
    Case('guard_adjacent_high', GUARD, 51, 26, 2, 'write', 7, False, 0, 'exploratory'),
    Case('guard_adjacent_restart', GUARD, 52, 14, 3, 'write', 7, True, 0, 'exploratory'),
    Case('guard_adjacent_restart_high', GUARD, 52, 27, 0, 'address', 7, True, 0, 'exploratory'),
)

# A build without the fence, as in v1.1.0: the control, in which the next message must be lost
NO_FENCE_CASES = (
    Case('no_fence_late_stop', LEGACY, 50, 13, 0, 'address', 7, False, 0, 'known-legacy-loss'),
    Case('no_fence_late_write', LEGACY, 50, 13, 0, 'write', 7, False, 0, 'known-legacy-loss'),
    Case('no_fence_adjacent_low', LEGACY, 51, 13, 1, 'address', 7, False, 0, 'exploratory'),
    Case('no_fence_adjacent_high', LEGACY, 51, 26, 2, 'write', 7, False, 0, 'exploratory'),
)


class RecoveryProbe(RecoveryController):
    """Same independent controller plus post-recovery wrong-address and good read.

    Keep the original failed-recovery control unchanged; for all success
    contracts, check that 0x51 NACKs and 0x50 still returns the expected byte
    with no reset/reload. The added operations are frozen, not inferred from DUT.
    """

    def __init__(self, case):
        super().__init__(case.kind, case.bits, period=case.period,
                         high=case.high, restart=case.restart,
                         idle_clocks=case.idle,
                         initial_idle_clocks=case.phase)
        self.case = case
        self.verify_ack_start = None
        self.stale_first_address = 0
        self.pad_faults = []

    def _run(self):
        # Capture the original recovery generator's complete expected reads;
        # check the post-recovery transaction separately in the exact ledger.
        yield from super()._run()
        if self.case.expectation != 'known-legacy-loss':
            self.stage = 'post_recovery'
            self.ops = [('read', 0x51, 1), ('random_read', 0x50, 0x20, 1)]
            # Call the base MemoryController rather than restarting the seed.
            yield from super(RecoveryController, self)._run()

    def observe(self, scl, sda, outputs, enables):
        if enables & 2 or enables & outputs & 1:
            if len(self.pad_faults) < 8:
                self.pad_faults.append((self.clocks, outputs & 3, enables & 3))
        if self.stage == 'verify':
            if self.verify_ack_start is None:
                self.verify_ack_start = len(self.ack_records)
            # Before first verify ACK window, a target actively driving SDA
            # low while controller releases it during SCL high is stale data.
            if (len(self.ack_records) == self.verify_ack_start and
                    self._ack_window is None and scl and self.sda and
                    not sda and enables & 1):
                self.stale_first_address += 1


def expected_log(case):
    """Exact transaction ledger, independent of observed peer or DUT output."""
    start, stop = ('START',), ('STOP',)
    def w(*values):
        return [('W', value, True) for value in values]
    seed = [start, *w(0xA0, 0x20, 0x12, 0xA5, 0, 0xFF), stop]
    interrupt = [start, *(w(0xA0, 0x20) if case.kind == 'write' else [])]
    first = 0x12 if case.kind != 'write' or case.bits < 7 else (0x67 if case.restart else 0x66)
    control = [*seed, *interrupt]
    if not case.restart:
        control.append(stop)
    if case.expectation == 'known-legacy-loss':
        return [*control, start, ('W', 0xA0, False), stop]
    return [*control, start, *w(0xA0, 0x20), start, *w(0xA1),
            ('R', first, True), ('R', 0xA5, True), ('R', 0, True),
            ('R', 0xFF, False), stop,
            start, ('W', 0xA3, False), stop,
            start, *w(0xA0, 0x20), start, *w(0xA1), ('R', first, False), stop]


def check_ledger(case, log, acks, edges, stale, pad_faults, completed):
    """Fail closed on missing/extra/reordered records, ACK and stale ownership."""
    assert completed, 'controller did not finish'
    assert not pad_faults, ('open-drain/SCL ownership', pad_faults)
    assert log == expected_log(case), ('transaction log', log, expected_log(case))
    assert [edge for _, edge in edges] == [row[0] for row in expected_log(case)
                                           if row[0] in ('START', 'STOP')], ('resolved bus edges', edges)
    assert [(a['byte'], a['acked']) for a in acks] == [
        (x[1], x[2]) for x in expected_log(case) if x[0] == 'W']
    for ack in acks:
        assert ack.get('controller_released_on_rise') is True, ack
        assert ack.get('sda_on_rise') == int(not ack['acked']), ack
        assert not ack.get('extra_rise') and not ack.get('controller_drove_high_phase'), ack
        assert not ack.get('changed_while_high'), ack
        if ack['acked']:
            # All frozen profiles are within the peer's selected Fm+ timing;
            # sampled ACK setup includes the existing one-clock uncertainty reserve.
            assert ack.get('setup_clocks', -1) >= 3, ack
    assert ('recovery', 'START' if case.restart else 'STOP') in edges, edges
    if not case.restart:
        assert ('verify', 'START') in edges, edges
    if case.expectation == 'known-legacy-loss':
        assert stale > 0, 'known stale-low control no longer reproduced'
    else:
        assert stale == 0, ('stale SDA before first verify address ACK', stale)
        assert ('post_recovery', 'START') in edges and ('post_recovery', 'STOP') in edges


def classify(case, ctrl, flags, backend, error=None):
    """A passing exploratory pytest item is not necessarily a successful DUT row."""
    try:
        assert error is None, error
        check_ledger(case, ctrl.log, ctrl.ack_records, ctrl.edges,
                     ctrl.stale_first_address, ctrl.pad_faults, ctrl.done())
        status = 'KNOWN_NEGATIVE_REPRODUCED' if case.expectation == 'known-legacy-loss' else 'PASS'
        reason = None
    except AssertionError as exc:
        status, reason = 'FAIL', str(exc)
    receipt = dict(case=case.name, program=case.program, backend=backend,
                   expectation=case.expectation, period_clocks=case.period, high_clocks=case.high,
                   low_clocks=case.period-case.high, initial_idle_clocks=case.phase,
                   core_hz=50_000_000, nominal_scl_hz=50_000_000/case.period,
                   interrupted_kind=case.kind, prefix_bits=case.bits, restart=case.restart,
                   status=status, reason=reason, clocks=ctrl.clocks, completed=ctrl.done(),
                   stale_first_address_samples=ctrl.stale_first_address, pad_faults=ctrl.pad_faults,
                   flags=flags, expected_log=expected_log(case), observed_log=ctrl.log,
                   ack_records=ctrl.ack_records, observed_edges=ctrl.edges)
    print('I2C_ENVELOPE ' + json.dumps(receipt, sort_keys=True))
    if case.expectation != 'exploratory':
        assert status != 'FAIL', receipt
    return receipt


@pytest.mark.parametrize('case', DEFAULT_CASES, ids=lambda case: case.name)
def test_adjacent_i2c_model(case):
    """Only default model cadence 1; never silently emulate P6 in tripsim."""
    chip = Chip(lanes=2, fire_period=1)
    image, _ = tripc.compile_file(PROGRAMS / f'{case.program}.trw')
    tripc.load(chip, image)
    ctrl = RecoveryProbe(case)
    error = None
    try:
        for _ in range(case.period * 1600 + 10_000):
            _, outputs, enables = chip.outputs()
            scl = ctrl.scl
            sda = int(ctrl.sda and not (enables & 1 and not (outputs & 1)))
            ctrl.observe(scl, sda, outputs, enables)
            chip.uio_in = 0xFC | scl << 1 | sda
            chip.step()
            ctrl.step(scl, sda)
            if ctrl.done():
                break
    except AssertionError as exc:
        error = 'controller assertion: ' + str(exc)
    flags = [dict(pin.flags) for pin in chip.pins]
    if any(any(flag.values()) for flag in flags):
        error = 'unit status flags: ' + str(flags)
    classify(case, ctrl, flags, 'tripsim-cadence1', error)


def test_i2c_ledger_negative_controls():
    """Independent oracle sensitivity; control records are synthetic, not DUTs."""
    case = DEFAULT_CASES[2]
    expected = expected_log(case)
    acks = [dict(byte=row[1], acked=row[2], controller_released_on_rise=True,
                setup_clocks=3 if row[2] else None,
                sda_on_rise=int(not row[2])) for row in expected if row[0] == 'W']
    edges = [('seed', 'START'), ('seed', 'STOP'), ('interrupt', 'START'),
             ('recovery', 'STOP'), ('verify', 'START'), ('verify', 'START'),
             ('verify', 'STOP'), ('post_recovery', 'START'), ('post_recovery', 'STOP'),
             ('post_recovery', 'START'), ('post_recovery', 'START'), ('post_recovery', 'STOP')]
    check_ledger(case, expected, acks, edges, 0, [], True)
    read = next(i for i, row in enumerate(expected) if row[0] == 'R')
    changed = expected[:]
    changed[read] = ('R', 0x99, True)
    reordered = expected[:]
    reordered[read], reordered[read+1] = reordered[read+1], reordered[read]
    bad_ack = [dict(a) for a in acks]
    bad_ack[-4]['acked'] = not bad_ack[-4]['acked']
    short_setup = [dict(a) for a in acks]
    short_setup[0]['setup_clocks'] = 2
    for log, records, observed_edges, stale, faults, completed in (
        (changed, acks, edges, 0, [], True),
        (expected[:read] + expected[read+1:], acks, edges, 0, [], True),
        (expected[:read] + [expected[read]] + expected[read:], acks, edges, 0, [], True),
        (reordered, acks, edges, 0, [], True),
        (expected, bad_ack, edges, 0, [], True),
        (expected, short_setup, edges, 0, [], True),
        (expected, acks, edges[1:], 0, [], True),
        (expected, acks, edges, 1, [], True),
        (expected, acks, edges, 0, [(1, 1, 1)], True),
        (expected, acks, edges, 0, [], False),
    ):
        with pytest.raises(AssertionError):
            check_ledger(case, log, records, observed_edges, stale, faults, completed)


@pytest.mark.parametrize('period,high', [(49, 13), (50, 12), (50, 26)])
def test_i2c_out_of_profile_stimulus_rejected(period, high):
    """Declared unsupported timing, not evidence that the DUT loses data there."""
    invalid = Case('unsupported', LEGACY, period, high, 0, 'address', 6, False, None, 'exploratory')
    with pytest.raises(ValueError):
        RecoveryProbe(invalid)
