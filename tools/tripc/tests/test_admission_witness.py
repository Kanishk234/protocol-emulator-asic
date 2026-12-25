import ast
import importlib.util
from math import lcm
from pathlib import Path
import sys

import pytest

from tripc import admission_witness as aw
from tripc.admission_witness import (
    build_counterexample_witness,
    build_gcd_certificate,
    build_periodic_orbit_witness,
    image_hash,
    verify_witness,
)


def _image(connect):
    return {'connect': connect, 'lanes': {}, 'pins': {}, 'own': [], 'routines': [], 'sram': []}


def _periodic_schedule(producer, p_a, consumers, *, phi_a=0, arrival_tags=None):
    sched = {
        'mode': 'periodic',
        'producer': producer,
        'arrival_period': p_a,
        'arrival_phase': phi_a,
        'consumers': consumers,
    }
    if arrival_tags is not None:
        sched['arrival_tags'] = arrival_tags
    return sched


def test_import_isolation_ast_and_fresh_load():
    path = Path(aw.__file__).resolve()
    tree = ast.parse(path.read_text(encoding='utf-8'))
    forbidden = {'tripsim', 'admission', 'periodic_channel', 'periodic_math'}
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split('.')[0])
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, 'admission_witness.py must not use relative imports'
            if node.module:
                imported.update(node.module.split('.'))
    assert imported.isdisjoint(forbidden), f'Forbidden imports found: {imported & forbidden}'
    assert imported <= sys.stdlib_module_names, f'Non-stdlib imports: {imported - sys.stdlib_module_names}'

    # Verify loading standalone without tripc/tripsim on sys.modules.
    spec = importlib.util.spec_from_file_location('_isolated_admission_witness', path)
    mod = importlib.util.module_from_spec(spec)
    before = set(sys.modules)
    spec.loader.exec_module(mod)
    newly_loaded = set(sys.modules) - before
    assert not any(
        part in forbidden for name in newly_loaded for part in name.split('.')
    ), f'Transitively imported forbidden modules: {newly_loaded}'


def test_periodic_orbit_nonzero_prefix_valid_transition():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 1}}
    )
    # At clock 0 valid=0; at clock 3 valid=1 (present=0); at clock 6 valid=1 (present=0).
    witness = build_periodic_orbit_witness(image, 'HOST_IN', prefix_clocks=3, orbit_clocks=3)
    res = verify_witness(image, schedule, witness)
    assert res == {'valid': True, 'kind': 'periodic_orbit', 'errors': [], 'clocks_replayed': 6}

    # prefix_clocks=0 must fail because state(0) has valid=0 != state(3) valid=1.
    bad_prefix = build_periodic_orbit_witness(image, 'HOST_IN', prefix_clocks=0, orbit_clocks=3)
    res_bad = verify_witness(image, schedule, bad_prefix)
    assert res_bad['valid'] is False
    assert any('mismatch' in e for e in res_bad['errors'])


def test_periodic_orbit_multicast_blocking_and_tap_and_filtered_tags():
    image = _image([
        ['L0.I0', 'HOST_IN', 'blocking', 0b0001],  # accepts tag 0 only
        ['L1.I0', 'HOST_IN', 'blocking', 0b0100],  # accepts tag 2 only
        ['L2.I0', 'HOST_IN', 'tap', 0b0101],       # tap never blocks
    ])
    schedule = _periodic_schedule(
        'HOST_IN', 2,
        {
            'L0.I0': {'service_period': 4, 'service_phase': 1},
            'L1.I0': {'service_period': 4, 'service_phase': 3},
            'L2.I0': {'service_period': 10, 'service_phase': 0},
        },
        arrival_tags=[0, 2],
    )
    base = lcm(2 * 2, 4, 4, 10)
    assert base == 20
    witness = build_periodic_orbit_witness(image, 'HOST_IN', prefix_clocks=base, orbit_clocks=base)
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is True
    assert res['clocks_replayed'] == 2 * base


