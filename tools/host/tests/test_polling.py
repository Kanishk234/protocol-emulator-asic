"""Independent tests of the opt-in single-owner empty-poll cadence."""

import pytest

from host.polling import PollCadence
from host.rolling_core import Batch, Reader, Snapshot, StreamFault


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now

    def advance(self, ticks):
        assert ticks >= 0
        self.now += ticks


@pytest.mark.parametrize("gap", [0, 120, 480, 960])
def test_fixed_gap_measured_from_completed_empty_observation(gap):
    clock = Clock()
    cadence = PollCadence(active_gap=gap, clock=clock)
    assert cadence.max_gap == gap
    assert cadence.delay() == 0
    for state in (False, False, True, False):
        clock.advance(1058)  # an actual serial snapshot already in progress
        cadence.after_empty(has_pending=state)
        assert cadence.delay() == gap
        clock.advance(gap)
        assert cadence.delay() == 0


def test_adaptive_two_empty_observations_then_bounded_idle():
    clock = Clock()
    cadence = PollCadence(active_gap=120, idle_gap=480, idle_after=2,
                          clock=clock)
    assert cadence.max_gap == 480
    assert cadence.delay() == 0

    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 120
    clock.advance(120 + 1058)
    for _ in range(12):
        cadence.after_empty(has_pending=False)
        assert cadence.delay() == 480
        clock.advance(480 + 1058)

    # Seeing any committed unread work moves back to active spacing, even
    # when count eligibility prevented delivery at this observation.
    cadence.after_empty(has_pending=True)
    assert cadence.delay() == 120
    clock.advance(120 + 1058)
    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 120
    assert cadence.delay() > 0


def test_repeated_delay_queries_do_not_restart_idle_timer():
    clock = Clock()
    cadence = PollCadence(active_gap=120, idle_gap=480, idle_after=1,
                          clock=clock)
    cadence.after_empty(has_pending=False)
    for elapsed in (0, 1, 230, 479, 480, 900):
        clock.now = elapsed
        assert cadence.delay() == max(0, 480 - elapsed)


def test_progress_and_priority_bypass_wait_but_do_not_hide_ownership():
    clock = Clock()
    cadence = PollCadence(active_gap=120, idle_gap=480, idle_after=1,
                          clock=clock)
    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 480
    # A priority request alone does not register a successful observation.
    assert cadence.delay(priority=True) == 0
    assert cadence.delay() == 480
    cadence.after_progress()
    assert cadence.delay() == 0


def test_progress_resets_streak_and_host_stall_expires_existing_wait():
    clock = Clock()
    cadence = PollCadence(active_gap=120, idle_gap=480, clock=clock)
    cadence.after_empty(has_pending=False)
    clock.advance(120)
    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 480
    clock.advance(10000)  # externally imposed pause, well after the due time
    assert cadence.delay() == 0
    cadence.after_progress()
    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 120
    assert cadence.delay(priority=True) == 0


@pytest.mark.parametrize("deadline,expected", [(0, 0), (140, 140), (480, 480),
                                              (800, 480)])
def test_independent_absolute_eligibility_deadline_clips_only_the_wait(deadline,
                                                                       expected):
    clock = Clock()
    cadence = PollCadence(active_gap=120, idle_gap=480, idle_after=1,
                          clock=clock)
    cadence.after_empty(has_pending=False)
    assert cadence.delay(deadline=deadline) == expected
    # Passing an independent age deadline cannot change the stored poll due.
    assert cadence.delay() == 480
    clock.advance(140)
    assert cadence.delay(deadline=deadline) == max(0, expected - 140)


@pytest.mark.parametrize("kwargs", [
    {"active_gap": -1}, {"active_gap": 1.5}, {"active_gap": True},
    {"active_gap": 480, "idle_gap": 120},
    {"active_gap": 120, "idle_gap": 1.5},
    {"active_gap": 120, "idle_after": 0},
    {"active_gap": 120, "idle_after": False},
])
def test_invalid_configuration(kwargs):
    with pytest.raises(ValueError):
        PollCadence(**kwargs)


def test_invalid_clock_and_inputs_fail_at_boundary():
    with pytest.raises(TypeError):
        PollCadence(active_gap=120, clock=None)

    cadence = PollCadence(active_gap=120, clock=lambda: float("inf"))
    with pytest.raises(ValueError):
        cadence.delay()

    cadence = PollCadence(active_gap=120, clock=Clock())
    with pytest.raises(TypeError):
        cadence.after_empty(has_pending=None)
    with pytest.raises(TypeError):
        cadence.delay(priority=1)
    with pytest.raises(ValueError):
        cadence.delay(deadline=False)


