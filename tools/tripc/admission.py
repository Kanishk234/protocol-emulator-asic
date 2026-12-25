"""Producer admission and conservation analysis (tripwire.admission.v1).

Uses tripsim.fabric.Fabric as the single source of truth for registered-readiness
channel semantics (release_latency_clocks = 1). Pure Python stdlib plus
tripwire_spec, tripsim.fabric.Fabric, and .response.compiled_image_hash.
"""
from collections.abc import Iterable, Mapping
from math import lcm

import tripwire_spec as S
from tripsim.fabric import Fabric

from .admission_witness import (
    build_counterexample_witness,
    build_gcd_certificate,
    build_periodic_orbit_witness,
    verify_witness,
)
from .periodic_math import analyze_periodic_blocking_fast, analyze_standalone_tap_rate
from .response import compiled_image_hash

SCHEMA_VERSION = "tripwire.admission.v1"
RELEASE_LATENCY_CLOCKS = 1
DROP_COUNTER_MAX = 255
SINGLE_PRODUCER_RATE_CEILING = 0.5

PRE_TRACE_ASSUMPTIONS = [
    "Clock 0 starts post-configuration with valid=0, seq=0, last_seq=0, dropped=0.",
    "No clr_dropped writes occur during the trace.",
    "Static bindings and fixed 1-slot registered-readiness fabric (release_latency_clocks = 1).",
]

_PERIODIC_REQUIRED = frozenset({"mode", "producer", "arrival_period", "consumers"})
_PERIODIC_OPTIONAL = frozenset({"arrival_phase", "arrival_tags", "max_cycle", "horizon", "include_trace"})
_PERIODIC_CONSUMER_REQUIRED = frozenset({"service_period"})
_PERIODIC_CONSUMER_OPTIONAL = frozenset({"service_phase"})

_TRACE_REQUIRED = frozenset({"mode", "producer", "horizon", "consumers"})
_TRACE_OPTIONAL = frozenset({"offers", "burst", "include_trace"})
_BURST_REQUIRED = frozenset({"burst_len", "intra_gap", "inter_gap"})
_BURST_OPTIONAL = frozenset({"phase", "repeat_count", "arrival_tags"})
_TRACE_CONSUMER_PERIODIC_REQUIRED = frozenset({"service_period"})
_TRACE_CONSUMER_PERIODIC_OPTIONAL = frozenset({"service_phase", "stall_start", "stall_len"})
_TRACE_CONSUMER_EDGES_KEYS = frozenset({"take_edges"})


def _require_int(value, label, *, min_value=None, max_value=None):
    if type(value) is not int:
        raise ValueError(f"{label} must be an integer (got {type(value).__name__})")
    if min_value is not None and value < min_value:
        raise ValueError(f"{label} must be >= {min_value} (got {value})")
    if max_value is not None and value > max_value:
        raise ValueError(f"{label} must be <= {max_value} (got {value})")
    return value


def _require_bool(value, label):
    if type(value) is not bool:
        raise ValueError(f"{label} must be a boolean (got {type(value).__name__})")
    return value


def _check_keys(mapping, required, optional, label):
    if not isinstance(mapping, Mapping):
        raise ValueError(f"{label} must be a mapping")
    keys = set(mapping.keys())
    missing = sorted(required - keys)
    if missing:
        raise ValueError(f"{label}: missing required key(s): {', '.join(missing)}")
    extra = sorted(keys - required - optional)
    if extra:
        raise ValueError(f"{label}: unknown key(s): {', '.join(extra)}")


def _validate_tags(tags, label="arrival_tags"):
    if not isinstance(tags, (list, tuple)) or not tags:
        raise ValueError(f"{label} must be a nonempty list or tuple of tag integers in 0..3")
    validated = []
    for idx, tag in enumerate(tags):
        validated.append(_require_int(tag, f"{label}[{idx}]", min_value=0, max_value=3))
    return tuple(validated)


def _resolve_bindings(image, required_ports):
    if not isinstance(image, Mapping) or "connect" not in image:
        raise ValueError("image must be a mapping containing 'connect'")
    connect = image["connect"]
    if not isinstance(connect, (list, tuple)):
        raise ValueError("image['connect'] must be a list or tuple of bindings")

    counts = {}
    final = {}
    for idx, entry in enumerate(connect):
        if not isinstance(entry, (list, tuple)) or len(entry) != 4:
            raise ValueError(f"image['connect'][{idx}] must be [port, producer, mode, accept]")
        port, prod, mode, accept = entry
        if not isinstance(port, str) or port not in S.LEGAL_SOURCES:
            raise ValueError(f"image['connect'][{idx}]: unknown consumer port {port!r}")
        if not isinstance(prod, str) or prod not in S.LEGAL_SOURCES[port]:
            raise ValueError(
                f"image['connect'][{idx}]: {prod!r} is not a legal source for {port!r}"
            )
        if mode not in ("blocking", "tap"):
            raise ValueError(f"image['connect'][{idx}]: mode must be 'blocking' or 'tap' (got {mode!r})")
        _require_int(accept, f"image['connect'][{idx}].accept", min_value=0, max_value=0xF)
        counts[port] = counts.get(port, 0) + 1
        final[port] = (prod, mode, accept)

    if isinstance(required_ports, (str, bytes)) or not isinstance(required_ports, Iterable):
        raise ValueError("required_ports must be an iterable of consumer port names")
    req_set = set()
    for port in required_ports:
        if not isinstance(port, str) or port not in S.LEGAL_SOURCES:
            raise ValueError(f"required_ports: unknown consumer port {port!r}")
        if port not in final:
            raise ValueError(f"required_ports: {port!r} is not bound in image['connect']")
        if counts.get(port, 0) > 1:
            raise ValueError(f"{port}: require_delivery requires a unique binding")
        _, mode, accept = final[port]
        if mode != "blocking" or accept != 0xF:
            raise ValueError(
                f"{port}: require_delivery requires a blocking binding accepting every tag"
            )
        req_set.add(port)

    return final, frozenset(req_set)