def test_periodic_orbit_filtered_tag_clears_without_service():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0b0001]])
    # Tag 1 is filtered at the next clock edge even though L0.I0 never serves it fast enough.
    schedule = _periodic_schedule(
        'HOST_IN', 2,
        {'L0.I0': {'service_period': 5, 'service_phase': 0}},
        arrival_tags=[1],
    )
    base = lcm(2, 5)
    witness = build_periodic_orbit_witness(image, 'HOST_IN', prefix_clocks=base, orbit_clocks=base)
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is True


def test_periodic_orbit_cross_check_last_binding_wins():
    # L1.I0 initially bound to HOST_IN, then rebound to OTHER => complete set for HOST_IN is {L0.I0}.
    image = _image([
        ['L0.I0', 'HOST_IN', 'blocking', 0xf],
        ['L1.I0', 'HOST_IN', 'blocking', 0xf],
        ['L1.I0', 'OTHER', 'blocking', 0xf],
    ])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 1}}
    )
    witness = build_periodic_orbit_witness(image, 'HOST_IN', prefix_clocks=3, orbit_clocks=3)
    assert verify_witness(image, schedule, witness)['valid'] is True

    # Including the rebound port L1.I0 must fail.
    bad_sched = _periodic_schedule(
        'HOST_IN', 3, {
            'L0.I0': {'service_period': 3, 'service_phase': 1},
            'L1.I0': {'service_period': 3, 'service_phase': 1},
        }
    )
    assert verify_witness(image, bad_sched, witness)['valid'] is False


def test_counterexample_trace_periodic_and_culprits():
    image = _image([
        ['L0.I0', 'HOST_IN', 'blocking', 0xf],
        ['L1.I0', 'HOST_IN', 'blocking', 0xf],
        ['L2.I0', 'HOST_IN', 'tap', 0xf],
    ])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {
            'L0.I0': {'service_period': 3, 'service_phase': 1},  # drains at clock 1
            'L1.I0': {'service_period': 3, 'service_phase': 0},  # still blocked at clock 3
            'L2.I0': {'service_period': 9, 'service_phase': 0},  # tap, never a culprit
        }
    )
    witness = build_counterexample_witness(image, 'HOST_IN', 3, direct_culprits=['L1.I0'])
    res = verify_witness(image, schedule, witness)
    assert res == {'valid': True, 'kind': 'counterexample_trace', 'errors': [], 'clocks_replayed': 4}

    # Optional direct_culprits omitted also works.
    witness_no_culp = build_counterexample_witness(image, 'HOST_IN', 3)
    assert verify_witness(image, schedule, witness_no_culp)['valid'] is True


def test_counterexample_trace_bounded_offers_and_take_edges():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = {
        'mode': 'bounded_trace',
        'producer': 'HOST_IN',
        'offers': [(0, 0), (2, 0), (3, 0)],
        'consumers': {'L0.I0': {'take_edges': [1, 3]}},
    }
    # clk 0 load, clk 1 take, clk 2 load, clk 3 overrun (take at clk 3 doesn't free clk 3).
    witness = build_counterexample_witness(image, 'HOST_IN', 3, direct_culprits=['L0.I0'])
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is True
    assert res['clocks_replayed'] == 4


def test_counterexample_trace_bounded_burst_and_stall():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = {
        'mode': 'bounded_trace',
        'producer': 'HOST_IN',
        'burst': {'count': 4, 'start': 0, 'period': 2, 'tags': [0]},
        'consumers': {'L0.I0': {'service_period': 2, 'service_phase': 1, 'stall_start': 2, 'stall_len': 3}},
    }
    # clk 0 load, clk 1 take, clk 2 load, clk 3 stalled, clk 4 overrun.
    witness = build_counterexample_witness(image, 'HOST_IN', 4, direct_culprits=['L0.I0'])
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is True
    assert res['clocks_replayed'] == 5


def test_counterexample_trace_bounded_stall_only():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = {
        'mode': 'bounded_trace',
        'producer': 'HOST_IN',
        'offers': [{'clock': 1, 'tag': 0}, {'clock': 3, 'tag': 0}],
        'consumers': {'L0.I0': {'stall_start': 1, 'stall_len': 3}},
    }
    witness = build_counterexample_witness(image, 'HOST_IN', 3, direct_culprits=['L0.I0'])
    assert verify_witness(image, schedule, witness)['valid'] is True


