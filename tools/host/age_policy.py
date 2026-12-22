"""Optional count-or-oldest-observed-age eligibility for a rolling Reader."""

from collections import deque
from dataclasses import dataclass
from time import monotonic_ns
from typing import Callable


@dataclass(frozen=True)
class AgePolicy:
    """Batch count threshold and age limit, independent of maximum burst.

    clock must return monotonically nondecreasing integer nanoseconds.
    Age starts at the completion of the first validated snapshot that
    observes a pending record. It is neither wire arrival nor commit time.
    An elapsed deadline permits the next read attempt to use a smaller
    minimum; it cannot guarantee delivery during transport or host stalls.
    """

    min_words: int
    max_age_ns: int
    clock: Callable[[], int] = monotonic_ns

    def __post_init__(self):
        if type(self.min_words) is not int or self.min_words < 1:
            raise ValueError("age count threshold must be a positive integer")
        if type(self.max_age_ns) is not int or self.max_age_ns < 0:
            raise ValueError("maximum age must be nonnegative integer nanoseconds")
        if not callable(self.clock):
            raise ValueError("age clock must be callable")


class AgeObservationFault(RuntimeError):
    """An observed clock or cursor violated the age tracker's contract."""


class AgeObservations:
    """Per-Reader first-observation times for the bounded unreleased window.

    Track by sequence position, not payload value or physical ring slot.
    A confirmed cumulative release removes precisely its observed prefix.
    Newly committed positions extend the window without refreshing any
    existing timestamp. A finite ring bounds memory use, including wraps.
    """

    def __init__(self, policy, released):
        self.policy = policy
        self.released = released
        self.times = deque()
        self.last_time = None

    def _now(self):
        now = self.policy.clock()
        if type(now) is not int:
            raise AgeObservationFault("invalid age clock value")
        if self.last_time is not None and now < self.last_time:
            raise AgeObservationFault("age clock regressed")
        self.last_time = now
        return now

    def observe(self, committed, released):
        consumed = (released - self.released) & 0xffff
        if consumed > len(self.times):
            raise AgeObservationFault("release beyond observed age window")
        count = (committed - released) & 0xffff
        new_words = count - (len(self.times) - consumed)
        if new_words < 0:
            raise AgeObservationFault("commit cursor regressed in age window")
        now = self._now()
        for _ in range(consumed):
            self.times.popleft()
        self.released = released
        self.times.extend([now] * new_words)

    def minimum(self, target, threshold):
        now = self._now()
        offset = (target - self.released) & 0xffff
        if offset < len(self.times) and now - self.times[offset] >= self.policy.max_age_ns:
            return 1
        return threshold
