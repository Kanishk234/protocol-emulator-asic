"""Tests for unconditional blocking TEG/HSDF throughput ceiling analysis."""
from fractions import Fraction
import random

import pytest

import tripc
from tripc.periodic_channel import analyze_compiled_pipeline
from tripc.throughput_graph import analyze_throughput
from tripsim import Chip


def _frac(entry):
    return Fraction(entry['num'], entry['den'])


def _measure_steady_state(image, *, fire_period=1, external_periods=None,
                          warmup=60, measure=300, sink='HOST_OUT'):
    """Drive a compiled unconditional forwarding image self-timed in tripsim."""
    ext = external_periods or {}
    chip = Chip(fire_period=fire_period)
    tripc.load(chip, image)
    # Control external pin endpoints explicitly via external_periods instead of
    # letting unconfigured PinUnits auto-drain U*.tx every clock.
    chip.live = chip.units_run = False

    sources = sorted({
        prod for port, prod, mode, _ in _final_bindings(image['connect'])
        if mode == 'blocking' and prod in ('HOST_IN',) or (mode == 'blocking' and prod.endswith('.rx'))
    })
    sinks = sorted({
        port for port, prod, mode, _ in _final_bindings(image['connect'])
        if mode == 'blocking' and (port == 'HOST_OUT' or port.endswith('.tx'))
    })

    last_prod_load = {name: -10**9 for name in sources}
    last_sink_take = {name: -10**9 for name in sinks}
    sink_counts = {name: 0 for name in sinks}
    warmup_counts = {}

    total = warmup + measure
    for clock in range(total):
        if clock == warmup:
            warmup_counts = dict(sink_counts)

        for name in sources:
            prod = chip.fabric.producers[name]
            period = ext.get(name, 1)
            if prod.free() and clock - last_prod_load[name] >= period:
                prod.load(0, clock)
                last_prod_load[name] = clock

        for name in sinks:
            if name == 'HOST_OUT':
                port = chip.fabric.ports[name]
                period = ext.get(name, 1)
                if port.avail() and clock - last_sink_take[name] >= period:
                    port.take()
                    last_sink_take[name] = clock
                    sink_counts[name] += 1
            else:
                port = chip.fabric.ports[name]
                period = ext.get(name, 1)
                if port.avail() and clock - last_sink_take[name] >= period:
                    port.take()
                    last_sink_take[name] = clock
                    sink_counts[name] += 1

        # Step chip without HOST_OUT auto-drain competing with our explicit sink rate.
        saved_depth = chip.host_fifo_depth
        chip.host_fifo_depth = 0
        chip.step()
        chip.host_fifo_depth = saved_depth

    return Fraction(sink_counts[sink] - warmup_counts[sink], measure)


def _final_bindings(connections):
    final = {}
    for port, producer, mode, accept in connections:
        final[port] = (producer, mode, accept)
    return [(port, prod, mode, accept) for port, (prod, mode, accept) in final.items()]


@pytest.mark.parametrize('fire_period,expected_lam,exact_match', [
    (1, Fraction(3, 1), True),
    (2, Fraction(3, 1), False),  # global clock phase-gating yields 1/4 <= 1/3
    (3, Fraction(3, 1), True),
    (4, Fraction(4, 1), True),
])
def test_one_hop_pipeline_matches_tripsim(fire_period, expected_lam, exact_match):
    image, _ = tripc.compile_text("""program one_hop
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0, deq
""")
    result = analyze_throughput(image, fire_period=fire_period)
    assert result['status'] == 'asymptotic_bound'
    assert result['model'] == 'teg_hsdf'
    assert result['guarantee_kind'] == 'asymptotic_rate_ceiling'
    assert result['phase_aligned_zero_loss_proven'] is False
    assert _frac(result['lambda_max_clocks_per_token']) == expected_lam
    assert _frac(result['theta_max_tokens_per_clock']) == Fraction(1, 1) / expected_lam
    assert result['critical_cycle']
    assert result['ignored_tap_bindings'] == []

    theta = _frac(result['theta_max_tokens_per_clock'])
    measured = _measure_steady_state(image, fire_period=fire_period, warmup=60, measure=360)
    assert measured <= theta
    if exact_match:
        assert abs(measured - theta) <= Fraction(1, 360)
    else:
        assert abs(measured - Fraction(1, 4)) <= Fraction(1, 360)

    # Cross-check against periodic_channel: arrival_period == lambda_max is
    # only overrun-free for a phase-aligned arrival (phase = period - 1 here),
    # NOT for arbitrary phase (e.g. phase 0 overruns when fire_period >= 3).
    period = expected_lam.numerator if exact_match else 4
    checked = analyze_compiled_pipeline(image, {
        'lane': 'L0',
        'arrival_period': period,
        'arrival_phase': period - 1 if fire_period >= 3 else 0,
        'service_period': 1,
        'fire_period': fire_period,
    })
    assert checked['status'] == 'no_overrun'
    if fire_period >= 3:
        bad_phase = analyze_compiled_pipeline(image, {
            'lane': 'L0',
            'arrival_period': period,
            'arrival_phase': 0,
            'service_period': 1,
            'fire_period': fire_period,
        })
        assert bad_phase['status'] == 'overrun'