def test_gcd_certificate_positive_cases():
    image_full = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    image_zero = _image([['L0.I0', 'HOST_IN', 'blocking', 0x0]])

    # accept=0x0: P_a>=2 no_overrun, P_a==1 overrun at phi_a+1.
    s0_ok = _periodic_schedule('HOST_IN', 2, {'L0.I0': {'service_period': 100}})
    w0_ok = build_gcd_certificate(image_zero, 'HOST_IN', 'L0.I0', 'no_overrun')
    assert verify_witness(image_zero, s0_ok, w0_ok)['valid'] is True

    s0_bad = _periodic_schedule('HOST_IN', 1, {'L0.I0': {'service_period': 1}})
    w0_bad = build_gcd_certificate(image_zero, 'HOST_IN', 'L0.I0', 'overrun', first_reject_clock=1)
    assert verify_witness(image_zero, s0_bad, w0_bad)['valid'] is True

    # accept=0xf: P_a > P_c no_overrun.
    s_slow = _periodic_schedule('HOST_IN', 5, {'L0.I0': {'service_period': 4}})
    w_slow = build_gcd_certificate(image_full, 'HOST_IN', 'L0.I0', 'no_overrun')
    assert verify_witness(image_full, s_slow, w_slow)['valid'] is True

    # accept=0xf: P_a == P_c >= 2, phi_a != phi_c no_overrun; phi_a == phi_c overrun at phi_a + P_a.
    s_eq_ok = _periodic_schedule('HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 1}})
    assert verify_witness(image_full, s_eq_ok, w_slow)['valid'] is True

    s_eq_bad = _periodic_schedule('HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 0}})
    w_eq_bad = build_gcd_certificate(image_full, 'HOST_IN', 'L0.I0', 'overrun', first_reject_clock=3)
    assert verify_witness(image_full, s_eq_bad, w_eq_bad)['valid'] is True

    # accept=0xf: P_a == 1 overrun at phi_a + 1.
    s_p1 = _periodic_schedule('HOST_IN', 1, {'L0.I0': {'service_period': 1}})
    w_p1 = build_gcd_certificate(image_full, 'HOST_IN', 'L0.I0', 'overrun', first_reject_clock=1)
    assert verify_witness(image_full, s_p1, w_p1)['valid'] is True

    # accept=0xf: 2 <= P_a < P_c matches independent replay for all small schedules.
    for p_a in range(2, 12):
        for phi_a in range(p_a):
            for p_c in range(p_a + 1, 16):
                for phi_c in range(p_c):
                    sched = _periodic_schedule(
                        'HOST_IN', p_a,
                        {'L0.I0': {'service_period': p_c, 'service_phase': phi_c}},
                        phi_a=phi_a,
                    )
                    _, expected_clock = aw._gcd_expected(p_a, phi_a, p_c, phi_c, 0xf)
                    w_gcd = build_gcd_certificate(
                        image_full, 'HOST_IN', 'L0.I0', 'overrun',
                        first_reject_clock=expected_clock,
                    )
                    assert verify_witness(image_full, sched, w_gcd)['valid'] is True
                    w_ce = build_counterexample_witness(
                        image_full, 'HOST_IN', expected_clock, direct_culprits=['L0.I0']
                    )
                    assert verify_witness(image_full, sched, w_ce)['valid'] is True


def test_gcd_certificate_huge_coprime_10007_10009():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    p_a, phi_a = 10007, 0
    p_c, phi_c = 10009, 1
    schedule = _periodic_schedule(
        'HOST_IN', p_a,
        {'L0.I0': {'service_period': p_c, 'service_phase': phi_c}},
        phi_a=phi_a,
    )
    # Cross-check exact first overrun via direct arithmetic loop:
    # t_k = k * 10007 fails to drain before t_{k+1} iff (k * 10007 - 1) % 10009 in {0, 1, 2}.
    expected = None
    for k in range(p_c):
        if (k * p_a - phi_c) % p_c <= p_c - p_a:
            expected = phi_a + (k + 1) * p_a
            break
    assert expected is not None

    w_ok = build_gcd_certificate(image, 'HOST_IN', 'L0.I0', 'overrun', first_reject_clock=expected)
    res = verify_witness(image, schedule, w_ok)
    assert res == {'valid': True, 'kind': 'gcd_certificate', 'errors': [], 'clocks_replayed': 0}

    # Shifted by -1 and +1 must both fail.
    for shift in (-1, 1):
        w_bad = build_gcd_certificate(
            image, 'HOST_IN', 'L0.I0', 'overrun', first_reject_clock=expected + shift
        )
        res_bad = verify_witness(image, schedule, w_bad)
        assert res_bad['valid'] is False
        assert any('first_reject_clock' in e for e in res_bad['errors'])


# --- Aggressive negative controls ---

def test_negative_wrong_sha256():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 1}}
    )
    witness = build_periodic_orbit_witness(image, 'HOST_IN', 3, 3)
    witness['compiled_image_sha256'] = '0' * 64
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is False
    assert any('sha256' in e for e in res['errors'])