def _validate_periodic_schedule(schedule, ordered_subs):
    _check_keys(schedule, _PERIODIC_REQUIRED, _PERIODIC_OPTIONAL, "schedule")
    arrival_period = _require_int(schedule["arrival_period"], "arrival_period", min_value=1)
    arrival_phase = _require_int(
        schedule.get("arrival_phase", 0),
        "arrival_phase",
        min_value=0,
        max_value=arrival_period - 1,
    )
    arrival_tags = _validate_tags(schedule.get("arrival_tags", [0]), "arrival_tags")
    max_cycle = _require_int(schedule.get("max_cycle", 100_000), "max_cycle", min_value=1)
    horizon = schedule.get("horizon", None)
    if horizon is not None:
        horizon = _require_int(horizon, "horizon", min_value=1)
    include_trace = _require_bool(schedule.get("include_trace", False), "include_trace")

    consumers_raw = schedule["consumers"]
    if not isinstance(consumers_raw, Mapping):
        raise ValueError("consumers must be a mapping")
    expected_set = set(ordered_subs)
    actual_set = set(consumers_raw.keys())
    if actual_set != expected_set:
        missing = sorted(expected_set - actual_set)
        extra = sorted(actual_set - expected_set)
        parts = []
        if missing:
            parts.append(f"missing: {', '.join(missing)}")
        if extra:
            parts.append(f"extra: {', '.join(extra)}")
        raise ValueError(
            f"consumers must match the exact complete set of bound subscribers ({'; '.join(parts)})"
        )

    consumers = {}
    for port in ordered_subs:
        cfg = consumers_raw[port]
        _check_keys(
            cfg,
            _PERIODIC_CONSUMER_REQUIRED,
            _PERIODIC_CONSUMER_OPTIONAL,
            f"consumers[{port!r}]",
        )
        sp = _require_int(cfg["service_period"], f"consumers[{port!r}].service_period", min_value=1)
        sph = _require_int(
            cfg.get("service_phase", 0),
            f"consumers[{port!r}].service_phase",
            min_value=0,
            max_value=sp - 1,
        )
        consumers[port] = {"service_period": sp, "service_phase": sph}

    return {
        "arrival_period": arrival_period,
        "arrival_phase": arrival_phase,
        "arrival_tags": arrival_tags,
        "max_cycle": max_cycle,
        "horizon": horizon,
        "include_trace": include_trace,
        "consumers": consumers,
    }


def _expand_burst(burst_raw, horizon):
    _check_keys(burst_raw, _BURST_REQUIRED, _BURST_OPTIONAL, "burst")
    burst_len = _require_int(burst_raw["burst_len"], "burst.burst_len", min_value=1)
    intra_gap = _require_int(burst_raw["intra_gap"], "burst.intra_gap", min_value=1)
    inter_gap = _require_int(burst_raw["inter_gap"], "burst.inter_gap", min_value=1)
    phase = _require_int(burst_raw.get("phase", 0), "burst.phase", min_value=0)
    repeat_count = burst_raw.get("repeat_count", None)
    if repeat_count is not None:
        repeat_count = _require_int(repeat_count, "burst.repeat_count", min_value=1)
    arrival_tags = _validate_tags(burst_raw.get("arrival_tags", [0]), "burst.arrival_tags")

    offers = {}
    clock = phase
    burst_idx = 0
    token_idx = 0
    while clock < horizon and (repeat_count is None or burst_idx < repeat_count):
        for j in range(burst_len):
            if clock >= horizon:
                break
            tag = arrival_tags[token_idx % len(arrival_tags)]
            offers[clock] = (tag, token_idx & 0xFFFF)
            token_idx += 1
            if j + 1 < burst_len:
                clock += intra_gap
        clock += inter_gap
        burst_idx += 1

    meta = {
        "kind": "burst",
        "burst_len": burst_len,
        "intra_gap": intra_gap,
        "inter_gap": inter_gap,
        "phase": phase,
        "repeat_count": repeat_count,
        "arrival_tags": list(arrival_tags),
    }
    return offers, meta


def _validate_bounded_trace_schedule(schedule, ordered_subs):
    _check_keys(schedule, _TRACE_REQUIRED, _TRACE_OPTIONAL, "schedule")
    horizon = _require_int(schedule["horizon"], "horizon", min_value=1)
    include_trace = _require_bool(schedule.get("include_trace", False), "include_trace")

    has_offers = "offers" in schedule
    has_burst = "burst" in schedule
    if has_offers == has_burst:
        raise ValueError("bounded_trace schedule must specify exactly one of 'offers' or 'burst'")

    if has_offers:
        offers_raw = schedule["offers"]
        if not isinstance(offers_raw, (list, tuple)):
            raise ValueError("offers must be a list or tuple of [clock, tag, data] entries")
        offers = {}
        prev_clock = -1
        for idx, item in enumerate(offers_raw):
            if not isinstance(item, (list, tuple)) or len(item) != 3:
                raise ValueError(f"offers[{idx}] must be [clock, tag, data]")
            clock = _require_int(item[0], f"offers[{idx}][0]", min_value=0, max_value=horizon - 1)
            if clock <= prev_clock:
                raise ValueError(f"offers[{idx}][0] must be strictly increasing (got {clock} <= {prev_clock})")
            tag = _require_int(item[1], f"offers[{idx}][1]", min_value=0, max_value=3)
            data = _require_int(item[2], f"offers[{idx}][2]", min_value=0, max_value=0xFFFF)
            offers[clock] = (tag, data)
            prev_clock = clock
        offer_meta = {"kind": "offers", "count": len(offers)}
    else:
        offers, offer_meta = _expand_burst(schedule["burst"], horizon)

    consumers_raw = schedule["consumers"]
    if not isinstance(consumers_raw, Mapping):
        raise ValueError("consumers must be a mapping")
    expected_set = set(ordered_subs)
    actual_set = set(consumers_raw.keys())
    if actual_set != expected_set:
        missing = sorted(expected_set - actual_set)
        extra = sorted(actual_set - expected_set)
        parts = []
        if missing:
            parts.append(f"missing: {', '.join(missing)}")
        if extra:
            parts.append(f"extra: {', '.join(extra)}")
        raise ValueError(
            f"consumers must match the exact complete set of bound subscribers ({'; '.join(parts)})"
        )

    consumers = {}
    for port in ordered_subs:
        cfg = consumers_raw[port]
        if not isinstance(cfg, Mapping):
            raise ValueError(f"consumers[{port!r}] must be a mapping")
        keys = set(cfg.keys())
        if "take_edges" in keys:
            if keys != _TRACE_CONSUMER_EDGES_KEYS:
                extra = sorted(keys - _TRACE_CONSUMER_EDGES_KEYS)
                raise ValueError(
                    f"consumers[{port!r}]: take_edges cannot be combined with {', '.join(extra)}"
                )
            edges_raw = cfg["take_edges"]
            if not isinstance(edges_raw, (list, tuple)):
                raise ValueError(f"consumers[{port!r}].take_edges must be a list or tuple")
            edges = set()
            for idx, edge in enumerate(edges_raw):
                edges.add(
                    _require_int(
                        edge,
                        f"consumers[{port!r}].take_edges[{idx}]",
                        min_value=0,
                        max_value=horizon - 1,
                    )
                )
            consumers[port] = {"kind": "take_edges", "take_edges": frozenset(edges)}
        else:
            _check_keys(
                cfg,
                _TRACE_CONSUMER_PERIODIC_REQUIRED,
                _TRACE_CONSUMER_PERIODIC_OPTIONAL,
                f"consumers[{port!r}]",
            )
            sp = _require_int(cfg["service_period"], f"consumers[{port!r}].service_period", min_value=1)
            sph = _require_int(
                cfg.get("service_phase", 0),
                f"consumers[{port!r}].service_phase",
                min_value=0,
                max_value=sp - 1,
            )
            has_stall_start = "stall_start" in cfg
            has_stall_len = "stall_len" in cfg
            if has_stall_start != has_stall_len:
                raise ValueError(
                    f"consumers[{port!r}]: stall_start and stall_len must be provided together"
                )
            if has_stall_start:
                stall_start = _require_int(
                    cfg["stall_start"], f"consumers[{port!r}].stall_start", min_value=0
                )
                stall_len = _require_int(
                    cfg["stall_len"], f"consumers[{port!r}].stall_len", min_value=0
                )
            else:
                stall_start = None
                stall_len = None
            consumers[port] = {
                "kind": "periodic",
                "service_period": sp,
                "service_phase": sph,
                "stall_start": stall_start,
                "stall_len": stall_len,
            }

    return {
        "horizon": horizon,
        "include_trace": include_trace,
        "offers": offers,
        "offer_meta": offer_meta,
        "consumers": consumers,
    }


