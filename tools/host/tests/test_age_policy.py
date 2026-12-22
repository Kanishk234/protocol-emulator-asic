"""Age-policy entry-point tests with a clock-driven SPI transport double."""

from dataclasses import replace

import pytest

from host import Host
from host.age_policy import AgePolicy
from host.rolling_core import Batch, EndOfArm, Reader, Snapshot, StreamFault, open_uart_ring


class Clock:
    def __init__(self):
        self.now = 0

    def __call__(self):
        return self.now


class RingWire:
    """Minimal producer/consumer state and real Host framing at the boundary."""

    def __init__(self, clock, start=125):
        self.clock = clock
        self.epoch = 7
        self.released = self.committed = start
        self.flags = 0
        self.ready = True
        self.acks = []
        self.frames = []
        self.payload_reads = []
        self.on_flags = None
        self.on_payload = None
        self.lose_ack = False

    def offer(self, count):
        assert self.committed - self.released + count <= 128
        self.committed += count

    def exchange(self, frame):
        self.frames.append(frame)
        addr = int.from_bytes(frame[1:3], "big")
        if frame[0] == 0x80:
            assert addr == 0x6001 and len(frame) == 5
            value = int.from_bytes(frame[3:5], "big")
            assert self.ready and self.released <= value <= self.committed
            self.released = value
            self.acks.append(value)
            if self.lose_ack:
                self.lose_ack = False
                raise OSError("reply lost after release")
            return bytes(len(frame))
        assert frame[0] == 0 and len(frame) >= 6
        n = (len(frame) - 4) // 2
        if addr == 0x80A0:
            values = [self.committed, self.released, self.epoch]
        elif addr == 0x10:
            values = [self.flags]
            if self.on_flags is not None:
                self.on_flags()
        elif addr == 4:
            values = [bool(self.flags) | (int(self.ready) << 9)]
        elif addr == 0x6004:
            values = [0x4000 if self.ready else 0]
        else:
            assert 0x8020 <= addr < 0x80a0 and addr + n <= 0x80A0
            self.payload_reads.append((addr, n))
            values = list(range(addr - 0x8020, addr - 0x8020 + n))
            if self.on_payload is not None:
                self.on_payload()
        assert len(values) == n
        return bytes(4) + b"".join(word.to_bytes(2, "big") for word in values)


@pytest.fixture
def clock_wire():
    clock = Clock()
    return clock, RingWire(clock)


def reader_for(clock_wire, *, threshold=4, burst=8, limit=100, irq=False):
    clock, wire = clock_wire
    return open_uart_ring(Host(wire.exchange), arm_id=wire.epoch, burst=burst,
                          age_policy=AgePolicy(threshold, limit, clock),
                          irq_release=irq)


def test_sparse_age_exact_deadline_and_unchanged_observation(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire)
    wire.offer(1)
    clock.now = 500  # Arrival was earlier; age begins now, when observed.
    assert reader.read() is None
    assert reader.last_min_words == 4 and not wire.payload_reads
    for t in (500, 501, 550, 599):
        clock.now = t
        assert reader.read() is None
        assert reader.last_min_words == 4
    clock.now = 600
    assert reader.read() == Batch(7, 125, (125,))
    assert reader.last_min_words == 1 and not wire.acks


def test_observation_completed_before_age_starts_and_no_retroactive_expiry(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire)
    wire.offer(1)
    wire.on_flags = lambda: setattr(clock, "now", clock.now + 10)
    assert reader.read() is None  # observed at 10 nanoseconds
    clock.now = 109
    assert reader.read() is None  # threshold crosses during status transfer
    assert clock.now == 119 and reader.last_min_words == 4
    wire.on_flags = None
    assert reader.read() == Batch(7, 125, (125,))
    assert reader.last_min_words == 1


def test_count_threshold_is_not_maximum_burst(clock_wire):
    _, wire = clock_wire
    reader = reader_for(clock_wire, threshold=4, burst=8)
    wire.offer(7)
    # Explicit min_words caps the normal threshold, even when larger.
    assert reader.read(min_words=8).words == (125, 126, 127, 0, 1, 2, 3)
    assert reader.last_min_words == 4


