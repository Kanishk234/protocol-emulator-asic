"""Opt-in host state machine; layout supplied by the reviewed firmware profile."""
from dataclasses import dataclass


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
    Never reuse an epoch while a Reader exists. An application may retry a
    failed read, but must not assume a failed release transfer had no effect.
    """

    def __init__(self, host, snapshot, release, start_word, capacity, *, burst=8, wraps=True, word_bits=None):
        if capacity < 1 or capacity > 32768 or capacity & (capacity - 1):
            raise ValueError("capacity must divide 16-bit cursor space")
        if not 1 <= burst <= capacity:
            raise ValueError("invalid burst")
        self.host, self.snapshot, self.release = host, snapshot, release
        self.base, self.capacity, self.burst = start_word, capacity, burst
        self.wraps, self.word_bits = wraps, word_bits
        first = self._validate(snapshot())
        self.epoch, self.cursor = first.epoch, first.released
        self.pending = None
        self.last_commit = first.committed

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
        state = self._validate(self.snapshot())
        if state.epoch != self.epoch:
            raise StreamFault("capture epoch changed")
        if not self.wraps and state.committed < self.last_commit:
            raise StreamFault("commit cursor regressed")
        self.last_commit = state.committed
        return state

    @property
    def ended(self):
        """True once the last record of a non-wrapping arm is released."""
        return not self.wraps and self.cursor == 0xffff and self.pending is None

    def read(self, *, min_words=1):
        """Read up to burst pending; use min_words=1 once age deadline expires."""
        if not 1 <= min_words <= self.burst:
            raise ValueError("invalid minimum batch")
        if self.pending is not None:
            raise StreamFault("previous batch still awaits release")
        return self._read_from(self._state(), min_words)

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

    def release_accepted_and_read(self, batch, *, min_words=1):
        """Release an accepted batch and poll once on confirmation.

        Return (confirmed, next_batch). Retry the same accepted batch while
        unconfirmed. After confirmation, a missing successor means either
        the threshold was unmet (poll read later) or the arm has ended.

        On transport error, retry this call only if pending is still batch.
        If pending is None the release was confirmed before the next read
        failed, so retry read instead. On StreamFault stop and resynchronize.
        """
        if type(min_words) is not int or not 1 <= min_words <= self.burst:
            raise ValueError("invalid minimum batch")
        state = self._release_state(batch)
        if state is None:
            return False, None
        if self.ended:
            return True, None
        return True, self._read_from(state, min_words)

    def _release_state(self, batch):
        if batch is not self.pending or batch is None:
            raise ValueError("not the outstanding batch")
        state = self._state()
        if state.released == batch.end:
            self.cursor, self.pending = batch.end, None
            return state
        if state.released != self.cursor:
            raise StreamFault("unexpected concurrent release")
        self.release(self.epoch, batch.end)
        return None


def open_uart_ring(host, *, arm_id, burst=16):
    """Bind to one already armed P1 firmware session (no reset/reload allowed).

    This conservative adapter reads status each snapshot and confirms releases;
    use it for correctness, not as evidence of sustained target throughput.
    """
    from host.host import HM
    from tripwire_spec import TAGS

    if not 1 <= arm_id <= 0xffff:
        raise ValueError("arm_id must be the unique nonzero firmware arm ID")

    def snapshot():
        # Read order avoids an old commit followed by new release; no other host
        # may send releases, and this helper confirms its own before proceeding.
        commit, released, actual = host.read(0x80a0, 3)
        if actual != arm_id:
            raise StreamFault("wrong firmware arm ID")
        flags, = host.read(HM["unit_flags"], 1)
        return Snapshot(actual, commit, released, bool(flags & 1))

    return Reader(host, snapshot, lambda epoch, cursor: host.push(cursor, TAGS["CTRL"]),
                  0x8020, 128, burst=burst, wraps=False, word_bits=10)