def _make_fabric(producer, ordered_subs, final_bindings):
    fabric = Fabric(legal_sources=S.LEGAL_SOURCES)
    prod = fabric.producer(producer)
    ports = {}
    for port in ordered_subs:
        _, mode, accept = final_bindings[port]
        ports[port] = fabric.port(port)
        fabric.connect(port, producer, mode=mode, accept=accept)
    return fabric, prod, ports


def _consumer_wants_take_periodic(cfg, clock):
    return clock % cfg["service_period"] == cfg["service_phase"]


def _consumer_wants_take_trace(cfg, clock):
    if cfg["kind"] == "take_edges":
        return clock in cfg["take_edges"]
    if cfg["stall_start"] is not None:
        if cfg["stall_start"] <= clock < cfg["stall_start"] + cfg["stall_len"]:
            return False
    return clock % cfg["service_period"] == cfg["service_phase"]


def _build_culprits(prod, ordered_subs, ports, required_set, wants_take_fn, clock):
    culprits = []
    for port in ordered_subs:
        c = ports[port]
        if c.en and c.blocking and prod.valid and c.last_seq != prod.seq:
            if c.avail():
                reason = "pending_matched"
                same_edge_take = bool(wants_take_fn(port, clock))
            else:
                reason = "pending_filtered"
                same_edge_take = False
            culprits.append({
                "port": port,
                "reason": reason,
                "required_delivery": port in required_set,
                "same_edge_take": same_edge_take,
            })
    blocking_ports = [p for p in ordered_subs if ports[p].en and ports[p].blocking]
    culprit_ports = {item["port"] for item in culprits}
    collateral = sorted(
        p for p in blocking_ports
        if p in required_set and (p not in culprit_ports or len(culprit_ports) > 1)
    )
    return culprits, collateral


def _verify_conservation(offered, accepted, rejected, ordered_subs, counters, ports):
    if offered != accepted + rejected:
        raise AssertionError(
            f"Producer conservation violated: offered={offered} != accepted={accepted} + rejected={rejected}"
        )
    for port in ordered_subs:
        c = ports[port]
        pm = int(c.avail())
        pf = int(c.filtered_pending())
        pe = pm + pf
        st = counters[port]
        if accepted != st["delivered"] + st["filtered"] + st["overwritten"] + pe:
            raise AssertionError(
                f"{port} total conservation violated: accepted={accepted} != "
                f"delivered={st['delivered']} + filtered={st['filtered']} + "
                f"overwritten={st['overwritten']} + pending_end={pe}"
            )
        if st["matched_obligations"] != st["delivered"] + st["overwritten"] + pm:
            raise AssertionError(
                f"{port} matched conservation violated: matched={st['matched_obligations']} != "
                f"delivered={st['delivered']} + overwritten={st['overwritten']} + pending_matched={pm}"
            )
        if st["filtered_obligations"] != st["filtered"] + pf:
            raise AssertionError(
                f"{port} filtered conservation violated: filtered_obl={st['filtered_obligations']} != "
                f"filtered={st['filtered']} + pending_filtered={pf}"
            )
    return True


def _compute_drop_saturation(
    port, overwrite_clocks, orbit_info, is_periodic_proven
):
    total = len(overwrite_clocks)
    saturated = total >= DROP_COUNTER_MAX
    if saturated:
        return True, True, overwrite_clocks[DROP_COUNTER_MAX - 1]
    if is_periodic_proven and orbit_info is not None:
        prefix = orbit_info["prefix_clocks"]
        orbit_len = orbit_info["orbit_clocks"]
        delta = orbit_info["overwritten_per_orbit"][port]
        if delta > 0:
            prefix_count = sum(1 for t in overwrite_clocks if t < prefix)
            orbit_events = [t - prefix for t in overwrite_clocks if t >= prefix]
            remaining = DROP_COUNTER_MAX - prefix_count
            q, r = divmod(remaining - 1, delta)
            sat_clock = prefix + q * orbit_len + orbit_events[r]
            return False, True, sat_clock
    return False, False, None


