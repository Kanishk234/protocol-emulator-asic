"""Opt-in host state machine; layout supplied by the reviewed firmware profile."""
from dataclasses import dataclass

from .age_policy import AgeObservationFault, AgeObservations, AgePolicy


@dataclass(frozen=True)
class Snapshot:
    epoch: int
    committed: int
    released: int
    overrun: bool = False


@dataclass(frozen=True)
class Batch:
    epoch: int
    start: int
    words: tuple[int, ...]

    @property
    def end(self):
        return (self.start + len(self.words)) & 0xffff


class StreamFault(RuntimeError):
    """Stop and explicitly resynchronize; never resume on a different epoch."""


class EndOfArm(RuntimeError):
    """All records have been released; explicitly re-arm to continue."""


class Reader:
    """One exclusive host owner; caller acknowledges only after accepting batch.

    snapshot() obtains coherent firmware metadata and wire error status.
    release(epoch, end) must be an idempotent cumulative firmware request,
    not an assertion that the request already committed. False means busy.
    Optional release_probe() returns (snapshot, send) where send is a
    release function valid only immediately, or None if busy.
    Never reuse an epoch while a Reader exists. An application may retry a
    failed read, but must not assume a failed release transfer had no effect.
    """

    def __init__(self, host, snapshot, release, start_word, capacity, *,
                 burst=8, wraps=True, word_bits=None, release_probe=None, age_policy=None):
        if capacity < 1 or capacity > 32768 or capacity & (capacity - 1):
            raise ValueError("capacity must divide 16-bit cursor space")
        if not 1 <= burst <= capacity:
            raise ValueError("invalid burst")
        if age_policy is not None and (
            not isinstance(age_policy, AgePolicy) or age_policy.min_words > burst
        ):
            raise ValueError("invalid age policy for burst")
        self.host, self.snapshot, self.release = host, snapshot, release
        self._release_probe = release_probe
        self.base, self.capacity, self.burst = start_word, capacity, burst
        self.wraps, self.word_bits = wraps, word_bits
        first = self._validate(snapshot())
        self.epoch, self.cursor = first.epoch, first.released
        self.pending = None
        self.last_commit = first.committed
        self._age = AgeObservations(age_policy, first.released) if age_policy is not None else None
        self.last_min_words = None
        self._observe_age(first)

    def _observe_age(self, state):
        if self._age is None:
            return
        try:
            self._age.observe(state.committed, state.released)
        except AgeObservationFault as exc:
            raise StreamFault(str(exc)) from exc

    def _count_threshold(self, min_words):
        if min_words is None:
            return self._age.policy.min_words if self._age is not None else 1
        if type(min_words) is not int or not 1 <= min_words <= self.burst:
            raise ValueError("invalid minimum batch")
        if self._age is not None:
            return min(min_words, self._age.policy.min_words)
        return min_words

    def _minimum_at_entry(self, target, threshold):
        try:
            minimum = self._age.minimum(target, threshold) if self._age is not None else threshold
        except AgeObservationFault as exc:
            raise StreamFault(str(exc)) from exc
        self.last_min_words = minimum
        return minimum

    def _validate(self, state):
        if state.overrun:
            raise StreamFault("reported capture loss")
        if not 0 <= state.committed < 65536 or not 0 <= state.released < 65536:
            raise StreamFault("invalid cursor")
        if not self.wraps and state.released > state.committed:
            raise StreamFault("released beyond commit")
        if ((state.committed - state.released) & 0xffff) > self.capacity:
            raise StreamFault("commit cursor outside valid window")
        return state

    def _state(self):
        return self._check_state(self.snapshot())

    def _check_state(self, state):
        state = self._validate(state)
        if state.epoch != self.epoch:
            raise StreamFault("capture epoch changed")
        if not self.wraps and state.committed < self.last_commit:
            raise StreamFault("commit cursor regressed")
        # An unexpected release is rejected by the read/release caller.
        # Never let that invalid ownership observation alter the age window.
        if state.released == self.cursor or (
            self.pending is not None and state.released == self.pending.end
        ):
            self._observe_age(state)
        self.last_commit = state.committed
        return state

    @property
    def ended(self):
        """True once the last record of a non-wrapping arm is released."""
        return not self.wraps and self.cursor == 0xffff and self.pending is None

    def read(self, *, min_words=None):
        """Read up to burst pending. An optional age policy selects eligibility.

        Without a policy the default minimum remains one word. With a policy
        min_words caps its normal count threshold, e.g. for a known tail,
        while an expired oldest observation lowers that minimum to one.
        The decision is made at call entry using earlier validated snapshots.
        Reading a newly observed record cannot retroactively change that
        decision. A successful read always consumes up to burst available.
        """
        threshold = self._count_threshold(min_words)
        if self.pending is not None:
            raise StreamFault("previous batch still awaits release")
        minimum = self._minimum_at_entry(self.cursor, threshold)
        return self._read_from(self._state(), minimum)

    def _read_from(self, state, min_words):
        """Use a validated snapshot taken in this call, then recheck after I/O."""
        if state.released != self.cursor:
            raise StreamFault("unexpected concurrent release")
        if self.ended:
            raise EndOfArm("UART capture arm drained; re-arm to continue")
        count = min(self.burst, (state.committed - self.cursor) & 0xffff)
        if count < min_words:
            return None
        offset = self.cursor & (self.capacity - 1)
        first = min(count, self.capacity - offset)
        words = tuple(self.host.read(self.base + offset, first))
        if len(words) != first:
            raise StreamFault("partial SRAM read")
        if count > first:
            rest = tuple(self.host.read(self.base, count - first))
            if len(rest) != count - first:
                raise StreamFault("partial SRAM wrap read")
            words += rest
        if self.word_bits is not None and any(
            type(word) is not int or not 0 <= word < (1 << self.word_bits)
            for word in words
        ):
            raise StreamFault("invalid raw UART word")
        if self._state().released != self.cursor:
            raise StreamFault("unexpected release during read")
        self.pending = Batch(self.epoch, self.cursor, words)
        return self.pending

    def release_accepted(self, batch):
        """Release only the exact batch accepted by the application.

        Pending stays set until hardware cursor confirms. Repeated calls are
        safe under the cumulative ACK contract; read() will not return the same
        pending batch again.
        """
        return self._release_state(batch) is not None

    def release_accepted_and_read(self, batch, *, min_words=None):
        """Release an accepted batch and poll once on confirmation.

        Return (confirmed, next_batch). Retry the same accepted batch while
        unconfirmed. After confirmation, a missing successor means either
        the threshold was unmet (poll read later) or the arm has ended.

        On transport error, retry this call only if pending is still batch.
        If pending is None the release was confirmed before the next read
        failed, so retry read instead. On StreamFault stop and resynchronize.
        """
        threshold = self._count_threshold(min_words)
        if batch is not self.pending or batch is None:
            raise ValueError("not the outstanding batch")
        minimum = self._minimum_at_entry(batch.end, threshold)
        state = self._release_state(batch)
        if state is None:
            return False, None
        if self.ended:
            return True, None
        return True, self._read_from(state, minimum)

    def _release_state(self, batch):
        if batch is not self.pending or batch is None:
            raise ValueError("not the outstanding batch")
        if self._release_probe is None:
            state, send = self._state(), self.release
        else:
            raw, send = self._release_probe()
            state = self._check_state(raw)
        if state.released == batch.end:
            self.cursor, self.pending = batch.end, None
            return state
        if state.released != self.cursor:
            raise StreamFault("unexpected concurrent release")
        if send is not None:
            send(self.epoch, batch.end)
        return None