@pytest.mark.parametrize('fire_period,expected_lam,expected_measured', [
    (1, Fraction(3, 1), Fraction(1, 3)),
    (2, Fraction(3, 1), Fraction(1, 4)),  # global clock phase-gating yields 1/4 <= 1/3
    (3, Fraction(3, 1), Fraction(1, 6)),  # L1 eval gated by mod 3 yields 1/6 <= 1/3
])
def test_two_hop_pipeline_matches_tripsim(fire_period, expected_lam, expected_measured):
    image, _ = tripc.compile_text("""program two_hop
connect L0.I0 <- HOST_IN
connect L1.I0 <- L0.O1
connect HOST_OUT <- L1.O0
lane L0:
    slot urgent: do MOV O1 <- I0, deq
lane L1:
    slot urgent: do MOV O0 <- I0, deq
""")
    result = analyze_throughput(image, fire_period=fire_period)
    assert result['status'] == 'asymptotic_bound'
    assert _frac(result['lambda_max_clocks_per_token']) == expected_lam
    theta = _frac(result['theta_max_tokens_per_clock'])
    assert theta == Fraction(1, 1) / expected_lam

    measured = _measure_steady_state(image, fire_period=fire_period, warmup=60, measure=360)
    assert measured <= theta
    assert abs(measured - expected_measured) <= Fraction(1, 360)

    checked = analyze_compiled_pipeline(image, {
        'lanes': ['L0', 'L1'],
        'arrival_period': (Fraction(1, 1) / expected_measured).numerator,
        'service_period': 1,
        'fire_period': fire_period,
    })
    assert checked['status'] == 'no_overrun'


def test_multicast_slow_blocking_sink_vs_slow_tap():
    base_src = """program multicast
connect L0.I0 <- HOST_IN
connect L1.I0 <- L0.O1
connect HOST_OUT <- L1.O0
connect U0.tx <- L1.O0
lane L0:
    slot urgent: do MOV O1 <- I0, deq
lane L1:
    slot urgent: do MOV O0 <- I0, deq
"""
    base_img, _ = tripc.compile_text(base_src)
    res = analyze_throughput(base_img, external_periods={'U0.tx': 5})
    assert res['status'] == 'asymptotic_bound'
    assert _frac(res['lambda_max_clocks_per_token']) == Fraction(5, 1)
    assert _frac(res['theta_max_tokens_per_clock']) == Fraction(1, 5)
    assert res['critical_cycle'] == [{
        'from': 'U0.tx', 'to': 'U0.tx', 'w': 5, 'm': 1, 'kind': 'external_period',
    }]
    measured = _measure_steady_state(base_img, external_periods={'U0.tx': 5}, warmup=60, measure=300)
    assert measured <= Fraction(1, 5)
    assert abs(measured - Fraction(1, 5)) <= Fraction(1, 300)

    # Adding a slow tap MUST NOT reduce theta_max and MUST appear in ignored_tap_bindings.
    tap_src = base_src + 'connect U1.tx <- L1.O0 tap\n'
    tap_img, _ = tripc.compile_text(tap_src)
    res_tap = analyze_throughput(tap_img, external_periods={'U0.tx': 5, 'U1.tx': 10})
    assert res_tap['status'] == 'asymptotic_bound'
    assert _frac(res_tap['lambda_max_clocks_per_token']) == Fraction(5, 1)
    assert _frac(res_tap['theta_max_tokens_per_clock']) == Fraction(1, 5)
    assert res_tap['ignored_tap_bindings'] == [['U1.tx', 'L1.O0', 0xf]]

    # A slow tap alone (without slow blocking sink) MUST NOT throttle L1.
    no_slow_blocking = analyze_throughput(tap_img, external_periods={'U1.tx': 10})
    assert _frac(no_slow_blocking['theta_max_tokens_per_clock']) == Fraction(1, 3)