def _build_diagnostics(
    *,
    producer,
    sustainable_verdict,
    offered,
    accepted,
    rejected,
    first_reject_clock,
    direct_culprits,
    collateral_victims,
    consumers_out,
    orbit_info,
    max_rate,
    base_period,
    max_cycle,
):
    diags = []

    if rejected > 0:
        same_edge = [c["port"] for c in direct_culprits if c["same_edge_take"]]
        filt_hold = [c["port"] for c in direct_culprits if c["reason"] == "pending_filtered"]
        extra_notes = []
        if same_edge:
            extra_notes.append(
                f"same-edge registered release on {', '.join(same_edge)} does not free "
                f"{producer} until the next clock (release_latency_clocks = {RELEASE_LATENCY_CLOCKS})"
            )
        if filt_hold:
            extra_notes.append(
                f"filtered token on {', '.join(filt_hold)} occupies {producer} until the clock edge"
            )
        detail = f" ({'; '.join(extra_notes)})" if extra_notes else ""
        diags.append({
            "id": "ADM-001",
            "severity": "error",
            "scope": "producer",
            "message": (
                f"{producer} rejected {rejected} of {offered} offer(s); "
                f"first rejection at clock {first_reject_clock}{detail}."
            ),
            "remediation": (
                "Shift producer/consumer phase, pace producer arrivals, widen service cadence, "
                "or adjust reader binding so every blocking subscriber releases before the next offer."
            ),
        })

        if direct_culprits:
            culprit_desc = ", ".join(
                f"{c['port']} ({c['reason']}, required_delivery={c['required_delivery']})"
                for c in direct_culprits
            )
            diags.append({
                "id": "ADM-002",
                "severity": "error",
                "scope": "blocking_consumer",
                "message": f"Blocking subscriber(s) holding {producer} at clock {first_reject_clock}: {culprit_desc}.",
                "remediation": (
                    "Shift service phase or tighten service period of the blocking culprit(s), "
                    "or rebind non-critical observers as tap."
                ),
            })

        if collateral_victims:
            diags.append({
                "id": "ADM-002",
                "severity": "error",
                "scope": "blocking_consumer",
                "message": (
                    f"Collateral required_delivery victim(s) sharing rejected producer {producer}: "
                    f"{', '.join(collateral_victims)}."
                ),
                "remediation": (
                    "Isolate required_delivery readers from slower shared blocking subscribers "
                    "or tighten the slower subscriber's service cadence."
                ),
            })

    for port, stats in consumers_out.items():
        if stats["role"] == "tap" and stats["overwritten"] > 0:
            diags.append({
                "id": "ADM-003",
                "severity": "warning",
                "scope": "tap_consumer",
                "message": (
                    f"Tap consumer {port} missed {stats['overwritten']} matched token(s) "
                    f"via overwrite (best-effort loss)."
                ),
                "remediation": (
                    "Tighten service cadence or phase-align tap reads to producer loads, "
                    "or rebind as blocking if loss is unacceptable (note: blocking can stall the producer)."
                ),
            })

        if stats["drop_counter_saturated"]:
            diags.append({
                "id": "ADM-004",
                "severity": "warning",
                "scope": "tap_consumer",
                "message": (
                    f"8-bit DROPPED counter on {port} saturated at {DROP_COUNTER_MAX} "
                    f"at clock {stats['drop_saturation_clock']} (unbounded overwrites: {stats['overwritten']})."
                ),
                "remediation": (
                    "Tighten tap service cadence or pace the producer to eliminate steady-state "
                    "overwrites; polling clr_dropped only resets the counter without preventing loss."
                ),
            })
        elif stats["drop_counter_will_saturate"]:
            diags.append({
                "id": "ADM-004",
                "severity": "warning",
                "scope": "tap_consumer",
                "message": (
                    f"8-bit DROPPED counter on {port} will saturate at {DROP_COUNTER_MAX} "
                    f"at clock {stats['drop_saturation_clock']} under the repeating periodic orbit."
                ),
                "remediation": (
                    "Tighten tap service cadence or pace the producer so overwritten_per_orbit == 0, "
                    "and note that hardware DROPPED clamps (saturates) at 255 without wrapping unless clr_dropped is asserted."
                ),
            })

        if sustainable_verdict == "finite_trace_only" and stats["pending_end"] > 0:
            diags.append({
                "id": "ADM-005",
                "severity": "warning",
                "scope": "consumer",
                "message": (
                    f"Finite trace ended with unresolved token on {port}: "
                    f"pending_matched={stats['pending_matched']}, "
                    f"pending_filtered={stats['pending_filtered']}."
                ),
                "remediation": (
                    "Extend horizon to observe draining/filtering of the pending token, "
                    "or adjust the final offer timing."
                ),
            })

        if stats["filtered_obligations"] > 0:
            diags.append({
                "id": "ADM-007",
                "severity": "info",
                "scope": "consumer",
                "message": (
                    f"{port} (accept_mask=0x{stats['accept_mask']:x}) excluded "
                    f"{stats['filtered_obligations']} tag-filtered token(s) from delivery obligations "
                    f"(filtered={stats['filtered']}, pending_filtered={stats['pending_filtered']}; "
                    f"filtered before any tap overwrite drop)."
                ),
                "remediation": (
                    "No action required if filtering is intentional; verify accept_mask matches "
                    "expected producer tags."
                ),
            })

    if sustainable_verdict == "unknown":
        diags.append({
            "id": "ADM-006",
            "severity": "warning",
            "scope": "analysis",
            "message": (
                f"Reached max_cycle={max_cycle} before periodic orbit closure "
                f"(base_period={base_period}); admission remains unknown."
            ),
            "remediation": (
                "Increase max_cycle to cover a full repeating orbit (multiple of base_period) "
                "or reduce the LCM of arrival and service periods."
            ),
        })

    if sustainable_verdict == "periodic_proven_no_overrun" and orbit_info is not None:
        diags.append({
            "id": "ADM-009",
            "severity": "info",
            "scope": "throughput",
            "message": (
                f"Single-producer periodic orbit accepted rate is "
                f"{max_rate:.6g} tokens/clock over orbit_clocks={orbit_info['orbit_clocks']} "
                f"(single-producer ceiling is {SINGLE_PRODUCER_RATE_CEILING} tokens/clock for "
                f"release_latency_clocks={RELEASE_LATENCY_CLOCKS}; NOT a whole-chip bound)."
            ),
            "remediation": (
                "Evaluate other producers, lane execution, and pin timing separately."
            ),
        })
    else:
        diags.append({
            "id": "ADM-009",
            "severity": "info",
            "scope": "throughput",
            "message": (
                f"No sustainable throughput rate is proven for {producer} under this result "
                f"(single-producer ceiling is {SINGLE_PRODUCER_RATE_CEILING} tokens/clock for "
                f"release_latency_clocks={RELEASE_LATENCY_CLOCKS}; NOT a whole-chip bound)."
            ),
            "remediation": (
                "Run an unbounded periodic schedule (horizon=null) that closes without rejection "
                "to prove single-producer sustainability."
            ),
        })

    return diags


def analyze_admission(image, schedule, *, required_ports=()):
    """Analyze single-producer admission, drops, saturation, and conservation.

    Implements schema ``tripwire.admission.v1`` over ``tripsim.fabric.Fabric``.
    """
    final_bindings, req_set = _resolve_bindings(image, required_ports)

    if not isinstance(schedule, Mapping):
        raise ValueError("schedule must be a mapping")
    if "mode" not in schedule or "producer" not in schedule:
        raise ValueError("schedule must include 'mode' and 'producer'")

    mode = schedule["mode"]
    producer = schedule["producer"]
    if not isinstance(producer, str) or producer not in S.FABRIC_PRODUCERS:
        raise ValueError(f"Unknown producer {producer!r}")

    ordered_subs = sorted(
        port for port, (bound_prod, _, _) in final_bindings.items() if bound_prod == producer
    )
    if not ordered_subs:
        raise ValueError(f"Producer {producer!r} has no bound subscribers in image['connect']")

    if mode == "periodic":
        cfg = _validate_periodic_schedule(schedule, ordered_subs)
        return _run_periodic(image, producer, ordered_subs, final_bindings, req_set, cfg)
    if mode == "bounded_trace":
        cfg = _validate_bounded_trace_schedule(schedule, ordered_subs)
        return _run_bounded_trace(image, producer, ordered_subs, final_bindings, req_set, cfg)
    raise ValueError(f"Unsupported admission mode {mode!r} (expected 'periodic' or 'bounded_trace')")


def _init_counters(ordered_subs):
    return {
        port: {
            "matched_obligations": 0,
            "filtered_obligations": 0,
            "delivered": 0,
            "filtered": 0,
            "overwritten": 0,
        }
        for port in ordered_subs
    }


