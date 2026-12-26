"""Exact closed-form arithmetic analysis for periodic single-slot channels.

Models a single-producer, 1-slot registered-readiness channel with
``release_latency_clocks = 1`` and post-edge ``last_seq`` updates, matching
``tools/tripsim/fabric.py`` and ``tools/tripc/periodic_channel.py`` exactly.
Pre-trace clock 0 starts with ``valid=0, seq=0, last_seq=0, dropped=0``.

Uses integer arithmetic and ``math.gcd`` / ``fractions.Fraction`` only — no
floating-point rounding and no external dependencies.
"""
from fractions import Fraction
from math import gcd

_METHOD = 'periodic_math.v1'
_RELEASE_LATENCY_CLOCKS = 1


def _require_int(value, name):
    if type(value) is not int:
        raise ValueError(f'{name} must be an integer')


def _validate_schedule(period, phase, prefix):
    _require_int(period, f'{prefix}_period')
    _require_int(phase, f'{prefix}_phase')
    if period <= 0:
        raise ValueError(f'{prefix}_period must be positive')
    if not 0 <= phase < period:
        raise ValueError(f'{prefix}_phase must be in [0, {prefix}_period)')


def _validate_accept(accept):
    _require_int(accept, 'accept')
    if not 0 <= accept <= 0xf:
        raise ValueError('accept must be a four-bit integer mask in [0, 0xf]')


def _validate_inputs(arrival_period, service_period, arrival_phase, service_phase, accept):
    _validate_schedule(arrival_period, arrival_phase, 'arrival')
    _validate_schedule(service_period, service_phase, 'service')
    _validate_accept(accept)


def first_hit_mod(step, mod, start, lo, hi):
    """Return the smallest integer k >= 0 with lo <= (start + k * step) % mod <= hi.

    Uses an iterative Euclidean congruence-interval solver running in
    O(log min(step % mod, mod)) integer operations. Returns ``None`` if no such
    non-negative integer k exists.
    """
    _require_int(step, 'step')
    _require_int(mod, 'mod')
    _require_int(start, 'start')
    _require_int(lo, 'lo')
    _require_int(hi, 'hi')
    if mod <= 0:
        raise ValueError('mod must be positive')
    if not 0 <= lo <= hi < mod:
        raise ValueError('Require 0 <= lo <= hi < mod')

    start %= mod
    if lo <= start <= hi:
        return 0

    # Because start is outside [lo, hi] and 0 <= lo <= hi < mod, the shifted
    # target interval [left, right] satisfies 0 < left <= right < mod (no wrap).
    a = step % mod
    m = mod
    left = (lo - start) % mod
    right = (hi - start) % mod

    frames = []
    while True:
        if left == 0:
            y = 0
            break
        if a == 0:
            return None
        q = (left - 1) // a + 1
        if a * q <= right:
            y = q
            break
        # No multiple of a lies in [left, right], so right - left < a and
        # right % a > right - left. Reduce to finding the smallest y >= 0 with
        # (m * y + right) % a in [0, right - left], which uniquely determines k.
        frames.append((a, m, right))
        new_left = a - (right % a)
        new_right = new_left + (right - left)
        a, m, left, right = m % a, a, new_left, new_right

    for frame_a, frame_m, frame_right in reversed(frames):
        y = (frame_m * y + frame_right) // frame_a
    return y


