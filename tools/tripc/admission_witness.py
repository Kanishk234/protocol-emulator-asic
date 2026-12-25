"""Standalone zero-trust verifier for TRIPWIRE Issue #9 admission witnesses.

Pure Python stdlib only. Replays ARCHITECTURE.md §4 / §14 F1-F7 fabric rules
independently from scratch and never imports tripc analyzers or tripsim.
"""
import hashlib
import json
import math

DEFAULT_MAX_CLOCKS = 500_000


def _is_int(value):
    return type(value) is int


def image_hash(image):
    """Canonical SHA-256 hex digest of a compiled tripc image."""
    payload = json.dumps(image, sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(payload).hexdigest()


def _extract_subscribers(image, producer):
    """Return (subscribers_dict, errors) using last-binding-wins on image['connect']."""
    if not isinstance(image, dict) or 'connect' not in image:
        return None, ['image must be a dict containing "connect"']
    connect = image['connect']
    if not isinstance(connect, (list, tuple)):
        return None, ['image["connect"] must be a list or tuple']
    final = {}
    for idx, entry in enumerate(connect):
        if not isinstance(entry, (list, tuple)) or len(entry) != 4:
            return None, [f'image["connect"][{idx}] must be a 4-tuple (port, producer, mode, accept)']
        port, src, mode, accept = entry
        if not isinstance(port, str) or not port:
            return None, [f'image["connect"][{idx}] has invalid port name']
        if not isinstance(src, str) or not src:
            return None, [f'image["connect"][{idx}] has invalid producer name']
        if mode not in ('blocking', 'tap'):
            return None, [f'image["connect"][{idx}] has invalid mode {mode!r}']
        if not _is_int(accept) or not 0 <= accept <= 0xf:
            return None, [f'image["connect"][{idx}] has invalid accept mask {accept!r}']
        final[port] = (src, mode, accept)
    subs = {
        port: (mode, accept)
        for port, (src, mode, accept) in final.items()
        if src == producer
    }
    return subs, []


def _parse_arrival_tags(raw, label='arrival_tags'):
    if not isinstance(raw, (list, tuple)) or not raw:
        return None, [f'{label} must be a nonempty list or tuple of ints in 0..3']
    tags = []
    for tag in raw:
        if not _is_int(tag) or not 0 <= tag <= 3:
            return None, [f'{label} entries must be ints in 0..3']
        tags.append(tag)
    return tuple(tags), []


def _parse_periodic_schedule(schedule, subs):
    """Validate and normalize a mode='periodic' schedule."""
    errors = []
    if not _is_int(schedule.get('arrival_period')) or schedule['arrival_period'] <= 0:
        errors.append('schedule["arrival_period"] must be a positive int')
        return None, errors
    p_a = schedule['arrival_period']

    if 'arrival_phase' in schedule:
        phi_a = schedule['arrival_phase']
        if not _is_int(phi_a) or not 0 <= phi_a < p_a:
            errors.append('schedule["arrival_phase"] must be an int in 0..arrival_period-1')
    else:
        phi_a = 0

    if 'arrival_tags' in schedule:
        tags, tag_errs = _parse_arrival_tags(schedule['arrival_tags'])
        errors.extend(tag_errs)
    else:
        tags = (0,)

    consumers_raw = schedule['consumers']
    consumers = {}
    for port in sorted(subs):
        cfg = consumers_raw[port]
        if not isinstance(cfg, dict):
            errors.append(f'schedule["consumers"][{port!r}] must be a dict')
            continue
        p_c = cfg.get('service_period')
        if not _is_int(p_c) or p_c <= 0:
            errors.append(f'{port}: service_period must be a positive int')
            continue
        if 'service_phase' in cfg:
            phi_c = cfg['service_phase']
            if not _is_int(phi_c) or not 0 <= phi_c < p_c:
                errors.append(f'{port}: service_phase must be an int in 0..service_period-1')
                continue
        else:
            phi_c = 0
        consumers[port] = (p_c, phi_c)

    if errors:
        return None, errors
    return {
        'mode': 'periodic',
        'arrival_period': p_a,
        'arrival_phase': phi_a,
        'arrival_tags': tags,
        'consumers': consumers,
    }, []


def _parse_bounded_trace_schedule(schedule, subs):
    """Validate and normalize a mode='bounded_trace' schedule."""
    errors = []
    has_offers = 'offers' in schedule
    has_burst = 'burst' in schedule
    if has_offers == has_burst:
        return None, ['bounded_trace schedule must specify exactly one of "offers" or "burst"']

    offers = {}
    if has_offers:
        raw_offers = schedule['offers']
        if not isinstance(raw_offers, (list, tuple)):
            return None, ['bounded_trace "offers" must be a list or tuple']
        for idx, item in enumerate(raw_offers):
            if _is_int(item):
                clk, tag = item, 0
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                clk, tag = item
            elif isinstance(item, (list, tuple)) and len(item) == 3:
                clk, tag, data = item
                if not _is_int(data) or not 0 <= data <= 0xFFFF:
                    errors.append(f'offers[{idx}] data must be an int in 0..65535')
                    continue
            elif isinstance(item, dict) and {'clock', 'tag'} <= item.keys():
                clk, tag = item['clock'], item['tag']
            else:
                errors.append(f'offers[{idx}] must be clock int, (clock, tag), (clock, tag, data), or {{"clock", "tag"}}')
                continue
            if not _is_int(clk) or clk < 0:
                errors.append(f'offers[{idx}] clock must be a non-negative int')
                continue
            if not _is_int(tag) or not 0 <= tag <= 3:
                errors.append(f'offers[{idx}] tag must be an int in 0..3')
                continue
            if clk in offers:
                errors.append(f'offers contains duplicate clock {clk}')
                continue
            offers[clk] = tag
    else:
        burst = schedule['burst']
        if _is_int(burst):
            count = burst
            start = schedule.get('arrival_phase', 0)
            period = schedule.get('arrival_period', 1)
            raw_tags = schedule.get('arrival_tags', (0,))
        elif isinstance(burst, dict) and {'burst_len', 'intra_gap', 'inter_gap'} <= burst.keys():
            burst_len = burst['burst_len']
            intra_gap = burst['intra_gap']
            inter_gap = burst['inter_gap']
            phase = burst.get('phase', 0)
            repeat_count = burst.get('repeat_count', None)
            raw_tags = burst.get('arrival_tags', (0,))
            horizon = schedule.get('horizon')
            if not _is_int(burst_len) or burst_len <= 0:
                errors.append('burst.burst_len must be a positive int')
            if not _is_int(intra_gap) or intra_gap <= 0:
                errors.append('burst.intra_gap must be a positive int')
            if not _is_int(inter_gap) or inter_gap <= 0:
                errors.append('burst.inter_gap must be a positive int')
            if not _is_int(phase) or phase < 0:
                errors.append('burst.phase must be a non-negative int')
            if repeat_count is not None and (not _is_int(repeat_count) or repeat_count <= 0):
                errors.append('burst.repeat_count must be a positive int or None')
            if horizon is not None and (not _is_int(horizon) or horizon <= 0):
                errors.append('bounded_trace "horizon" must be a positive int')
            tags, tag_errs = _parse_arrival_tags(raw_tags, 'burst.arrival_tags')
            errors.extend(tag_errs)
            if not errors:
                limit = horizon if horizon is not None else (
                    phase + (burst_len - 1) * intra_gap * (repeat_count or 1) + inter_gap * (repeat_count or 1) + 1
                )
                clk = phase
                burst_idx = 0
                token_idx = 0
                while clk < limit and (repeat_count is None or burst_idx < repeat_count):
                    for j in range(burst_len):
                        if clk >= limit:
                            break
                        offers[clk] = tags[token_idx % len(tags)]
                        token_idx += 1
                        if j + 1 < burst_len:
                            clk += intra_gap
                    clk += inter_gap
                    burst_idx += 1
        elif isinstance(burst, dict):
            if 'count' not in burst:
                return None, ['bounded_trace "burst" dict must contain "count" or {"burst_len", "intra_gap", "inter_gap"}']
            count = burst['count']
            start = burst.get('start', schedule.get('arrival_phase', 0))
            period = burst.get('period', schedule.get('arrival_period', 1))
            raw_tags = burst.get('tags', schedule.get('arrival_tags', (0,)))
            if not _is_int(count) or count < 0:
                errors.append('burst count must be a non-negative int')
            if not _is_int(start) or start < 0:
                errors.append('burst start must be a non-negative int')
            if not _is_int(period) or period <= 0:
                errors.append('burst period must be a positive int')
            tags, tag_errs = _parse_arrival_tags(raw_tags, 'burst tags')
            errors.extend(tag_errs)
            if not errors:
                for i in range(count):
                    offers[start + i * period] = tags[i % len(tags)]
        else:
            return None, ['bounded_trace "burst" must be an int or dict']

    consumers_raw = schedule['consumers']
    consumers = {}
    for port in sorted(subs):
        cfg = consumers_raw[port]
        if not isinstance(cfg, dict):
            errors.append(f'schedule["consumers"][{port!r}] must be a dict')
            continue
        has_edges = 'take_edges' in cfg
        has_periodic = 'service_period' in cfg
        has_stall_start = 'stall_start' in cfg
        has_stall_len = 'stall_len' in cfg

        if has_stall_start != has_stall_len:
            errors.append(f'{port}: stall_start and stall_len must be provided together')
            continue
        stall_start = stall_len = None
        if has_stall_start:
            stall_start = cfg['stall_start']
            stall_len = cfg['stall_len']
            if not _is_int(stall_start) or stall_start < 0:
                errors.append(f'{port}: stall_start must be a non-negative int')
                continue
            if not _is_int(stall_len) or stall_len < 0:
                errors.append(f'{port}: stall_len must be a non-negative int')
                continue

        if has_edges and (has_periodic or has_stall_start):
            errors.append(f'{port}: take_edges cannot be combined with service_period or stall')
            continue

        if has_edges:
            raw_edges = cfg['take_edges']
            if not isinstance(raw_edges, (list, tuple, set)):
                errors.append(f'{port}: take_edges must be a list, tuple, or set of ints')
                continue
            edge_set = set()
            bad_edge = False
            for edge in raw_edges:
                if not _is_int(edge) or edge < 0:
                    errors.append(f'{port}: take_edges entries must be non-negative ints')
                    bad_edge = True
                    break
                edge_set.add(edge)
            if bad_edge:
                continue
            consumers[port] = ('edges', edge_set)
        elif has_periodic:
            p_c = cfg['service_period']
            if not _is_int(p_c) or p_c <= 0:
                errors.append(f'{port}: service_period must be a positive int')
                continue
            if 'service_phase' in cfg:
                phi_c = cfg['service_phase']
                if not _is_int(phi_c) or not 0 <= phi_c < p_c:
                    errors.append(f'{port}: service_phase must be an int in 0..service_period-1')
                    continue
            else:
                phi_c = 0
            consumers[port] = ('periodic_stall', p_c, phi_c, stall_start, stall_len)
        elif has_stall_start:
            consumers[port] = ('stall_only', stall_start, stall_len)
        else:
            errors.append(
                f'{port}: bounded_trace consumer must specify take_edges, '
                'service_period, or stall_start/stall_len'
            )

    if errors:
        return None, errors
    return {
        'mode': 'bounded_trace',
        'offers': offers,
        'consumers': consumers,
    }, []


def _arrival_at(norm, clock):
    if norm['mode'] == 'periodic':
        p_a = norm['arrival_period']
        if clock % p_a != norm['arrival_phase']:
            return None
        tags = norm['arrival_tags']
        return tags[(clock // p_a) % len(tags)]
    return norm['offers'].get(clock)


def _take_at(norm, port, clock):
    spec = norm['consumers'][port]
    if norm['mode'] == 'periodic':
        p_c, phi_c = spec
        return clock % p_c == phi_c
    kind = spec[0]
    if kind == 'edges':
        return clock in spec[1]
    if kind == 'periodic_stall':
        _, p_c, phi_c, s_start, s_len = spec
        if s_start is not None and s_start <= clock < s_start + s_len:
            return False
        return clock % p_c == phi_c
    _, s_start, s_len = spec
    return not (s_start <= clock < s_start + s_len)


def _replay_fabric(subs, norm, num_clocks, record_clocks=()):
    """Independent §4 / §14 F1-F7 replay for one producer and all its subscribers.

    Executes clocks 0 .. num_clocks - 1 (stopping immediately on the first
    rejection). Records canonical scheduling state at the start of any clock
    in `record_clocks` (including clock `num_clocks` after the final edge).
    """
    sorted_subs = sorted(subs)
    blocking_subs = [c for c in sorted_subs if subs[c][0] == 'blocking']
    blocking = {c: (subs[c][0] == 'blocking') for c in sorted_subs}
    accept = {c: subs[c][1] for c in sorted_subs}
    last_seq = {c: 0 for c in sorted_subs}
    dropped = {c: 0 for c in sorted_subs}
    valid = 0
    seq = 0
    tag = 0

    record_set = set(record_clocks)
    snapshots = {}

    def snapshot():
        return (
            valid,
            tag if valid else None,
            tuple(int(valid and last_seq[c] != seq) for c in sorted_subs),
        )

    for clock in range(num_clocks):
        if clock in record_set:
            snapshots[clock] = snapshot()

        free = (not valid) or all(last_seq[c] == seq for c in blocking_subs)
        load_tag = _arrival_at(norm, clock)
        load = load_tag is not None

        if load and not free:
            culprits = sorted(c for c in blocking_subs if last_seq[c] != seq)
            return {
                'rejected': True,
                'reject_clock': clock,
                'direct_culprits': culprits,
                'clocks_replayed': clock + 1,
                'snapshots': snapshots,
            }

        for c in sorted_subs:
            present = bool(valid and last_seq[c] != seq)
            avail = present and bool((accept[c] >> tag) & 1)
            take = _take_at(norm, c, clock)
            took = avail and take
            filtered = present and not avail
            drop = (not blocking[c]) and avail and (not take) and load
            if took or filtered or drop:
                last_seq[c] = seq
            if drop:
                dropped[c] = min(255, dropped[c] + 1)

        if load:
            valid = 1
            seq ^= 1
            tag = load_tag

    if num_clocks in record_set:
        snapshots[num_clocks] = snapshot()

    return {
        'rejected': False,
        'reject_clock': None,
        'direct_culprits': [],
        'clocks_replayed': num_clocks,
        'snapshots': snapshots,
    }


def _first_hit_mod(start, step, mod, lo, hi):
    """Smallest integer k >= 0 with lo <= (start + k * step) % mod <= hi, or None.

    O(log mod) Euclidean reduction. Requires mod > 0 and 0 <= lo <= hi < mod.
    """
    if lo <= start % mod <= hi:
        return 0
    # Shift so target is [left, right] with 1 <= left <= right < mod (no wrap).
    left = (lo - start) % mod
    right = (hi - start) % mod
    a = step % mod
    m = mod
    # Stack stores (m, a, left) frames to reconstruct smallest k iteratively.
    frames = []
    while True:
        if left == 0:
            q = 0
            break
        if a == 0:
            return None
        k = (left + a - 1) // a
        if a * k <= right:
            q = k
            break
        # Now left % a > 0 and left // a == right // a, so 1 <= (-right)%a <= (-left)%a < a.
        frames.append((m, a, left))
        new_left = (-right) % a
        new_right = (-left) % a
        m, a, left, right = a, m % a, new_left, new_right

    while frames:
        m, a, left = frames.pop()
        q = (q * m + left + a - 1) // a
    return q


def _gcd_expected(p_a, phi_a, p_c, phi_c, accept):
    """Return ('no_overrun', None) or ('overrun', first_reject_clock)."""
    if accept == 0x0:
        if p_a >= 2:
            return 'no_overrun', None
        return 'overrun', phi_a + 1
    if accept != 0xf:
        raise ValueError('accept must be 0x0 or 0xf')
    if p_a == 1:
        return 'overrun', phi_a + 1
    if p_a > p_c:
        return 'no_overrun', None
    if p_a == p_c:
        if phi_a != phi_c:
            return 'no_overrun', None
        return 'overrun', phi_a + p_a
    # 2 <= p_a < p_c: token loaded at t_k = phi_a + k * p_a fails to drain before
    # t_{k+1} iff x_k = (phi_a - phi_c + k * p_a) % p_c lies in [0, p_c - p_a].
    k = _first_hit_mod(phi_a - phi_c, p_a, p_c, 0, p_c - p_a)
    if k is None:
        return 'no_overrun', None
    return 'overrun', phi_a + (k + 1) * p_a


def _result(valid, kind, errors, clocks_replayed=0):
    return {
        'valid': bool(valid),
        'kind': kind if isinstance(kind, str) else '',
        'errors': list(errors),
        'clocks_replayed': clocks_replayed,
    }


def verify_witness(image, schedule, witness, *, max_clocks=DEFAULT_MAX_CLOCKS):
    """Independently verify a TRIPWIRE admission witness.

    Never raises for invalid/forged witness, schedule, or image fields.
    Returns {"valid": bool, "kind": str, "errors": [str, ...], "clocks_replayed": int}.
    """
    if not isinstance(witness, dict):
        return _result(False, '', ['witness must be a dict'])

    kind = witness.get('kind')
    if not isinstance(kind, str) or kind not in (
        'periodic_orbit', 'counterexample_trace', 'gcd_certificate'
    ):
        return _result(False, kind if isinstance(kind, str) else '', [
            f'unknown or invalid witness kind: {kind!r}'
        ])

    if not _is_int(max_clocks) or max_clocks <= 0:
        return _result(False, kind, ['max_clocks must be a positive int'])

    errors = []

    # Common anti-forgery checks.
    expected_sha = witness.get('compiled_image_sha256')
    try:
        actual_sha = image_hash(image)
    except (TypeError, ValueError) as exc:
        return _result(False, kind, [f'image cannot be canonicalized as JSON: {exc}'])
    if not isinstance(expected_sha, str) or expected_sha != actual_sha:
        errors.append('compiled_image_sha256 mismatch')

    if not isinstance(schedule, dict):
        return _result(False, kind, errors + ['schedule must be a dict'])

    w_producer = witness.get('producer')
    s_producer = schedule.get('producer')
    if not isinstance(w_producer, str) or not w_producer:
        errors.append('witness["producer"] must be a nonempty string')
    if not isinstance(s_producer, str) or not s_producer:
        errors.append('schedule["producer"] must be a nonempty string')
    if isinstance(w_producer, str) and isinstance(s_producer, str) and w_producer != s_producer:
        errors.append('witness producer does not match schedule producer')
    if errors:
        return _result(False, kind, errors)

    subs, sub_errs = _extract_subscribers(image, w_producer)
    if sub_errs:
        return _result(False, kind, sub_errs)

    consumers_raw = schedule.get('consumers')
    if not isinstance(consumers_raw, dict):
        return _result(False, kind, ['schedule["consumers"] must be a dict'])
    if set(consumers_raw.keys()) != set(subs.keys()):
        missing = sorted(set(subs.keys()) - set(consumers_raw.keys()))
        extra = sorted(set(consumers_raw.keys()) - set(subs.keys()))
        detail = []
        if missing:
            detail.append(f'missing={missing}')
        if extra:
            detail.append(f'extra={extra}')
        return _result(False, kind, [
            f'schedule["consumers"] does not match complete subscriber set ({", ".join(detail)})'
        ])

    mode = schedule.get('mode', 'periodic')
    if mode not in ('periodic', 'bounded_trace'):
        return _result(False, kind, [f'invalid schedule mode: {mode!r}'])

    if kind == 'periodic_orbit':
        return _verify_periodic_orbit(subs, schedule, mode, witness, max_clocks)
    if kind == 'counterexample_trace':
        return _verify_counterexample_trace(subs, schedule, mode, witness, max_clocks)
    return _verify_gcd_certificate(subs, schedule, mode, witness)


def _verify_periodic_orbit(subs, schedule, mode, witness, max_clocks):
    kind = 'periodic_orbit'
    if mode != 'periodic':
        return _result(False, kind, ['periodic_orbit requires schedule mode "periodic"'])
    prefix = witness.get('prefix_clocks')
    orbit = witness.get('orbit_clocks')
    errors = []
    if not _is_int(prefix) or prefix < 0:
        errors.append('prefix_clocks must be a non-negative int')
    if not _is_int(orbit) or orbit <= 0:
        errors.append('orbit_clocks must be a positive int')
    if errors:
        return _result(False, kind, errors)

    norm, norm_errs = _parse_periodic_schedule(schedule, subs)
    if norm_errs:
        return _result(False, kind, norm_errs)

    base_period = math.lcm(
        norm['arrival_period'] * len(norm['arrival_tags']),
        *(p_c for p_c, _ in norm['consumers'].values()),
    )
    if orbit % base_period != 0:
        return _result(False, kind, [
            f'orbit_clocks ({orbit}) must be a positive multiple of base_period ({base_period})'
        ])

    total = prefix + orbit
    if total > max_clocks:
        return _result(False, kind, [
            f'prefix_clocks + orbit_clocks ({total}) exceeds max_clocks ({max_clocks})'
        ])

    replay = _replay_fabric(subs, norm, total, record_clocks=(prefix, total))
    if replay['rejected']:
        return _result(False, kind, [
            f'rejection occurred at clock {replay["reject_clock"]} during periodic_orbit replay'
        ], replay['clocks_replayed'])

    s_start = replay['snapshots'][prefix]
    s_end = replay['snapshots'][total]
    if s_start != s_end:
        return _result(False, kind, [
            f'canonical state mismatch between clock {prefix} ({s_start}) and clock {total} ({s_end})'
        ], replay['clocks_replayed'])

    return _result(True, kind, [], replay['clocks_replayed'])


def _verify_counterexample_trace(subs, schedule, mode, witness, max_clocks):
    kind = 'counterexample_trace'
    target = witness.get('first_reject_clock')
    if not _is_int(target) or target < 0:
        return _result(False, kind, ['first_reject_clock must be a non-negative int'])

    has_culprits = 'direct_culprits' in witness
    claimed_culprits = witness.get('direct_culprits')
    if has_culprits:
        if (not isinstance(claimed_culprits, list)
                or not all(isinstance(name, str) and name for name in claimed_culprits)):
            return _result(False, kind, ['direct_culprits must be a list of nonempty strings'])

    if mode == 'periodic':
        norm, norm_errs = _parse_periodic_schedule(schedule, subs)
    else:
        norm, norm_errs = _parse_bounded_trace_schedule(schedule, subs)
    if norm_errs:
        return _result(False, kind, norm_errs)

    if target + 1 > max_clocks:
        return _result(False, kind, [
            f'first_reject_clock + 1 ({target + 1}) exceeds max_clocks ({max_clocks})'
        ])

    replay = _replay_fabric(subs, norm, target + 1)
    if not replay['rejected']:
        return _result(False, kind, [
            f'no rejection occurred through clock {target}'
        ], replay['clocks_replayed'])

    actual_clock = replay['reject_clock']
    if actual_clock != target:
        return _result(False, kind, [
            f'first rejection occurred at clock {actual_clock}, not claimed {target}'
        ], replay['clocks_replayed'])

    if has_culprits and claimed_culprits != replay['direct_culprits']:
        return _result(False, kind, [
            f'direct_culprits mismatch: claimed {claimed_culprits}, actual {replay["direct_culprits"]}'
        ], replay['clocks_replayed'])

    return _result(True, kind, [], replay['clocks_replayed'])


def _verify_gcd_certificate(subs, schedule, mode, witness):
    kind = 'gcd_certificate'
    if mode != 'periodic':
        return _result(False, kind, ['gcd_certificate requires schedule mode "periodic"'])

    consumer = witness.get('consumer')
    claim = witness.get('claim')
    errors = []
    if not isinstance(consumer, str) or not consumer:
        errors.append('consumer must be a nonempty string')
    if claim not in ('no_overrun', 'overrun'):
        errors.append(f'claim must be "no_overrun" or "overrun", got {claim!r}')
    if errors:
        return _result(False, kind, errors)

    if len(subs) != 1 or consumer not in subs:
        return _result(False, kind, [
            f'gcd_certificate requires exactly 1 subscriber ({consumer!r}), found {sorted(subs)}'
        ])
    sub_mode, accept = subs[consumer]
    if sub_mode != 'blocking':
        return _result(False, kind, [f'subscriber {consumer!r} must be blocking, got {sub_mode!r}'])
    if accept not in (0x0, 0xf):
        return _result(False, kind, [
            f'gcd_certificate requires accept in (0x0, 0xf), got {hex(accept)}'
        ])

    norm, norm_errs = _parse_periodic_schedule(schedule, subs)
    if norm_errs:
        return _result(False, kind, norm_errs)

    p_c, phi_c = norm['consumers'][consumer]
    expected_claim, expected_clock = _gcd_expected(
        norm['arrival_period'], norm['arrival_phase'], p_c, phi_c, accept
    )

    if claim != expected_claim:
        return _result(False, kind, [
            f'gcd_certificate claim mismatch: claimed {claim!r}, expected {expected_claim!r}'
        ])

    has_clock = 'first_reject_clock' in witness
    if claim == 'no_overrun':
        if has_clock:
            return _result(False, kind, ['no_overrun certificate must not include first_reject_clock'])
    else:
        if not has_clock:
            return _result(False, kind, ['overrun certificate must include first_reject_clock'])
        claimed_clock = witness['first_reject_clock']
        if not _is_int(claimed_clock) or claimed_clock < 0:
            return _result(False, kind, ['first_reject_clock must be a non-negative int'])
        if claimed_clock != expected_clock:
            return _result(False, kind, [
                f'first_reject_clock mismatch: claimed {claimed_clock}, expected {expected_clock}'
            ])

    return _result(True, kind, [], 0)


def build_periodic_orbit_witness(image, producer, prefix_clocks, orbit_clocks):
    """Build a structured periodic_orbit witness dict."""
    return {
        'kind': 'periodic_orbit',
        'compiled_image_sha256': image_hash(image),
        'producer': producer,
        'prefix_clocks': prefix_clocks,
        'orbit_clocks': orbit_clocks,
    }


def build_counterexample_witness(image, producer, first_reject_clock, direct_culprits=None):
    """Build a structured counterexample_trace witness dict."""
    witness = {
        'kind': 'counterexample_trace',
        'compiled_image_sha256': image_hash(image),
        'producer': producer,
        'first_reject_clock': first_reject_clock,
    }
    if direct_culprits is not None:
        witness['direct_culprits'] = list(direct_culprits)
    return witness


def build_gcd_certificate(image, producer, consumer, claim, first_reject_clock=None):
    """Build a structured gcd_certificate witness dict."""
    witness = {
        'kind': 'gcd_certificate',
        'compiled_image_sha256': image_hash(image),
        'producer': producer,
        'consumer': consumer,
        'claim': claim,
    }
    if first_reject_clock is not None:
        witness['first_reject_clock'] = first_reject_clock
    return witness