def _finalize_result(
    *,
    image,
    producer,
    mode,
    ordered_subs,
    final_bindings,
    req_set,
    ports,
    counters,
    overwrite_clocks,
    offered,
    accepted,
    rejected,
    first_reject_clock,
    direct_culprits,
    collateral_victims,
    clocks_checked,
    sustainable_verdict,
    classification,
    max_rate,
    assumptions_user,
    properties_derived,
    orbit_info,
    base_period,
    max_cycle,
    include_trace,
    trace,
):
    conservation_ok = _verify_conservation(offered, accepted, rejected, ordered_subs, counters, ports)
    is_periodic_proven = sustainable_verdict == "periodic_proven_no_overrun"

    consumers_out = {}
    tap_loss_observed = False
    for port in ordered_subs:
        c = ports[port]
        _, role, accept_mask = final_bindings[port]
        st = counters[port]
        pm = int(c.avail())
        pf = int(c.filtered_pending())
        pe = pm + pf
        if role == "tap" and st["overwritten"] > 0:
            tap_loss_observed = True
        sat, will_sat, sat_clock = _compute_drop_saturation(
            port, overwrite_clocks[port], orbit_info, is_periodic_proven
        )
        consumers_out[port] = {
            "role": role,
            "required_delivery": port in req_set,
            "accept_mask": accept_mask,
            "matched_obligations": st["matched_obligations"],
            "filtered_obligations": st["filtered_obligations"],
            "delivered": st["delivered"],
            "filtered": st["filtered"],
            "overwritten": st["overwritten"],
            "pending_matched": pm,
            "pending_filtered": pf,
            "pending_end": pe,
            "drop_counter_value": c.dropped,
            "drop_counter_saturated": sat,
            "drop_counter_will_saturate": will_sat,
            "drop_saturation_clock": sat_clock,
        }

    diagnostics = _build_diagnostics(
        producer=producer,
        sustainable_verdict=sustainable_verdict,
        offered=offered,
        accepted=accepted,
        rejected=rejected,
        first_reject_clock=first_reject_clock,
        direct_culprits=direct_culprits,
        collateral_victims=collateral_victims,
        consumers_out=consumers_out,
        orbit_info=orbit_info,
        max_rate=max_rate,
        base_period=base_period,
        max_cycle=max_cycle,
    )

    result = {
        "schema_version": SCHEMA_VERSION,
        "compiled_image_sha256": compiled_image_hash(image),
        "producer": producer,
        "mode": mode,
        "release_latency_clocks": RELEASE_LATENCY_CLOCKS,
        "classification": classification,
        "sustainable_verdict": sustainable_verdict,
        "tap_loss_observed": tap_loss_observed,
        "arrival_invariants_proven": False,
        "assumptions_user": assumptions_user,
        "properties_derived": properties_derived,
        "conservation_ok": conservation_ok,
        "producer_stats": {
            "offers": offered,
            "accepted": accepted,
            "rejected": rejected,
            "first_reject_clock": first_reject_clock,
            "direct_culprits": direct_culprits,
            "collateral_victims": collateral_victims,
            "clocks_checked": clocks_checked,
            "max_sustainable_rate_tokens_per_clock": max_rate,
        },
        "consumers": consumers_out,
        "diagnostics": diagnostics,
    }
    if include_trace:
        result["trace"] = trace
    return result


def _step_clock(
    clock,
    fabric,
    prod,
    ordered_subs,
    ports,
    counters,
    overwrite_clocks,
    offer,
    wants_take_fn,
    stop_on_reject,
    include_trace,
    trace,
):
    """Execute one clock cycle on Fabric, returning (offered, accepted, rejected, rejected_now)."""
    offered = accepted = rejected = 0
    rejected_now = False
    took_ports = []
    filtered_ports = []
    dropped_ports = []
    loaded_tag = None

    if offer is not None:
        tag, data = offer
        offered = 1
        if prod.free():
            prod.load(tag, data)
            accepted = 1
            loaded_tag = tag
            for port in ordered_subs:
                if (ports[port].accept >> tag) & 1:
                    counters[port]["matched_obligations"] += 1
                else:
                    counters[port]["filtered_obligations"] += 1
        else:
            rejected = 1
            rejected_now = True
            if stop_on_reject:
                if include_trace:
                    trace.append({
                        "clock": clock,
                        "offer": [tag, data],
                        "accepted": False,
                        "rejected": True,
                        "takes": [],
                        "filtered": [],
                        "dropped": [],
                        "prod_valid_after": bool(prod.valid),
                        "prod_tag_after": prod.tag if prod.valid else None,
                    })
                return offered, accepted, rejected, True

    prev_dropped = {port: ports[port].dropped for port in ordered_subs}
    prev_filtered = {port: ports[port].filtered for port in ordered_subs}
    will_tap_drop = {
        port: (
            loaded_tag is not None
            and not ports[port].blocking
            and ports[port].avail()
        )
        for port in ordered_subs
    }

    for port in ordered_subs:
        c = ports[port]
        if c.avail() and wants_take_fn(port, clock):
            c.take()
            counters[port]["delivered"] += 1
            took_ports.append(port)
            will_tap_drop[port] = False

    fabric.commit()

    for port in ordered_subs:
        c = ports[port]
        if c.filtered > prev_filtered[port]:
            counters[port]["filtered"] += 1
            filtered_ports.append(port)
        elif will_tap_drop[port]:
            counters[port]["overwritten"] += 1
            overwrite_clocks[port].append(clock)
            dropped_ports.append(port)
            # Sanity check: Fabric.dropped must match min(overwritten, 255).
            expected_dropped = min(counters[port]["overwritten"], DROP_COUNTER_MAX)
            if c.dropped != expected_dropped:
                raise AssertionError(
                    f"{port}: fabric dropped={c.dropped} != expected={expected_dropped}"
                )
        elif c.dropped != prev_dropped[port]:
            raise AssertionError(f"{port}: unexpected drop counter change on clock {clock}")

    if include_trace:
        trace.append({
            "clock": clock,
            "offer": list(offer) if offer is not None else None,
            "accepted": bool(accepted),
            "rejected": bool(rejected),
            "takes": took_ports,
            "filtered": filtered_ports,
            "dropped": dropped_ports,
            "prod_valid_after": bool(prod.valid),
            "prod_tag_after": prod.tag if prod.valid else None,
        })

    return offered, accepted, rejected, rejected_now