def test_trickle_does_not_turn_deadline_into_idle_timeout(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=8)
    for t in (0, 40, 80):
        clock.now = t
        wire.offer(1)
        assert reader.read() is None
    clock.now = 100
    assert reader.read().words == (125, 126, 127)
    assert reader.last_min_words == 1


def test_expiry_reads_all_available_not_only_oldest(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=8)
    wire.offer(1)
    assert reader.read() is None
    wire.offer(5)
    clock.now = 100
    assert reader.read().words == (125, 126, 127, 0, 1, 2)
    assert len(wire.payload_reads) == 2


def test_known_tail_cap_and_open_stream(clock_wire):
    _, wire = clock_wire
    reader = reader_for(clock_wire, threshold=8)
    wire.offer(2)
    assert reader.read() is None
    assert reader.read(min_words=2).words == (125, 126)
    assert reader.last_min_words == 2


def test_lower_cap_still_allows_age_expiry(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=8)
    wire.offer(1)
    assert reader.read(min_words=3) is None
    clock.now = 100
    assert reader.read(min_words=3).words == (125,)
    assert reader.last_min_words == 1


@pytest.mark.parametrize("irq", [False, True])
def test_release_busy_and_fused_successor_age_survives_new_arrivals(clock_wire, irq):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=4, burst=4, irq=irq)
    wire.offer(4)
    first = reader.read()
    assert first.words == (125, 126, 127, 0)
    wire.ready = False
    clock.now = 10
    wire.offer(1)
    assert reader.release_accepted_and_read(first) == (False, None)
    clock.now = 80
    wire.offer(1)
    assert reader.release_accepted(first) is False
    wire.ready = True
    assert reader.release_accepted(first) is False
    clock.now = 109
    assert reader.release_accepted_and_read(first) == (True, None)
    assert reader.last_min_words == 4 and reader.cursor == first.end
    clock.now = 110
    assert reader.read().words == (1, 2)
    assert reader.last_min_words == 1
    assert wire.acks == [129]


@pytest.mark.parametrize("irq", [False, True])
def test_fused_target_uses_successor_first_observed_time(clock_wire, irq):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=4, burst=4, irq=irq)
    wire.offer(6)  # Two successors already observed by the first batch's poll.
    first = reader.read()
    assert first.words == (125, 126, 127, 0)
    clock.now = 80
    wire.offer(1)
    assert reader.release_accepted_and_read(first) == (False, None)
    clock.now = 100
    confirmed, successor = reader.release_accepted_and_read(first)
    assert confirmed and successor.words == (1, 2, 3)
    assert wire.acks == [129] and reader.last_min_words == 1


def test_post_payload_snapshot_observes_successors(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=4, burst=4)
    wire.offer(4)
    def new_during_payload():
        if wire.committed == 129:
            wire.offer(1)
            clock.now = 10
    wire.on_payload = new_during_payload
    first = reader.read()
    wire.on_payload = None
    clock.now = 80
    assert reader.release_accepted(first) is False
    clock.now = 110
    confirmed, successor = reader.release_accepted_and_read(first)
    assert confirmed and successor.words == (1,)
    assert reader.last_min_words == 1


def test_fused_snapshot_cannot_apply_newly_observed_age_retroactively(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=4, burst=4, limit=0)
    wire.offer(4)
    first = reader.read()
    assert reader.release_accepted(first) is False
    wire.offer(1)
    clock.now = 100
    assert reader.release_accepted_and_read(first) == (True, None)
    assert reader.last_min_words == 4
    assert reader.read().words == (1,) and reader.last_min_words == 1


def test_lost_release_reply_preserves_pending_age_and_no_duplicate_ack(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire, threshold=4, burst=4)
    wire.offer(5)
    first = reader.read()
    clock.now = 50
    wire.lose_ack = True
    with pytest.raises(OSError):
        reader.release_accepted_and_read(first)
    assert reader.pending is first
    clock.now = 100
    confirmed, second = reader.release_accepted_and_read(first)
    assert confirmed and second.words == (1,) and wire.acks == [129]