def analyze_periodic_blocking_fast(
    arrival_period,
    service_period,
    *,
    arrival_phase=0,
    service_phase=0,
    accept=0xf,
):
    """Exact closed-form overrun analysis for one blocking channel.

    Supports single-token periodic arrivals with ``accept in (0x0, 0xf)`` and
    one blocking consumer. Returns ``{'status': 'unsupported', ...}`` for
    partial tag masks.
    """
    _validate_inputs(arrival_period, service_period, arrival_phase, service_phase, accept)

    if accept not in (0x0, 0xf):
        return {
            'status': 'unsupported',
            'reason': 'Partial tag masks require periodic_channel simulation',
        }

    if accept == 0x0:
        # Filtered tokens are auto-dropped at t+1 (releasing at t+2) regardless
        # of the consumer's service schedule, while still occupying the slot at t+1.
        if arrival_period == 1:
            return {
                'status': 'overrun',
                'clock': arrival_phase + 1,
                'reason': 'filtered_token_still_occupies_slot_for_one_cycle',
                'phase_shift_fix': None,
                'method': _METHOD,
                'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
            }
        return {
            'status': 'no_overrun',
            'proof': 'closed_form_auto_filter',
            'clocks_checked': 0,
            'phase_shift_fix': None,
            'method': _METHOD,
            'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
        }

    # accept == 0xf: every arrival at t_k = phi_a + k * P_a is matched.
    # For token k to release before t_{k+1}, a service tick must fall in
    # [t_k + 1, t_{k+1} - 1]. Clock t_0 never overruns because valid starts 0.
    if arrival_period == 1:
        return {
            'status': 'overrun',
            'clock': arrival_phase + 1,
            'phase_shift_fix': None,
            'method': _METHOD,
            'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
        }

    if arrival_period > service_period:
        return {
            'status': 'no_overrun',
            'proof': 'closed_form_strictly_faster_service',
            'clocks_checked': 0,
            'phase_shift_fix': None,
            'method': _METHOD,
            'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
        }

    if arrival_period == service_period:
        if arrival_phase != service_phase:
            return {
                'status': 'no_overrun',
                'proof': 'closed_form_equal_period_disjoint_phase',
                'clocks_checked': 0,
                'phase_shift_fix': None,
                'method': _METHOD,
                'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
            }
        return {
            'status': 'overrun',
            'clock': arrival_phase + arrival_period,
            'phase_shift_fix': {
                'type': 'shift_service_phase',
                'allowed_delta_mod': arrival_period,
                'disallowed_delta_mod': [0],
                'suggested_service_phase': (service_phase + 1) % arrival_period,
            },
            'method': _METHOD,
            'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
        }

    # 2 <= arrival_period < service_period: overrun is guaranteed for all phases.
    # Token k misses service in [t_k + 1, t_k + P_a - 1] iff
    # (t_k - phi_c) % P_c lies in [0, P_c - P_a].
    k = first_hit_mod(
        step=arrival_period,
        mod=service_period,
        start=(arrival_phase - service_phase) % service_period,
        lo=0,
        hi=service_period - arrival_period,
    )
    return {
        'status': 'overrun',
        'clock': arrival_phase + (1 + k) * arrival_period,
        'phase_shift_fix': None,
        'method': _METHOD,
        'release_latency_clocks': _RELEASE_LATENCY_CLOCKS,
    }


def analyze_standalone_tap_rate(
    arrival_period,
    service_period,
    *,
    arrival_phase=0,
    service_phase=0,
    accept=0xf,
):
    """Exact steady-state drop rate for a standalone non-blocking tap.

    ONLY valid when the producer has ZERO blocking subscribers (the producer
    never stalls). Because ``Fabric.commit`` evaluates ``_take`` before drop
    accounting, the tap's take window for token k is ``[t_k + 1, t_{k+1}]``
    (one clock wider than the blocking case).
    """
    _validate_inputs(arrival_period, service_period, arrival_phase, service_phase, accept)

    if accept != 0xf:
        return {
            'status': 'unsupported',
            'reason': 'Partial tag masks require periodic simulation',
        }

    if arrival_period >= service_period:
        misses_per_token = Fraction(0, 1)
        misses_per_clock = Fraction(0, 1)
    else:
        g = gcd(arrival_period, service_period)
        r0 = (arrival_phase - service_phase) % g
        bound = service_period - arrival_period - 1
        misses_per_cycle = (bound - r0) // g + 1 if bound >= r0 else 0
        misses_per_token = Fraction(misses_per_cycle * g, service_period)
        misses_per_clock = Fraction(misses_per_cycle * g, arrival_period * service_period)

    return {
        'status': 'ok',
        'will_saturate': misses_per_token > 0,
        'misses_per_token': {
            'num': misses_per_token.numerator,
            'den': misses_per_token.denominator,
        },
        'misses_per_clock': {
            'num': misses_per_clock.numerator,
            'den': misses_per_clock.denominator,
        },
        'method': _METHOD,
        'scope': 'standalone_tap_no_blocking_subscribers',
    }
