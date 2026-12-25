from fractions import Fraction
from itertools import product
from math import lcm
import time

import pytest

from tripc.periodic_channel import analyze_periodic_channel
from tripc.periodic_math import (
    analyze_periodic_blocking_fast,
    analyze_standalone_tap_rate,
    first_hit_mod,
)
from tripsim.fabric import Fabric


def _simulate_blocking_first_overrun(arrival_period, service_period, arrival_phase, service_phase,
                                     *, accept=0xf, limit=None):
    fabric = Fabric()
    producer = fabric.producer('HOST_IN')
    consumer = fabric.port('L0.I0')
    fabric.connect('L0.I0', 'HOST_IN', mode='blocking', accept=accept)
    if limit is None:
        limit = 2 * lcm(arrival_period, service_period)
    for clock in range(limit):
        if clock % arrival_period == arrival_phase:
            if not producer.free():
                return clock
            producer.load(0, clock)
        if clock % service_period == service_phase and consumer.avail():
            consumer.take()
        fabric.commit()
    return None


def _simulate_tap_rates(arrival_period, service_period, arrival_phase, service_phase,
                        *, cycles=20):
    fabric = Fabric()
    producer = fabric.producer('HOST_IN')
    tap = fabric.port('L0.I0')
    fabric.connect('L0.I0', 'HOST_IN', mode='tap', accept=0xf)

    period = lcm(arrival_period, service_period)
    # Run one full repeat period to skip startup transient (empty slot before t_0).
    warmup_clocks = period
    measure_clocks = cycles * period

    accepted = 0
    overwritten = 0
    for clock in range(warmup_clocks + measure_clocks):
        if clock == warmup_clocks:
            accepted = 0
            overwritten = 0
        if clock % arrival_period == arrival_phase:
            producer.load(0, clock)
            if clock >= warmup_clocks:
                accepted += 1
        if clock % service_period == service_phase and tap.avail():
            tap.take()
        prev_dropped = tap.dropped
        fabric.commit()
        if tap.dropped > prev_dropped:
            if clock >= warmup_clocks:
                overwritten += 1
            # Keep raw counter below the 8-bit saturation cap (255).
            tap.dropped = 0

    return Fraction(overwritten, accepted), Fraction(overwritten, measure_clocks)


def test_exhaustive_blocking_accept_all_against_fabric_and_simulator():
    schedules = [(p, phi) for p in range(1, 17) for phi in range(p)]
    for (pa, phi_a), (pc, phi_c) in product(schedules, repeat=2):
        fast = analyze_periodic_blocking_fast(
            pa, pc, arrival_phase=phi_a, service_phase=phi_c, accept=0xf,
        )
        ref = analyze_periodic_channel(
            pa, pc, arrival_phase=phi_a, service_phase=phi_c, accept=0xf,
        )
        sim_clock = _simulate_blocking_first_overrun(pa, pc, phi_a, phi_c, accept=0xf)

        assert fast['method'] == 'periodic_math.v1'
        assert fast['release_latency_clocks'] == 1
        assert fast['status'] == ref['status'], (pa, pc, phi_a, phi_c, fast, ref)
        if sim_clock is None:
            assert fast['status'] == 'no_overrun', (pa, pc, phi_a, phi_c, fast)
            assert fast['phase_shift_fix'] is None
        else:
            assert fast['status'] == 'overrun', (pa, pc, phi_a, phi_c, fast)
            assert fast['clock'] == sim_clock, (pa, pc, phi_a, phi_c, fast, sim_clock)
            assert ref['clock'] == sim_clock, (pa, pc, phi_a, phi_c, ref, sim_clock)