def open_uart_ring(host, *, arm_id, burst=16, irq_release=False,
                   age_policy=None, compound_status=False):
    """Bind to one already armed P1 firmware session (no reset/reload allowed).

    irq_release uses live IRQ status for both U0 fault and HOST_IN readiness
    on release probes. Requires exclusive HOST_IN and no external flag clears.
    Normal reads and post-payload validation always inspect the direct U0
    overrun state. compound_status opts into the versioned metadata alias;
    its release probe includes readiness, regardless of irq_release.
    Unsupported alias capability is a fault; no automatic fallback occurs.
    An optional AgePolicy changes eligibility only; it leaves burst, fresh
    validation, exclusive ownership and confirmed release semantics intact.
    """
    from host.host import HM
    from tripwire_spec import HOST_IRQ_BITS, TAGS

    if not 1 <= arm_id <= 0xffff:
        raise ValueError("arm_id must be the unique nonzero firmware arm ID")

    def cursors():
        # Read order avoids an old commit followed by new release; no other host
        # may send releases, and this helper confirms its own before proceeding.
        commit, released, actual = host.read(0x80a0, 3)
        if actual != arm_id:
            raise StreamFault("wrong firmware arm ID")
        return actual, commit, released

    def overrun():
        flags, = host.read(HM["unit_flags"], 1)
        return bool(flags & 1)

    def snapshot():
        return Snapshot(*cursors(), overrun())

    def send_ready(epoch, cursor):
        host.write(HM["host_in"] + TAGS["CTRL"], [cursor])

    def release_probe():
        metadata = cursors()
        status, = host.read(HM["irq_status"], 1)
        if type(status) is not int or not 0 <= status <= 0xffff:
            raise StreamFault("invalid IRQ status")
        # D-046: live U0 alert includes LATE. Disambiguate before any write.
        alert = bool(status & (1 << HOST_IRQ_BITS["units"]))
        ready = bool(status & (1 << HOST_IRQ_BITS["host_in"]))
        return Snapshot(*metadata, alert and overrun()), send_ready if ready else None

    if compound_status:
        from .compound_status import compound_callbacks

        snapshot, release_probe = compound_callbacks(host, arm_id=arm_id)

    return Reader(host, snapshot, lambda epoch, cursor: host.push(cursor, TAGS["CTRL"]),
                  0x8020, 128, burst=burst, wraps=False, word_bits=10,
                  release_probe=release_probe if compound_status or irq_release else None,
                  age_policy=age_policy)