def _gcd_fastpath_result(
    *,
    image,
    producer,
    only_port,
    accept_mask,
    req_set,
    arrival_period,
    arrival_phase,
    arrival_tags,
    sp,
    sph,
    base_period,
    max_cycle,
    assumptions_user,
    properties_derived,
):
    """Exact O(log P) fallback when base_period > max_cycle for single blocking consumer."""
    fast = analyze_periodic_blocking_fast(
        arrival_period, sp, arrival_phase=arrival_phase, service_phase=sph, accept=accept_mask
    )
    if fast["status"] not in ("no_overrun", "overrun"):
        return None
    claim = fast["status"]
    first_reject_clock = fast.get("clock")
    witness = build_gcd_certificate(image, producer, only_port, claim, first_reject_clock)
    check_schedule = {
        "mode": "periodic",
        "producer": producer,
        "arrival_period": arrival_period,
        "arrival_phase": arrival_phase,
        "arrival_tags": list(arrival_tags),
        "consumers": {only_port: {"service_period": sp, "service_phase": sph}},
    }
    witness_check = verify_witness(image, check_schedule, witness)
    if not witness_check["valid"]:
        raise AssertionError(f"GCD certificate failed independent check: {witness_check['errors']}")

    is_overrun = claim == "overrun"
    phase_fix = fast.get("phase_shift_fix")
    if is_overrun:
        same_edge = accept_mask == 0xF and (first_reject_clock % sp == sph)
        direct_culprits = [{
            "port": only_port,
            "reason": "pending_filtered" if accept_mask == 0 else "pending_matched",
            "required_delivery": only_port in req_set,
            "same_edge_take": same_edge,
        }]
        if phase_fix is not None:
            remediation = (
                f"Shift {only_port} service_phase (e.g., to {phase_fix['suggested_service_phase']}) "
                f"so delta mod {phase_fix['allowed_delta_mod']} != 0."
            )
        elif accept_mask == 0:
            remediation = "Increase arrival_period to >= 2 (filtered tokens still occupy the 1-slot producer for 1 clock)."
        elif arrival_period == 1:
            remediation = (
                "Increase arrival_period to >= 2 (registered release_latency_clocks = 1 forces II_min = 2; "
                "reducing service_period or shifting phase cannot fix arrival_period == 1)."
            )
        else:
            remediation = (
                "No phase shift resolves this overrun: reduce service_period or increase arrival_period."
            )
        diags = [
            {
                "id": "ADM-001",
                "severity": "error",
                "scope": "producer",
                "message": (
                    f"{producer} overruns at clock {first_reject_clock} "
                    f"(proven in O(log P) via periodic_math.v1; base_period={base_period}, max_cycle={max_cycle})."
                ),
                "remediation": remediation,
            },
            {
                "id": "ADM-002",
                "severity": "error",
                "scope": "blocking_consumer",
                "message": (
                    f"Single blocking subscriber {only_port} ({direct_culprits[0]['reason']}, "
                    f"required_delivery={only_port in req_set}) blocks {producer} at clock {first_reject_clock}."
                ),
                "remediation": remediation,
            },
        ]
        max_rate = None
        classification = "violation"
        verdict = "periodic_overrun"
    else:
        direct_culprits = []
        max_rate = 1.0 / arrival_period
        diags = [{
            "id": "ADM-009",
            "severity": "info",
            "scope": "throughput",
            "message": (
                f"Single-producer periodic schedule proven overrun-free in O(log P) via periodic_math.v1 "
                f"({fast.get('proof')}; base_period={base_period}, max_cycle={max_cycle}; "
                f"accepted rate = {max_rate:.6g} tokens/clock, NOT a whole-chip bound)."
            ),
            "remediation": "Evaluate other producers, lane execution, and pin timing separately.",
        }]
        classification = "conditional_pass"
        verdict = "periodic_proven_no_overrun"

    properties_derived = dict(properties_derived)
    properties_derived["analysis_method"] = "periodic_math.v1"
    properties_derived["gcd_fastpath"] = fast
    if phase_fix is not None:
        properties_derived["phase_shift_fix"] = phase_fix

    return {
        "schema_version": SCHEMA_VERSION,
        "compiled_image_sha256": compiled_image_hash(image),
        "producer": producer,
        "mode": "periodic",
        "release_latency_clocks": RELEASE_LATENCY_CLOCKS,
        "classification": classification,
        "sustainable_verdict": verdict,
        "tap_loss_observed": False,
        "arrival_invariants_proven": False,
        "assumptions_user": assumptions_user,
        "properties_derived": properties_derived,
        "conservation_ok": None,
        "producer_stats": {
            "offers": None,
            "accepted": None,
            "rejected": None,
            "first_reject_clock": first_reject_clock,
            "direct_culprits": direct_culprits,
            "collateral_victims": [],
            "clocks_checked": 0,
            "max_sustainable_rate_tokens_per_clock": max_rate,
        },
        "consumers": {
            only_port: {
                "role": "blocking",
                "required_delivery": only_port in req_set,
                "accept_mask": accept_mask,
                "matched_obligations": None,
                "filtered_obligations": None,
                "delivered": None,
                "filtered": None,
                "overwritten": 0,
                "pending_matched": None,
                "pending_filtered": None,
                "pending_end": None,
                "drop_counter_value": 0,
                "drop_counter_saturated": False,
                "drop_counter_will_saturate": False,
                "drop_saturation_clock": None,
            }
        },
        "diagnostics": diags,
        "witness": witness,
        "witness_verified": witness_check["valid"],
    }