def test_pin_turnaround_does_not_create_false_cycle():
    image, _ = tripc.compile_text("""program turnaround
connect L0.I0 <- U0.rx
connect U0.tx <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0, deq
""")
    result = analyze_throughput(image)
    assert result['status'] == 'asymptotic_bound'
    assert 'deadlock_cycle' not in result
    assert _frac(result['lambda_max_clocks_per_token']) == Fraction(3, 1)
    assert _frac(result['theta_max_tokens_per_clock']) == Fraction(1, 3)
    assert result['phase_aligned_zero_loss_proven'] is False

    # Slowing U0.tx should not create a fake edge into U0.rx.
    slow_tx = analyze_throughput(image, external_periods={'U0.tx': 7})
    assert slow_tx['status'] == 'asymptotic_bound'
    assert _frac(slow_tx['lambda_max_clocks_per_token']) == Fraction(7, 1)
    assert slow_tx['critical_cycle'] == [{
        'from': 'U0.tx', 'to': 'U0.tx', 'w': 7, 'm': 1, 'kind': 'external_period',
    }]


def test_closed_forwarding_ring_deadlock():
    image, _ = tripc.compile_text("""program ring_deadlock
connect L0.I0 <- L1.O1
connect L1.I0 <- L0.O1
lane L0:
    slot urgent: do MOV O1 <- I0, deq
lane L1:
    slot urgent: do MOV O1 <- I0, deq
""")
    result = analyze_throughput(image)
    assert result['status'] == 'deadlock'
    assert result['model'] == 'teg_hsdf'
    assert result['guarantee_kind'] == 'asymptotic_rate_ceiling'
    assert result['phase_aligned_zero_loss_proven'] is False
    assert result['lambda_max_clocks_per_token'] is None
    assert result['theta_max_tokens_per_clock'] == {'num': 0, 'den': 1}
    cycle = result['deadlock_cycle']
    assert cycle
    assert all(edge['m'] == 0 for edge in cycle)
    assert cycle[0]['from'] == cycle[-1]['to']
    for a, b in zip(cycle, cycle[1:]):
        assert a['to'] == b['from']


@pytest.mark.parametrize('src,reason_fragment', [
    (
        """program cond
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: when I0 is DATA do MOV O0 <- I0, deq
""",
        'unconditional forwarding slot',
    ),
    (
        """program with_call
routine helper:
    ret
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: do CALL helper
""",
        'unconditional forwarding slot',
    ),
    (
        """program multi_slot
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0, deq
    slot: do MOV O1 <- zero
""",
        'unconditional forwarding slot',
    ),
    (
        """program no_deq
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0
""",
        'unconditional forwarding slot',
    ),
    (
        """program dangling_input
connect L0.I0 <- HOST_IN
connect L0.I1 <- U0.rx
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0, deq
""",
        'dangling unused blocking input',
    ),
])
def test_unsupported_configurations(src, reason_fragment):
    image, _ = tripc.compile_text(src)
    result = analyze_throughput(image)
    assert result['status'] == 'unsupported'
    assert result['phase_aligned_zero_loss_proven'] is False
    assert reason_fragment in result['reason']


@pytest.mark.parametrize('kwargs', [
    {'fire_period': 0},
    {'fire_period': -2},
    {'fire_period': True},
    {'fire_period': '1'},
    {'external_periods': {'HOST_IN': 0}},
    {'external_periods': {'HOST_OUT': -1}},
    {'external_periods': {'U0.tx': True}},
    {'external_periods': {'L0': 2}},
    {'external_periods': 123},
    {'max_iters': 0},
])
def test_invalid_arguments_raise_value_error(kwargs):
    image, _ = tripc.compile_text("""program valid
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0, deq
""")
    with pytest.raises(ValueError):
        analyze_throughput(image, **kwargs)


def test_duplicate_connect_last_binding_wins():
    # Overwrite a deadlock edge with HOST_IN -> becomes bounded.
    rewired, _ = tripc.compile_text("""program rewired
connect L0.I0 <- L1.O1
connect L1.I0 <- L0.O1
connect L1.I0 <- HOST_IN
connect HOST_OUT <- L0.O1
lane L0:
    slot urgent: do MOV O1 <- I0, deq
lane L1:
    slot urgent: do MOV O1 <- I0, deq
""")
    res = analyze_throughput(rewired)
    assert res['status'] == 'asymptotic_bound'
    assert _frac(res['theta_max_tokens_per_clock']) == Fraction(1, 3)

    # Overwrite a blocking binding with a tap -> excluded from backpressure.
    tap_override, _ = tripc.compile_text("""program tap_override
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
connect U0.tx <- L0.O0
connect U0.tx <- L0.O0 tap
lane L0:
    slot urgent: do MOV O0 <- I0, deq
""")
    res_tap = analyze_throughput(tap_override, external_periods={'U0.tx': 9})
    assert res_tap['status'] == 'asymptotic_bound'
    assert _frac(res_tap['theta_max_tokens_per_clock']) == Fraction(1, 3)
    assert res_tap['ignored_tap_bindings'] == [['U0.tx', 'L0.O0', 0xf]]

    # Overwrite a tap binding with a blocking binding -> included in backpressure.
    block_override, _ = tripc.compile_text("""program block_override
connect L0.I0 <- HOST_IN
connect HOST_OUT <- L0.O0
connect U0.tx <- L0.O0 tap
connect U0.tx <- L0.O0
lane L0:
    slot urgent: do MOV O0 <- I0, deq
""")
    res_blk = analyze_throughput(block_override, external_periods={'U0.tx': 9})
    assert res_blk['status'] == 'asymptotic_bound'
    assert _frac(res_blk['theta_max_tokens_per_clock']) == Fraction(1, 9)
    assert res_blk['ignored_tap_bindings'] == []