def test_negative_fake_short_orbit():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 4, 'service_phase': 1}}
    )
    # base_period = 12; fake short orbit_clocks = 3 must be rejected.
    witness = build_periodic_orbit_witness(image, 'HOST_IN', 3, 3)
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is False
    assert any('base_period' in e for e in res['errors'])


def test_negative_omitted_slow_blocking_subscriber():
    image = _image([
        ['L0.I0', 'HOST_IN', 'blocking', 0xf],
        ['L1.I0', 'HOST_IN', 'blocking', 0xf],
    ])
    # Hide slow blocking subscriber L1.I0 from schedule['consumers'].
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 1}}
    )
    witness = build_periodic_orbit_witness(image, 'HOST_IN', 3, 3)
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is False
    assert any('complete subscriber set' in e for e in res['errors'])


def test_negative_periodic_orbit_on_overrunning_schedule():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = _periodic_schedule(
        'HOST_IN', 2, {'L0.I0': {'service_period': 3, 'service_phase': 1}}
    )
    witness = build_periodic_orbit_witness(image, 'HOST_IN', 6, 6)
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is False
    assert any('rejection' in e for e in res['errors'])


@pytest.mark.parametrize('bad_clock', [2, 4])
def test_negative_counterexample_shifted_by_one(bad_clock):
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 0}}
    )
    witness = build_counterexample_witness(image, 'HOST_IN', bad_clock)
    res = verify_witness(image, schedule, witness)
    assert res['valid'] is False


def test_negative_forged_direct_culprits():
    image = _image([
        ['L0.I0', 'HOST_IN', 'blocking', 0xf],
        ['L1.I0', 'HOST_IN', 'blocking', 0xf],
        ['L2.I0', 'HOST_IN', 'tap', 0xf],
    ])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {
            'L0.I0': {'service_period': 3, 'service_phase': 1},
            'L1.I0': {'service_period': 3, 'service_phase': 0},
            'L2.I0': {'service_period': 9, 'service_phase': 0},
        }
    )
    for bad in (['L0.I0'], ['L1.I0', 'L2.I0'], ['L2.I0'], []):
        witness = build_counterexample_witness(image, 'HOST_IN', 3, direct_culprits=bad)
        res = verify_witness(image, schedule, witness)
        assert res['valid'] is False
        assert any('direct_culprits' in e for e in res['errors'])