def _run_periodic(image, producer, ordered_subs, final_bindings, req_set, cfg):
    arrival_period = cfg["arrival_period"]
    arrival_phase = cfg["arrival_phase"]
    arrival_tags = cfg["arrival_tags"]
    max_cycle = cfg["max_cycle"]
    horizon = cfg["horizon"]
    include_trace = cfg["include_trace"]
    consumers_cfg = cfg["consumers"]

    base_period = lcm(
        arrival_period * len(arrival_tags),
        *(c["service_period"] for c in consumers_cfg.values()),
    )

    assumptions_user = [
        f"mode=periodic, producer={producer}",
        f"arrival_period={arrival_period}, arrival_phase={arrival_phase}, arrival_tags={list(arrival_tags)}",
        *(
            f"consumer {port}: service_period={consumers_cfg[port]['service_period']}, "
            f"service_phase={consumers_cfg[port]['service_phase']}"
            for port in ordered_subs
        ),
    ]
    if horizon is not None:
        assumptions_user.append(f"horizon={horizon} (finite trace)")
    else:
        assumptions_user.append(f"max_cycle={max_cycle}")

    properties_derived = {
        "pre_trace_assumptions": list(PRE_TRACE_ASSUMPTIONS),
        "bindings": {
            port: {
                "producer": final_bindings[port][0],
                "mode": final_bindings[port][1],
                "accept_mask": final_bindings[port][2],
            }
            for port in ordered_subs
        },
        "accept_masks": {port: final_bindings[port][2] for port in ordered_subs},
        "roles": {port: final_bindings[port][1] for port in ordered_subs},
        "required_ports": sorted(p for p in ordered_subs if p in req_set),
        "base_period": base_period,
    }

    # Exact O(log P) fast-path when simulation would exceed max_cycle.
    if (
        horizon is None
        and base_period > max_cycle
        and len(ordered_subs) == 1
        and final_bindings[ordered_subs[0]][1] == "blocking"
        and final_bindings[ordered_subs[0]][2] in (0x0, 0xF)
        and len(arrival_tags) == 1
    ):
        only_port = ordered_subs[0]
        gcd_res = _gcd_fastpath_result(
            image=image,
            producer=producer,
            only_port=only_port,
            accept_mask=final_bindings[only_port][2],
            req_set=req_set,
            arrival_period=arrival_period,
            arrival_phase=arrival_phase,
            arrival_tags=arrival_tags,
            sp=consumers_cfg[only_port]["service_period"],
            sph=consumers_cfg[only_port]["service_phase"],
            base_period=base_period,
            max_cycle=max_cycle,
            assumptions_user=assumptions_user,
            properties_derived=properties_derived,
        )
        if gcd_res is not None:
            return gcd_res

    # Attach exact standalone tap-miss rate when producer has zero blocking subscribers.
    if (
        len(ordered_subs) == 1
        and final_bindings[ordered_subs[0]][1] == "tap"
        and final_bindings[ordered_subs[0]][2] == 0xF
        and len(arrival_tags) == 1
    ):
        only_port = ordered_subs[0]
        tap_rate = analyze_standalone_tap_rate(
            arrival_period,
            consumers_cfg[only_port]["service_period"],
            arrival_phase=arrival_phase,
            service_phase=consumers_cfg[only_port]["service_phase"],
            accept=0xF,
        )
        if tap_rate.get("status") == "ok":
            properties_derived["standalone_tap_rate"] = tap_rate

    fabric, prod, ports = _make_fabric(producer, ordered_subs, final_bindings)
    counters = _init_counters(ordered_subs)
    overwrite_clocks = {port: [] for port in ordered_subs}
    accept_clocks = []
    trace = []

    offered = accepted = rejected = 0
    first_reject_clock = None
    direct_culprits = []
    collateral_victims = []

    def wants_take(port, clock):
        return _consumer_wants_take_periodic(consumers_cfg[port], clock)

    def offer_at(clock):
        if clock % arrival_period == arrival_phase:
            idx = (clock - arrival_phase) // arrival_period
            tag = arrival_tags[idx % len(arrival_tags)]
            return tag, idx & 0xFFFF
        return None

    orbit_info = None
    max_rate = None

    if horizon is not None:
        properties_derived["horizon"] = horizon
        for clock in range(horizon):
            offer = offer_at(clock)
            if offer is not None and not prod.free() and first_reject_clock is None:
                first_reject_clock = clock
                direct_culprits, collateral_victims = _build_culprits(
                    prod, ordered_subs, ports, req_set, wants_take, clock
                )
            o, a, r, _ = _step_clock(
                clock, fabric, prod, ordered_subs, ports, counters, overwrite_clocks,
                offer, wants_take, False, include_trace, trace,
            )
            offered += o
            accepted += a
            rejected += r
        clocks_checked = horizon
        sustainable_verdict = "finite_trace_only"
        classification = "violation" if rejected > 0 else "conditional_pass"
    else:
        seen = {}
        clocks_checked = 0
        sustainable_verdict = "unknown"
        classification = "unknown"

        for clock in range(max_cycle + 1):
            if clock % base_period == 0:
                state = (
                    prod.valid,
                    prod.tag if prod.valid else None,
                    tuple(int(prod.valid and ports[p].last_seq != prod.seq) for p in ordered_subs),
                )
                if state in seen:
                    prefix = seen[state]
                    orbit_len = clock - prefix
                    overwritten_per_orbit = {
                        port: sum(1 for t in overwrite_clocks[port] if prefix <= t < clock)
                        for port in ordered_subs
                    }
                    orbit_info = {
                        "prefix_clocks": prefix,
                        "orbit_clocks": orbit_len,
                        "base_period": base_period,
                        "overwritten_per_orbit": overwritten_per_orbit,
                    }
                    properties_derived["orbit"] = orbit_info
                    accepted_in_orbit = sum(1 for t in accept_clocks if prefix <= t < clock)
                    max_rate = accepted_in_orbit / orbit_len
                    clocks_checked = clock
                    sustainable_verdict = "periodic_proven_no_overrun"
                    classification = "conditional_pass"
                    break
                seen[state] = clock

            if clock == max_cycle:
                clocks_checked = max_cycle
                break

            offer = offer_at(clock)
            if offer is not None and not prod.free():
                first_reject_clock = clock
                direct_culprits, collateral_victims = _build_culprits(
                    prod, ordered_subs, ports, req_set, wants_take, clock
                )
                o, a, r, _ = _step_clock(
                    clock, fabric, prod, ordered_subs, ports, counters, overwrite_clocks,
                    offer, wants_take, True, include_trace, trace,
                )
                offered += o
                accepted += a
                rejected += r
                clocks_checked = clock + 1
                sustainable_verdict = "periodic_overrun"
                classification = "violation"
                break

            o, a, r, _ = _step_clock(
                clock, fabric, prod, ordered_subs, ports, counters, overwrite_clocks,
                offer, wants_take, True, include_trace, trace,
            )
            offered += o
            accepted += a
            rejected += r
            if a:
                accept_clocks.append(clock)

    # If simulation hit max_cycle before orbit closure, try exact O(log P) GCD fast-path.
    if (
        horizon is None
        and sustainable_verdict == "unknown"
        and len(ordered_subs) == 1
        and final_bindings[ordered_subs[0]][1] == "blocking"
        and final_bindings[ordered_subs[0]][2] in (0x0, 0xF)
        and len(arrival_tags) == 1
    ):
        only_port = ordered_subs[0]
        gcd_res = _gcd_fastpath_result(
            image=image,
            producer=producer,
            only_port=only_port,
            accept_mask=final_bindings[only_port][2],
            req_set=req_set,
            arrival_period=arrival_period,
            arrival_phase=arrival_phase,
            arrival_tags=arrival_tags,
            sp=consumers_cfg[only_port]["service_period"],
            sph=consumers_cfg[only_port]["service_phase"],
            base_period=base_period,
            max_cycle=max_cycle,
            assumptions_user=assumptions_user,
            properties_derived=properties_derived,
        )
        if gcd_res is not None:
            return gcd_res

    result = _finalize_result(
        image=image,
        producer=producer,
        mode="periodic",
        ordered_subs=ordered_subs,
        final_bindings=final_bindings,
        req_set=req_set,
        ports=ports,
        counters=counters,
        overwrite_clocks=overwrite_clocks,
        offered=offered,
        accepted=accepted,
        rejected=rejected,
        first_reject_clock=first_reject_clock,
        direct_culprits=direct_culprits,
        collateral_victims=collateral_victims,
        clocks_checked=clocks_checked,
        sustainable_verdict=sustainable_verdict,
        classification=classification,
        max_rate=max_rate,
        assumptions_user=assumptions_user,
        properties_derived=properties_derived,
        orbit_info=orbit_info,
        base_period=base_period,
        max_cycle=max_cycle,
        include_trace=include_trace,
        trace=trace,
    )
    if sustainable_verdict == "periodic_proven_no_overrun" and orbit_info is not None:
        result["witness"] = build_periodic_orbit_witness(
            image, producer, orbit_info["prefix_clocks"], orbit_info["orbit_clocks"]
        )
    elif sustainable_verdict == "periodic_overrun" and first_reject_clock is not None:
        result["witness"] = build_counterexample_witness(
            image, producer, first_reject_clock, sorted(c["port"] for c in direct_culprits)
        )
    return result