def test_dynamic_lane_names_not_hardcoded():
    # Reuse slot word from a compiled lane, renaming lanes to LA/LB.
    sample, _ = tripc.compile_text("""program sample
lane L0:
    slot urgent: do MOV O1 <- I0, deq
""")
    slot_word = sample['lanes']['L0']['slots']
    image = {
        'program': 'custom_names',
        'connect': [
            ['LA.I0', 'HOST_IN', 'blocking', 0xf],
            ['LB.I0', 'LA.O1', 'blocking', 0xf],
            ['HOST_OUT', 'LB.O1', 'blocking', 0xf],
        ],
        'lanes': {
            'LA': {'slots': slot_word},
            'LB': {'slots': slot_word},
        },
    }
    res = analyze_throughput(image, external_periods={'HOST_OUT': 4})
    assert res['status'] == 'asymptotic_bound'
    assert _frac(res['lambda_max_clocks_per_token']) == Fraction(4, 1)
    assert _frac(res['theta_max_tokens_per_clock']) == Fraction(1, 4)


def test_random_sweep_against_tripsim():
    rng = random.Random(0xC0FFEE)
    checked = 0
    for idx in range(120):
        hops = rng.choice([1, 2])
        fire_period = rng.choice([1, 2, 3])
        if hops == 1:
            lane = rng.choice(['L0', 'L1'])
            in_port = rng.choice(['I0', 'I1'])
            out_port = rng.choice(['O0', 'O1'])
            lines = [
                f'program rand_{idx}',
                f'connect {lane}.{in_port} <- HOST_IN',
                f'connect HOST_OUT <- {lane}.{out_port}',
            ]
            last_prod = f'{lane}.{out_port}'
            lane_defs = [f'lane {lane}:\n    slot urgent: do MOV {out_port} <- {in_port}, deq']
        else:
            l0, l1 = ('L0', 'L1') if rng.random() < 0.5 else ('L1', 'L0')
            in0 = rng.choice(['I0', 'I1'])
            in1 = rng.choice(['I0', 'I1'])
            import tripwire_spec as spec
            legal_inter = [
                src.split('.')[1] for src in spec.LEGAL_SOURCES[f'{l1}.{in1}']
                if src.startswith(f'{l0}.')
            ]
            out0 = rng.choice(legal_inter)
            out1 = rng.choice(['O0', 'O1'])
            lines = [
                f'program rand_{idx}',
                f'connect {l0}.{in0} <- HOST_IN',
                f'connect {l1}.{in1} <- {l0}.{out0}',
                f'connect HOST_OUT <- {l1}.{out1}',
            ]
            last_prod = f'{l1}.{out1}'
            lane_defs = [
                f'lane {l0}:\n    slot urgent: do MOV {out0} <- {in0}, deq',
                f'lane {l1}:\n    slot urgent: do MOV {out1} <- {in1}, deq',
            ]

        ext = {}
        if rng.random() < 0.5:
            ext['HOST_IN'] = rng.randint(1, 7)
        if rng.random() < 0.5:
            ext['HOST_OUT'] = rng.randint(1, 7)

        if rng.random() < 0.5:
            lines.append(f'connect U0.tx <- {last_prod}')
            if rng.random() < 0.7:
                ext['U0.tx'] = rng.randint(1, 8)
        if rng.random() < 0.4:
            lines.append(f'connect U1.tx <- {last_prod} tap')
            ext['U1.tx'] = rng.randint(6, 12)

        source = '\n'.join(lines + lane_defs)
        image, _ = tripc.compile_text(source)
        result = analyze_throughput(image, fire_period=fire_period, external_periods=ext)
        assert result['status'] == 'asymptotic_bound', source
        assert result['phase_aligned_zero_loss_proven'] is False
        theta = _frac(result['theta_max_tokens_per_clock'])
        measured = _measure_steady_state(
            image, fire_period=fire_period, external_periods=ext,
            warmup=60, measure=240, sink='HOST_OUT',
        )
        # Allow at most 1 token edge effect in the finite measurement window.
        assert measured <= theta + Fraction(1, 240), (source, fire_period, ext, measured, theta)
        if fire_period == 1:
            assert abs(measured - theta) <= Fraction(1, 240), (source, ext, measured, theta)
        checked += 1

    assert checked == 120
