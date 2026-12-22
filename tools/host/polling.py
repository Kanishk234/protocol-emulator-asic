"""Opt-in poll cadence for a single-owner rolling-reader service loop.

This controls the wait *between* observations. Batch eligibility, SPI
transport, application acceptance, confirmed release, and stream faults
remain the reader/application's responsibility. The scheduler never polls,
sleeps, retries, or consumes a hardware readiness signal.
"""

from time import monotonic_ns


class PollCadence:
    """Bound empty-poll spacing, with immediate service for priority work.

    All delays and absolute deadlines use the integer ticks returned by
    clock. The default clock uses monotonic nanoseconds. A simulation
    may supply a cycle clock and delays expressed in cycles instead.

    After a successful empty read, call after_empty with whether the
    validated snapshot showed pending words. An empty read with backlog
    uses the active gap. Consecutive empty observations without backlog
    switch to the idle gap after idle_after such observations.

    After work progresses, call after_progress. The initial attempt
    and attempts following progress are immediately due. For accepted-batch
    release (including retries) or known eligible work, request priority
    service. Never call after_empty after a failed transport or an
    unconfirmed release. A stream fault requires the owner's normal stop
    and resynchronization procedure; create a fresh cadence on re-arm.

    The maximum configured gap bounds the recommended delay after an
    observation completes. An actual observation interval also includes
    transport duration and any caller/OS stalls. No hardware arrival
    timestamp or delivery deadline is inferred by this scheduler.
    """

    def __init__(self, *, active_gap, idle_gap=None, idle_after=2,
                 clock=monotonic_ns):
        if idle_gap is None:
            idle_gap = active_gap
        if (type(active_gap) is not int or type(idle_gap) is not int
                or not 0 <= active_gap <= idle_gap):
            raise ValueError("require integer gaps: 0 <= active_gap <= idle_gap")
        if type(idle_after) is not int or idle_after < 1:
            raise ValueError("idle_after must be a positive integer")
        if not callable(clock):
            raise TypeError("clock must be callable")

        self._active_gap = active_gap
        self._idle_gap = idle_gap
        self._idle_after = idle_after
        self._clock = clock
        self._last_time = None
        self._due = None
        self._empty_streak = 0

    @property
    def max_gap(self):
        """Maximum post-observation delay in the configured clock's ticks."""
        return self._idle_gap

    def _now(self):
        now = self._clock()
        if type(now) is not int:
            raise ValueError("monotonic clock must return integer ticks")
        if self._last_time is not None and now < self._last_time:
            raise ValueError("monotonic clock moved backwards")
        self._last_time = now
        return now

    def after_empty(self, *, has_pending):
        """Record completion of a successful observation with no delivery."""
        if type(has_pending) is not bool:
            raise TypeError("has_pending must describe observed backlog")
        now = self._now()
        if has_pending:
            self._empty_streak = 0
        else:
            self._empty_streak = min(self._empty_streak + 1, self._idle_after)
        gap = (self._idle_gap if self._empty_streak >= self._idle_after
               else self._active_gap)
        self._due = now + gap

    def after_progress(self):
        """Reset idle spacing when the application observes completed work."""
        self._now()
        self._empty_streak = 0
        self._due = None

    def delay(self, *, priority=False, deadline=None):
        """Return the recommended delay until the next attempt, without I/O.

        Priority bypasses an idle wait for accepted-batch release or known
        eligible payload. The subsequent outcome still needs recording.
        An optional absolute deadline can shorten the delay, for example
        an independently calculated age-eligibility time. Neither hint
        certifies metadata, readiness, or validity of a payload.
        """
        if type(priority) is not bool:
            raise TypeError("priority must be a boolean")
        if deadline is not None and type(deadline) is not int:
            raise ValueError("deadline must be integer clock ticks")
        now = self._now()
        if priority or self._due is None:
            return 0
        due = self._due if deadline is None else min(self._due, deadline)
        return max(0, due - now)