def test_exhaustive_blocking_accept_none_against_fabric():
    schedules = [(p, phi) for p in range(1, 11) for phi in range(p)]
    for (pa, phi_a), (pc, phi_c) in product(schedules, repeat=2):
        fast = analyze_periodic_blocking_fast(
            pa, pc, arrival_phase=phi_a, service_phase=phi_c, accept=0x0,
        )
        sim_clock = _simulate_blocking_first_overrun(pa, pc, phi_a, phi_c, accept=0x0)
        assert fast['method'] == 'periodic_math.v1'
        assert fast['release_latency_clocks'] == 1
        assert fast['phase_shift_fix'] is None
        if pa == 1:
            assert fast['status'] == 'overrun'
            assert fast['clock'] == phi_a + 1 == sim_clock
            assert fast['reason'] == 'filtered_token_still_occupies_slot_for_one_cycle'
        else:
            assert fast['status'] == 'no_overrun'
            assert fast['proof'] == 'closed_form_auto_filter'
            assert fast['clocks_checked'] == 0
            assert sim_clock is None


def test_exhaustive_standalone_tap_rate_against_fabric():
    schedules = [(p, phi) for p in range(1, 13) for phi in range(p)]
    for (pa, phi_a), (pc, phi_c) in product(schedules, repeat=2):
        result = analyze_standalone_tap_rate(
            pa, pc, arrival_phase=phi_a, service_phase=phi_c, accept=0xf,
        )
        assert result['status'] == 'ok'
        assert result['method'] == 'periodic_math.v1'
        expected_tok, expected_clk = _simulate_tap_rates(pa, pc, phi_a, phi_c, cycles=20)
        got_tok = Fraction(result['misses_per_token']['num'], result['misses_per_token']['den'])
        got_clk = Fraction(result['misses_per_clock']['num'], result['misses_per_clock']['den'])
        assert got_tok == expected_tok, (pa, pc, phi_a, phi_c, got_tok, expected_tok)
        assert got_clk == expected_clk, (pa, pc, phi_a, phi_c, got_clk, expected_clk)
        assert result['will_saturate'] is (expected_tok > 0)


@pytest.mark.parametrize('pa,pc,phi_a,phi_c', [
    (10007, 10009, 0, 1),
    (10007, 10009, 3, 5000),
    (10007, 10009, 10006, 10008),
    (100003, 100019, 0, 0),
    (100003, 100019, 1234, 98765),
])
def test_large_coprime_exact_and_fast(pa, pc, phi_a, phi_c):
    sim_ref = analyze_periodic_channel(
        pa, pc, arrival_phase=phi_a, service_phase=phi_c, max_cycle=100_000,
    )
    assert sim_ref['status'] == 'unknown'

    t0 = time.perf_counter()
    res = analyze_periodic_blocking_fast(pa, pc, arrival_phase=phi_a, service_phase=phi_c)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 10.0
    assert res['status'] == 'overrun'
    assert res['phase_shift_fix'] is None

    start = (phi_a - phi_c) % pc
    lo, hi = 0, pc - pa
    k = first_hit_mod(pa, pc, start, lo, hi)
    assert k is not None
    assert lo <= (start + k * pa) % pc <= hi
    if k > 0:
        assert not (lo <= (start + (k - 1) * pa) % pc <= hi)
    assert res['clock'] == phi_a + (1 + k) * pa


def test_large_coprime_zero_phase_matches_simulator():
    res = analyze_periodic_blocking_fast(10007, 10009, arrival_phase=0, service_phase=0)
    sim_ref = analyze_periodic_channel(10007, 10009, arrival_phase=0, service_phase=0)
    assert res['status'] == 'overrun'
    assert res['clock'] == sim_ref['clock'] == 10007
    assert res['phase_shift_fix'] is None


def test_phase_shift_remediation_and_non_applicable_cases():
    for period in range(2, 10):
        for phi in range(period):
            res = analyze_periodic_blocking_fast(
                period, period, arrival_phase=phi, service_phase=phi,
            )
            assert res['status'] == 'overrun'
            assert res['clock'] == phi + period
            fix = res['phase_shift_fix']
            assert fix is not None
            assert fix['type'] == 'shift_service_phase'
            assert fix['allowed_delta_mod'] == period
            assert fix['disallowed_delta_mod'] == [0]
            suggested = fix['suggested_service_phase']
            assert 0 <= suggested < period
            assert suggested != phi
            assert _simulate_blocking_first_overrun(period, period, phi, suggested) is None

    # Never emit a phase-shift recommendation when P_a < P_c or P_a == 1.
    for pa, pc in [(1, 1), (1, 2), (1, 5), (2, 3), (3, 5), (4, 7)]:
        for phi_a in range(pa):
            for phi_c in range(pc):
                res = analyze_periodic_blocking_fast(
                    pa, pc, arrival_phase=phi_a, service_phase=phi_c,
                )
                assert res['status'] == 'overrun'
                assert res['phase_shift_fix'] is None