@pytest.mark.parametrize("fault", ["epoch", "overrun"])
def test_epoch_and_loss_during_payload_never_return_batch(clock_wire, fault):
    _, wire = clock_wire
    reader = reader_for(clock_wire)
    wire.offer(4)
    def corrupt():
        if fault == "epoch":
            wire.epoch = 8
        else:
            wire.flags = 1
    wire.on_payload = corrupt
    with pytest.raises(StreamFault):
        reader.read()
    assert reader.pending is None and not wire.acks


def test_rearm_new_reader_starts_a_new_age_window(clock_wire):
    clock, wire = clock_wire
    old = reader_for(clock_wire)
    wire.offer(1)
    assert old.read() is None
    clock.now = 200
    wire.epoch = 8
    with pytest.raises(StreamFault):
        old.read()
    new = reader_for(clock_wire)
    assert new.read() is None  # age observed only upon binding new arm
    clock.now = 300
    assert new.read().epoch == 8


def test_non_wrapping_terminal_cursor(clock_wire):
    clock, _ = clock_wire
    wire = RingWire(clock, start=65534)
    reader = reader_for((clock, wire))
    wire.offer(1)
    assert reader.read() is None
    clock.now = 100
    final = reader.read()
    assert final.start == 65534 and final.end == 65535
    assert reader.release_accepted_and_read(final) == (False, None)
    assert reader.release_accepted_and_read(final) == (True, None)
    assert reader.ended
    with pytest.raises(EndOfArm):
        reader.read()


def test_wrapping_sequence_retains_age_by_logical_sequence_position():
    clock = Clock()
    state = Snapshot(7, 1, 65533)  # four words across 16-bit wrap
    writes = []
    class Ring:
        def read(self, address, count):
            return list(range(address, address + count))
    def snapshot():
        return state
    def release(epoch, end):
        nonlocal state
        assert epoch == 7
        writes.append(end)
        state = replace(state, released=end)
        return True
    reader = Reader(Ring(), snapshot, release, 0, 8, burst=2, wraps=True,
                    age_policy=AgePolicy(2, 100, clock))
    first = reader.read()
    assert first == Batch(7, 65533, (5, 6))
    clock.now = 50
    assert reader.release_accepted(first) is False
    assert reader.release_accepted(first) is True
    second = reader.read()
    assert second == Batch(7, 65535, (7, 0))
    assert second.end == 1
    # New sequence 1 is observed while waiting on the second release.
    state = replace(state, committed=2)
    clock.now = 100
    assert reader.release_accepted(second) is False
    clock.now = 199
    assert reader.release_accepted_and_read(second) == (True, None)
    clock.now = 200
    third = reader.read()
    assert third == Batch(7, 1, (1,))
    assert writes == [65535, 1]


def test_clock_regression_stops_age_reader_without_io(clock_wire):
    clock, wire = clock_wire
    reader = reader_for(clock_wire)
    clock.now = 10
    wire.offer(1)
    assert reader.read() is None
    before = list(wire.frames)
    clock.now = 9
    with pytest.raises(StreamFault, match="age clock regressed"):
        reader.read()
    assert wire.frames == before


@pytest.mark.parametrize("threshold,limit", [(0, 100), (1, -1), (True, 100), (1, 1.2)])
def test_bad_age_config_before_host_io(clock_wire, threshold, limit):
    clock, wire = clock_wire
    with pytest.raises(ValueError):
        AgePolicy(threshold, limit, clock)
    assert not wire.frames


def test_age_policy_threshold_cannot_exceed_burst(clock_wire):
    clock, wire = clock_wire
    with pytest.raises(ValueError):
        open_uart_ring(Host(wire.exchange), arm_id=wire.epoch, burst=4,
                       age_policy=AgePolicy(5, 100, clock))
    assert not wire.frames


def test_default_read_unchanged(clock_wire):
    _, wire = clock_wire
    reader = open_uart_ring(Host(wire.exchange), arm_id=wire.epoch, burst=8)
    wire.offer(1)
    assert reader.read() == Batch(7, 125, (125,))
    assert reader.last_min_words == 1 and not wire.acks