@pytest.mark.parametrize("operation", [
    lambda cadence: cadence.delay(),
    lambda cadence: cadence.delay(priority=True),
    lambda cadence: cadence.after_empty(has_pending=True),
    lambda cadence: cadence.after_progress(),
])
def test_rollback_is_detected_even_for_priority_operations(operation):
    clock = Clock()
    cadence = PollCadence(active_gap=120, clock=clock)
    clock.advance(50)
    cadence.after_empty(has_pending=False)
    clock.now = 49
    with pytest.raises(ValueError, match="backwards"):
        operation(cadence)


class Ring:
    """Transport-independent ring for checking public Reader ownership.

    Publishing, snapshots and release effects are test-driven; no claim
    about physical timing follows from this model.
    """

    def __init__(self, clock):
        self.clock = clock
        self.epoch = 17
        self.committed = self.released = 65534
        self.words = [0] * 8
        self.busy = False
        self.lost_ack = False
        self.overrun = False
        self.acks = []

    def publish(self, *words):
        for word in words:
            if (self.committed - self.released) & 0xffff == len(self.words):
                self.overrun = True
                return
            self.words[self.committed & 7] = word
            self.committed = (self.committed + 1) & 0xffff

    def snapshot(self):
        self.clock.advance(1058)
        return Snapshot(self.epoch, self.committed, self.released, self.overrun)

    def read(self, addr, n):
        self.clock.advance(273 + n * 128)
        return self.words[addr:addr + n]

    def release(self, epoch, end):
        assert epoch == self.epoch
        if self.busy:
            return False
        assert end != self.released
        self.acks.append(end)
        self.released = end
        if self.lost_ack:
            self.lost_ack = False
            raise TimeoutError("lost response after release committed")
        return True


def test_owner_services_wrap_busy_release_lost_ack_and_real_backlog():
    clock = Clock()
    ring = Ring(clock)
    reader = Reader(ring, ring.snapshot, ring.release, 0, 8, burst=4)
    cadence = PollCadence(active_gap=120, idle_gap=480, clock=clock)

    # Idle-to-burst: bounded observations while no committed words exist.
    for gap in (120, 480, 480):
        assert reader.read(min_words=4) is None
        cadence.after_empty(has_pending=False)
        assert cadence.delay() == gap
        clock.advance(gap)

    ring.publish(11, 12, 13)
    assert reader.read(min_words=4) is None
    cadence.after_empty(has_pending=True)
    assert cadence.delay() == 120
    clock.advance(cadence.delay())
    ring.publish(14)
    batch = reader.read(min_words=4)
    assert batch == Batch(17, 65534, (11, 12, 13, 14))
    cadence.after_progress()

    # No waiting or empty reads are inserted ahead of accepted-batch
    # release. A lost response must not turn commitment into a duplicate
    # release write, and release confirmation precedes any successor read.
    ring.publish(15, 16, 17, 18)
    ring.busy = True
    assert cadence.delay(priority=True) == 0
    assert reader.release_accepted(batch) is False
    with pytest.raises(StreamFault, match="previous batch"):
        reader.read()
    ring.busy = False
    ring.lost_ack = True
    assert cadence.delay(priority=True) == 0
    with pytest.raises(TimeoutError, match="lost response"):
        reader.release_accepted(batch)
    assert cadence.delay(priority=True) == 0
    confirmed, successor = reader.release_accepted_and_read(batch, min_words=4)
    assert confirmed
    assert successor == Batch(17, 2, (15, 16, 17, 18))
    assert ring.acks == [2]
    cadence.after_progress()
    assert reader.release_accepted(successor) is False
    assert reader.release_accepted(successor) is True
    assert ring.acks == [2, 6]

    assert reader.read(min_words=4) is None
    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 120


@pytest.mark.parametrize("rupture,description", [
    ("reset", "epoch changed"), ("overrun", "capture loss"),
])
def test_early_priority_hint_cannot_validate_reset_or_overrun(rupture,
                                                            description):
    clock = Clock()
    ring = Ring(clock)
    reader = Reader(ring, ring.snapshot, ring.release, 0, 8, burst=4)
    cadence = PollCadence(active_gap=120, idle_gap=480, idle_after=1,
                          clock=clock)
    assert reader.read(min_words=4) is None
    cadence.after_empty(has_pending=False)
    assert cadence.delay() == 480
    if rupture == "reset":
        ring.epoch += 1
    else:
        ring.publish(*range(9))
        assert ring.overrun
    assert cadence.delay(priority=True) == 0
    with pytest.raises(StreamFault, match=description):
        reader.read(min_words=4)
    # The application must explicitly re-arm/resynchronize. Cadence is
    # intentionally not coupled to Reader and cannot clear the fault.
    fresh = PollCadence(active_gap=120, idle_gap=480, clock=clock)
    assert fresh.delay() == 0