def test_first_hit_mod_edge_cases():
    assert first_hit_mod(0, 5, 2, 2, 4) == 0
    assert first_hit_mod(0, 5, 1, 2, 4) is None
    assert first_hit_mod(2, 6, 1, 0, 0) is None
    assert first_hit_mod(2, 6, 1, 2, 2) is None
    assert first_hit_mod(2, 6, 1, 3, 3) == 1
    assert first_hit_mod(1, 1, 0, 0, 0) == 0
    assert first_hit_mod(-1, 5, 0, 4, 4) == 1
    assert first_hit_mod(10**9 + 7, 10**9 + 9, 123456789, 42, 42) is not None
    k = first_hit_mod(10**9 + 7, 10**9 + 9, 123456789, 42, 42)
    assert (123456789 + k * (10**9 + 7)) % (10**9 + 9) == 42


@pytest.mark.parametrize('mask', [0x1, 0x2, 0x5, 0x7, 0xe])
def test_partial_accept_mask_unsupported(mask):
    res_block = analyze_periodic_blocking_fast(3, 3, accept=mask)
    assert res_block == {
        'status': 'unsupported',
        'reason': 'Partial tag masks require periodic_channel simulation',
    }
    res_tap = analyze_standalone_tap_rate(3, 3, accept=mask)
    assert res_tap == {
        'status': 'unsupported',
        'reason': 'Partial tag masks require periodic simulation',
    }


def test_tap_accept_zero_unsupported():
    res_tap = analyze_standalone_tap_rate(3, 3, accept=0x0)
    assert res_tap == {
        'status': 'unsupported',
        'reason': 'Partial tag masks require periodic simulation',
    }


@pytest.mark.parametrize('kwargs', [
    {'arrival_period': True, 'service_period': 2},
    {'arrival_period': 2, 'service_period': False},
    {'arrival_period': 2, 'service_period': 2, 'arrival_phase': True},
    {'arrival_period': 2, 'service_period': 2, 'service_phase': False},
    {'arrival_period': 2, 'service_period': 2, 'accept': True},
    {'arrival_period': 0, 'service_period': 2},
    {'arrival_period': -1, 'service_period': 2},
    {'arrival_period': 2, 'service_period': 0},
    {'arrival_period': 2, 'service_period': -3},
    {'arrival_period': 2, 'service_period': 2, 'arrival_phase': -1},
    {'arrival_period': 2, 'service_period': 2, 'arrival_phase': 2},
    {'arrival_period': 2, 'service_period': 2, 'service_phase': -1},
    {'arrival_period': 2, 'service_period': 2, 'service_phase': 2},
    {'arrival_period': 2, 'service_period': 2, 'accept': -1},
    {'arrival_period': 2, 'service_period': 2, 'accept': 0x10},
    {'arrival_period': 2.0, 'service_period': 2},
])
def test_invalid_inputs_rejected(kwargs):
    with pytest.raises(ValueError):
        analyze_periodic_blocking_fast(**kwargs)
    with pytest.raises(ValueError):
        analyze_standalone_tap_rate(**kwargs)


@pytest.mark.parametrize('args', [
    (True, 5, 0, 0, 1),
    (1, 0, 0, 0, 0),
    (1, -5, 0, 0, 0),
    (1, 5, 0, 3, 2),
    (1, 5, 0, -1, 2),
    (1, 5, 0, 0, 5),
])
def test_first_hit_mod_invalid_inputs(args):
    with pytest.raises(ValueError):
        first_hit_mod(*args)