def _run_bounded_trace(image, producer, ordered_subs, final_bindings, req_set, cfg):
    horizon = cfg["horizon"]
    include_trace = cfg["include_trace"]
    offers = cfg["offers"]
    offer_meta = cfg["offer_meta"]
    consumers_cfg = cfg["consumers"]

    fabric, prod, ports = _make_fabric(producer, ordered_subs, final_bindings)
    counters = _init_counters(ordered_subs)
    overwrite_clocks = {port: [] for port in ordered_subs}
    trace = []

    offered = accepted = rejected = 0
    first_reject_clock = None
    direct_culprits = []
    collateral_victims = []

    def wants_take(port, clock):
        return _consumer_wants_take_trace(consumers_cfg[port], clock)

    for clock in range(horizon):
        offer = offers.get(clock)
        if offer is not None and not prod.free() and first_reject_clock is None:
            first_reject_clock = clock
            direct_culprits, collateral_victims = _build_culprits(
                prod, ordered_subs, ports, req_set, wants_take, clock
            )
        o, a, r, _ = _step_clock(
            clock, fabric, prod, ordered_subs, ports, counters, overwrite_clocks,
            offer, wants_take, False, include_trace, trace,
        )
        offered += o
        accepted += a
        rejected += r

    assumptions_user = [
        f"mode=bounded_trace, producer={producer}, horizon={horizon}",
        (
            f"offers count={offer_meta['count']}"
            if offer_meta["kind"] == "offers"
            else (
                f"burst: burst_len={offer_meta['burst_len']}, intra_gap={offer_meta['intra_gap']}, "
                f"inter_gap={offer_meta['inter_gap']}, phase={offer_meta['phase']}, "
                f"repeat_count={offer_meta['repeat_count']}, arrival_tags={offer_meta['arrival_tags']}"
            )
        ),
    ]
    for port in ordered_subs:
        c = consumers_cfg[port]
        if c["kind"] == "take_edges":
            assumptions_user.append(f"consumer {port}: take_edges={sorted(c['take_edges'])}")
        else:
            stall_txt = (
                f", stall=[{c['stall_start']}, {c['stall_start'] + c['stall_len']})"
                if c["stall_start"] is not None
                else ""
            )
            assumptions_user.append(
                f"consumer {port}: service_period={c['service_period']}, "
                f"service_phase={c['service_phase']}{stall_txt}"
            )

    properties_derived = {
        "pre_trace_assumptions": list(PRE_TRACE_ASSUMPTIONS),
        "bindings": {
            port: {
                "producer": final_bindings[port][0],
                "mode": final_bindings[port][1],
                "accept_mask": final_bindings[port][2],
            }
            for port in ordered_subs
        },
        "accept_masks": {port: final_bindings[port][2] for port in ordered_subs},
        "roles": {port: final_bindings[port][1] for port in ordered_subs},
        "required_ports": sorted(p for p in ordered_subs if p in req_set),
        "horizon": horizon,
    }

    # If simulation hit max_cycle before orbit closure, try exact O(log P) GCD fast-path.
    if (
        horizon is None
        and sustainable_verdict == "unknown"
        and len(ordered_subs) == 1
        and final_bindings[ordered_subs[0]][1] == "blocking"
        and final_bindings[ordered_subs[0]][2] in (0x0, 0xF)
        and len(arrival_tags) == 1
    ):
        only_port = ordered_subs[0]
        gcd_res = _gcd_fastpath_result(
            image=image,
            producer=producer,
            only_port=only_port,
            accept_mask=final_bindings[only_port][2],
            req_set=req_set,
            arrival_period=arrival_period,
            arrival_phase=arrival_phase,
            arrival_tags=arrival_tags,
            sp=consumers_cfg[only_port]["service_period"],
            sph=consumers_cfg[only_port]["service_phase"],
            base_period=base_period,
            max_cycle=max_cycle,
            assumptions_user=assumptions_user,
            properties_derived=properties_derived,
        )
        if gcd_res is not None:
            return gcd_res

    result = _finalize_result(
        image=image,
        producer=producer,
        mode="bounded_trace",
        ordered_subs=ordered_subs,
        final_bindings=final_bindings,
        req_set=req_set,
        ports=ports,
        counters=counters,
        overwrite_clocks=overwrite_clocks,
        offered=offered,
        accepted=accepted,
        rejected=rejected,
        first_reject_clock=first_reject_clock,
        direct_culprits=direct_culprits,
        collateral_victims=collateral_victims,
        clocks_checked=horizon,
        sustainable_verdict="finite_trace_only",
        classification="violation" if rejected > 0 else "conditional_pass",
        max_rate=None,
        assumptions_user=assumptions_user,
        properties_derived=properties_derived,
        orbit_info=None,
        base_period=None,
        max_cycle=None,
        include_trace=include_trace,
        trace=trace,
    )
    if first_reject_clock is not None:
        result["witness"] = build_counterexample_witness(
            image, producer, first_reject_clock, sorted(c["port"] for c in direct_culprits)
        )
    return result


def format_admission_report(result):
    """Format a tripwire.admission.v1 result mapping as human-readable Markdown."""
    ps = result["producer_stats"]
    derived = result["properties_derived"]
    lines = [
        f"# Admission report: {result['producer']} ({result['mode']})",
        "",
        f"- Schema: `{result['schema_version']}`",
        f"- Image SHA-256: `{result['compiled_image_sha256']}`",
        f"- Classification: `{result['classification']}`",
        f"- Verdict: `{result['sustainable_verdict']}`",
        f"- Release latency: `{result['release_latency_clocks']}` clock(s)",
        f"- Tap loss observed: `{result['tap_loss_observed']}`",
        f"- Conservation OK: `{result['conservation_ok']}`",
        f"- Arrival invariants proven: `{result['arrival_invariants_proven']}`",
        "",
        "## Producer",
        "",
        f"- Offers: {ps['offers']}, Accepted: {ps['accepted']}, Rejected: {ps['rejected']}, "
        f"Clocks checked: {ps['clocks_checked']}",
    ]
    if ps["first_reject_clock"] is not None:
        lines.append(f"- First reject clock: {ps['first_reject_clock']}")
    if ps["direct_culprits"]:
        desc = ", ".join(f"{c['port']} ({c['reason']})" for c in ps["direct_culprits"])
        lines.append(f"- Direct culprits: {desc}")
    if ps["collateral_victims"]:
        lines.append(f"- Collateral victims: {', '.join(ps['collateral_victims'])}")
    if ps["max_sustainable_rate_tokens_per_clock"] is not None:
        lines.append(
            f"- Single-producer accepted rate: {ps['max_sustainable_rate_tokens_per_clock']:.6g} tokens/clock "
            f"(NOT a whole-chip bound)"
        )
    if "orbit" in derived:
        orbit = derived["orbit"]
        lines.append(
            f"- Orbit: prefix={orbit['prefix_clocks']}, length={orbit['orbit_clocks']}, "
            f"base_period={orbit['base_period']}, overwritten_per_orbit={orbit['overwritten_per_orbit']}"
        )

    lines += [
        "",
        "## Consumers",
        "",
        "| Port | Role | Req | Mask | Matched | FiltObl | Deliv | Filt | Overwr | PendM | PendF | Dropped | Sat | WillSat | SatClk |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for port, c in result["consumers"].items():
        sat_clk = str(c["drop_saturation_clock"]) if c["drop_saturation_clock"] is not None else "—"
        def _fmt(v):
            return "—" if v is None else str(v)
        lines.append(
            f"| {port} | {c['role']} | {int(c['required_delivery'])} | 0x{c['accept_mask']:x} | "
            f"{_fmt(c['matched_obligations'])} | {_fmt(c['filtered_obligations'])} | {_fmt(c['delivered'])} | "
            f"{_fmt(c['filtered'])} | {_fmt(c['overwritten'])} | {_fmt(c['pending_matched'])} | {_fmt(c['pending_filtered'])} | "
            f"{c['drop_counter_value']} | {c['drop_counter_saturated']} | "
            f"{c['drop_counter_will_saturate']} | {sat_clk} |"
        )

    lines += ["", "## Assumptions", ""]
    for item in derived.get("pre_trace_assumptions", ()):
        lines.append(f"- [pre-trace] {item}")
    for item in result["assumptions_user"]:
        lines.append(f"- [user] {item}")

    if result["diagnostics"]:
        lines += ["", "## Diagnostics", ""]
        for d in result["diagnostics"]:
            lines.append(
                f"- **{d['id']}** (`{d['severity']}`, `{d['scope']}`): {d['message']} "
                f"Remediation: {d['remediation']}"
            )
    return "\n".join(lines) + "\n"