def test_negative_gcd_false_no_overrun_claims():
    image_full = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    s_eq = _periodic_schedule('HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 0}})
    w_eq = build_gcd_certificate(image_full, 'HOST_IN', 'L0.I0', 'no_overrun')
    assert verify_witness(image_full, s_eq, w_eq)['valid'] is False

    image_zero = _image([['L0.I0', 'HOST_IN', 'blocking', 0x0]])
    s_z1 = _periodic_schedule('HOST_IN', 1, {'L0.I0': {'service_period': 1}})
    w_z1 = build_gcd_certificate(image_zero, 'HOST_IN', 'L0.I0', 'no_overrun')
    assert verify_witness(image_zero, s_z1, w_z1)['valid'] is False


def test_negative_gcd_rejects_multicast_tap_and_partial_mask():
    image_tap = _image([
        ['L0.I0', 'HOST_IN', 'blocking', 0xf],
        ['L1.I0', 'HOST_IN', 'tap', 0xf],
    ])
    sched_tap = _periodic_schedule(
        'HOST_IN', 5, {
            'L0.I0': {'service_period': 2},
            'L1.I0': {'service_period': 2},
        }
    )
    w_tap = build_gcd_certificate(image_tap, 'HOST_IN', 'L0.I0', 'no_overrun')
    assert verify_witness(image_tap, sched_tap, w_tap)['valid'] is False

    image_partial = _image([['L0.I0', 'HOST_IN', 'blocking', 0b0001]])
    sched_partial = _periodic_schedule('HOST_IN', 5, {'L0.I0': {'service_period': 2}})
    w_partial = build_gcd_certificate(image_partial, 'HOST_IN', 'L0.I0', 'no_overrun')
    assert verify_witness(image_partial, sched_partial, w_partial)['valid'] is False

    # Overrun certificate omitting first_reject_clock must be rejected.
    image_full = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    sched_over = _periodic_schedule('HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 0}})
    w_missing_clk = build_gcd_certificate(image_full, 'HOST_IN', 'L0.I0', 'overrun')
    assert verify_witness(image_full, sched_over, w_missing_clk)['valid'] is False


def test_negative_boolean_and_malformed_fields_never_raise():
    image = _image([['L0.I0', 'HOST_IN', 'blocking', 0xf]])
    schedule = _periodic_schedule(
        'HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 1}}
    )
    # Non-dict witness
    assert verify_witness(image, schedule, None)['valid'] is False
    # Boolean for int in periodic_orbit
    w_bool = build_periodic_orbit_witness(image, 'HOST_IN', True, 3)
    assert verify_witness(image, schedule, w_bool)['valid'] is False
    w_bool2 = build_periodic_orbit_witness(image, 'HOST_IN', 3, True)
    assert verify_witness(image, schedule, w_bool2)['valid'] is False
    # Boolean for int in counterexample_trace
    w_ce_bool = build_counterexample_witness(image, 'HOST_IN', True)
    assert verify_witness(image, schedule, w_ce_bool)['valid'] is False
    # Unknown kind
    assert verify_witness(image, schedule, {'kind': 'bogus'})['valid'] is False
    # Wrong producer
    w_prod = build_periodic_orbit_witness(image, 'OTHER', 3, 3)
    assert verify_witness(image, schedule, w_prod)['valid'] is False
    # Missing field
    w_miss = {'kind': 'periodic_orbit', 'compiled_image_sha256': image_hash(image), 'producer': 'HOST_IN'}
    assert verify_witness(image, schedule, w_miss)['valid'] is False
    # max_clocks cap
    w_huge = build_periodic_orbit_witness(image, 'HOST_IN', 3, 30)
    assert verify_witness(image, schedule, w_huge, max_clocks=10)['valid'] is False
    # Boolean period in schedule
    bad_sched = _periodic_schedule('HOST_IN', True, {'L0.I0': {'service_period': 3}})
    assert verify_witness(image, bad_sched, build_periodic_orbit_witness(image, 'HOST_IN', 3, 3))['valid'] is False
    # Explicit None for first_reject_clock on gcd_certificate
    w_gcd_none = {
        'kind': 'gcd_certificate',
        'compiled_image_sha256': image_hash(image),
        'producer': 'HOST_IN',
        'consumer': 'L0.I0',
        'claim': 'overrun',
        'first_reject_clock': None,
    }
    s_eq = _periodic_schedule('HOST_IN', 3, {'L0.I0': {'service_period': 3, 'service_phase': 0}})
    assert verify_witness(image, s_eq, w_gcd_none)['valid'] is False
