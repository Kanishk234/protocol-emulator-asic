import pytest

import tripwire_spec as S
import tripc
from tripc.admission import (
    SCHEMA_VERSION,
    analyze_admission,
    format_admission_report,
)
from tripc.compiler import Compiler, required_delivery_ports
from tripc.response import compiled_image_hash
from tripsim.fabric import Fabric


def _oracle_run(image, producer, horizon, offer_fn, wants_take_fn):
    """Independent raw Fabric oracle with last-binding-wins resolution."""
    final = {}
    for port, src, mode, accept in image["connect"]:
        final[port] = (src, mode, accept)
    subs = sorted(p for p, (src, _, _) in final.items() if src == producer)
    fabric = Fabric(legal_sources=S.LEGAL_SOURCES)
    prod = fabric.producer(producer)
    ports = {}
    for p in subs:
        _, mode, accept = final[p]
        ports[p] = fabric.port(p)
        fabric.connect(p, producer, mode=mode, accept=accept)

    offered = accepted = rejected = 0
    overwritten = {p: 0 for p in subs}
    delivered = {p: 0 for p in subs}
    filtered = {p: 0 for p in subs}
    sat_clock = {p: None for p in subs}
    first_reject = None

    for clock in range(horizon):
        offer = offer_fn(clock)
        loaded = False
        if offer is not None:
            tag, data = offer
            offered += 1
            if prod.free():
                prod.load(tag, data)
                accepted += 1
                loaded = True
            else:
                rejected += 1
                if first_reject is None:
                    first_reject = clock
        prev_filt = {p: ports[p].filtered for p in subs}
        tap_candidate = {
            p: (loaded and not ports[p].blocking and ports[p].avail())
            for p in subs
        }
        for p in subs:
            if ports[p].avail() and wants_take_fn(p, clock):
                ports[p].take()
                delivered[p] += 1
                tap_candidate[p] = False
        fabric.commit()
        for p in subs:
            if ports[p].filtered > prev_filt[p]:
                filtered[p] += 1
            elif tap_candidate[p]:
                overwritten[p] += 1
                if overwritten[p] == 255 and sat_clock[p] is None:
                    sat_clock[p] = clock

    return {
        "offered": offered,
        "accepted": accepted,
        "rejected": rejected,
        "first_reject": first_reject,
        "delivered": delivered,
        "filtered": filtered,
        "overwritten": overwritten,
        "dropped": {p: ports[p].dropped for p in subs},
        "pending_matched": {p: int(ports[p].avail()) for p in subs},
        "pending_filtered": {p: int(ports[p].filtered_pending()) for p in subs},
        "sat_clock": sat_clock,
    }


def _check_schema_and_conservation(res, image):
    assert res["schema_version"] == SCHEMA_VERSION
    assert res["compiled_image_sha256"] == compiled_image_hash(image)
    assert res["release_latency_clocks"] == 1
    assert res["arrival_invariants_proven"] is False
    assert res["conservation_ok"] is True
    ps = res["producer_stats"]
    assert ps["offers"] == ps["accepted"] + ps["rejected"]
    for port, c in res["consumers"].items():
        assert c["pending_end"] == c["pending_matched"] + c["pending_filtered"]
        assert ps["accepted"] == (
            c["delivered"] + c["filtered"] + c["overwritten"] + c["pending_end"]
        )
        assert c["matched_obligations"] == (
            c["delivered"] + c["overwritten"] + c["pending_matched"]
        )
        assert c["filtered_obligations"] == c["filtered"] + c["pending_filtered"]
    # Never recommend "larger buffer" as remediation
    for d in res["diagnostics"]:
        assert "larger buffer" not in d["remediation"].lower()
        assert "bigger buffer" not in d["remediation"].lower()


@pytest.mark.parametrize("name,mode,take_period", [
    ("block_take3", "blocking", 3),
    ("block_take4", "blocking", 4),
    ("block_take8", "blocking", 8),
    ("tap_take3", "tap", 3),
    ("tap_take4", "tap", 4),
    ("tap_take8", "tap", 8),
])
def test_historical_10_clock_schedules(name, mode, take_period):
    suffix = " tap" if mode == "tap" else ""
    image, _ = tripc.compile_text(f"program {name}\nconnect L0.I0 <- HOST_IN{suffix}\n")
    horizon = 10
    offers = [[t, 0, t] for t in range(0, horizon, 2)]
    take_edges = [t for t in range(take_period, horizon, take_period)]

    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": horizon,
        "offers": offers,
        "consumers": {"L0.I0": {"take_edges": take_edges}},
        "include_trace": True,
    })
    oracle = _oracle_run(
        image,
        "HOST_IN",
        horizon,
        lambda t: (0, t) if t % 2 == 0 else None,
        lambda p, t: t in take_edges,
    )

    _check_schema_and_conservation(res, image)
    assert res["sustainable_verdict"] == "finite_trace_only"
    assert len(res["trace"]) == horizon
    assert res["producer_stats"]["offers"] == oracle["offered"]
    assert res["producer_stats"]["accepted"] == oracle["accepted"]
    assert res["producer_stats"]["rejected"] == oracle["rejected"]
    assert res["producer_stats"]["first_reject_clock"] == oracle["first_reject"]
    assert res["classification"] == ("violation" if oracle["rejected"] > 0 else "conditional_pass")

    c = res["consumers"]["L0.I0"]
    assert c["role"] == mode
    assert c["delivered"] == oracle["delivered"]["L0.I0"]
    assert c["filtered"] == oracle["filtered"]["L0.I0"]
    assert c["overwritten"] == oracle["overwritten"]["L0.I0"]
    assert c["drop_counter_value"] == oracle["dropped"]["L0.I0"]
    assert c["pending_matched"] == oracle["pending_matched"]["L0.I0"]
    assert c["pending_filtered"] == oracle["pending_filtered"]["L0.I0"]
    assert res["tap_loss_observed"] is (mode == "tap" and oracle["overwritten"]["L0.I0"] > 0)

    diag_ids = {d["id"] for d in res["diagnostics"]}
    if mode == "blocking":
        assert "ADM-001" in diag_ids
        assert "ADM-002" in diag_ids
        assert c["overwritten"] == 0
    else:
        assert oracle["rejected"] == 0
        assert "ADM-003" in diag_ids


def test_filtered_token_loaded_at_final_edge():
    """Contradiction catch: filtered token loaded at H-1 is pending_filtered, NOT yet filtered."""
    image, _ = tripc.compile_text("program filt\nconnect L0.I0 <- HOST_IN accept=DATA\n")
    horizon = 4
    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": horizon,
        "offers": [[3, S.TAGS["CTRL"], 0x42]],
        "consumers": {"L0.I0": {"take_edges": []}},
    })
    _check_schema_and_conservation(res, image)
    c = res["consumers"]["L0.I0"]
    assert c["matched_obligations"] == 0
    assert c["filtered_obligations"] == 1
    assert c["delivered"] == 0
    assert c["filtered"] == 0
    assert c["overwritten"] == 0
    assert c["pending_matched"] == 0
    assert c["pending_filtered"] == 1
    assert c["pending_end"] == 1
    diag_ids = {d["id"] for d in res["diagnostics"]}
    assert "ADM-005" in diag_ids
    assert "ADM-007" in diag_ids


def test_tap_filtered_token_not_counted_as_drop():
    image, _ = tripc.compile_text("program tapfilt\nconnect L0.I0 <- HOST_IN tap accept=DATA\n")
    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 4,
        "offers": [[0, S.TAGS["CTRL"], 1], [1, S.TAGS["CTRL"], 2], [2, S.TAGS["DATA"], 3]],
        "consumers": {"L0.I0": {"take_edges": [3]}},
    })
    _check_schema_and_conservation(res, image)
    c = res["consumers"]["L0.I0"]
    assert c["filtered_obligations"] == 2
    assert c["filtered"] == 2
    assert c["overwritten"] == 0
    assert c["drop_counter_value"] == 0
    assert c["matched_obligations"] == 1
    assert c["delivered"] == 1
    assert res["tap_loss_observed"] is False
    assert "ADM-007" in {d["id"] for d in res["diagnostics"]}


def test_blocking_filtered_token_holds_producer_until_edge():
    image, _ = tripc.compile_text("program blkfilt\nconnect L0.I0 <- HOST_IN accept=DATA\n")
    # Offer CTRL at clock 0; offer DATA at clock 1 -> rejected because filtered token
    # still occupies the producer until clock 1's edge.
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 1,
        "arrival_phase": 0,
        "arrival_tags": [S.TAGS["CTRL"], S.TAGS["DATA"]],
        "consumers": {"L0.I0": {"service_period": 1, "service_phase": 0}},
    })
    _check_schema_and_conservation(res, image)
    assert res["classification"] == "violation"
    assert res["sustainable_verdict"] == "periodic_overrun"
    assert res["producer_stats"]["first_reject_clock"] == 1
    culprits = res["producer_stats"]["direct_culprits"]
    assert len(culprits) == 1
    assert culprits[0]["port"] == "L0.I0"
    assert culprits[0]["reason"] == "pending_filtered"
    assert culprits[0]["same_edge_take"] is False
    assert "filtered token" in next(d for d in res["diagnostics"] if d["id"] == "ADM-001")["message"]


def test_dropped_saturation_in_bounded_trace():
    image, _ = tripc.compile_text("program sat\nconnect L0.I0 <- HOST_IN tap\n")
    # Load every clock for 260 clocks, never take -> 259 overwrites!
    # First load at clock 0; overwrites occur at clocks 1..259.
    # 255th overwrite is at clock 255.
    horizon = 260
    offers = [[t, 0, t & 0xFFFF] for t in range(horizon)]
    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": horizon,
        "offers": offers,
        "consumers": {"L0.I0": {"take_edges": []}},
    })
    oracle = _oracle_run(image, "HOST_IN", horizon, lambda t: (0, t), lambda p, t: False)
    _check_schema_and_conservation(res, image)
    c = res["consumers"]["L0.I0"]
    assert c["overwritten"] == oracle["overwritten"]["L0.I0"] == 259
    assert c["drop_counter_value"] == 255
    assert c["drop_counter_saturated"] is True
    assert c["drop_counter_will_saturate"] is True
    assert c["drop_saturation_clock"] == oracle["sat_clock"]["L0.I0"] == 255
    assert "ADM-004" in {d["id"] for d in res["diagnostics"]}


def test_dropped_saturation_projected_via_periodic_orbit():
    image, _ = tripc.compile_text("program sat_per\nconnect L0.I0 <- HOST_IN tap\n")
    # Producer loads every clock (period 1); tap takes every 3 clocks (phase 1).
    # Canonical state repeats cleanly before 255 drops!
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 1,
        "arrival_phase": 0,
        "arrival_tags": [0],
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 1}},
    })
    _check_schema_and_conservation(res, image)
    assert res["classification"] == "conditional_pass"
    assert res["sustainable_verdict"] == "periodic_proven_no_overrun"
    assert res["tap_loss_observed"] is True
    assert "trace" not in res  # default include_trace=False for periodic
    c = res["consumers"]["L0.I0"]
    assert c["drop_counter_saturated"] is False
    assert c["drop_counter_will_saturate"] is True
    sat_clock = c["drop_saturation_clock"]
    assert isinstance(sat_clock, int) and sat_clock >= 255
    # Verify exact analytical saturation clock against a raw Fabric oracle!
    oracle = _oracle_run(
        image,
        "HOST_IN",
        sat_clock + 1,
        lambda t: (0, t),
        lambda p, t: t % 3 == 1,
    )
    assert oracle["sat_clock"]["L0.I0"] == sat_clock
    assert oracle["dropped"]["L0.I0"] == 255
    assert "ADM-004" in {d["id"] for d in res["diagnostics"]}
    assert res["properties_derived"]["orbit"]["overwritten_per_orbit"]["L0.I0"] > 0
    assert res["producer_stats"]["max_sustainable_rate_tokens_per_clock"] == pytest.approx(1.0)


def test_dropped_saturation_projected_with_prefix_and_multiple_drops_per_orbit():
    image, _ = tripc.compile_text("program sat_multi\nconnect L0.I0 <- HOST_IN tap\n")
    # Tag-filtered arrival sequence with period 2 * 3 = 6 and tap service period 5 (base_period=30).
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 2,
        "arrival_phase": 0,
        "arrival_tags": [0, 0, 1],
        "consumers": {"L0.I0": {"service_period": 5, "service_phase": 3}},
    })
    _check_schema_and_conservation(res, image)
    assert res["sustainable_verdict"] == "periodic_proven_no_overrun"
    c = res["consumers"]["L0.I0"]
    assert c["drop_counter_saturated"] is False
    assert c["drop_counter_will_saturate"] is True
    sat_clock = c["drop_saturation_clock"]
    tags = [0, 0, 1]
    oracle = _oracle_run(
        image,
        "HOST_IN",
        sat_clock + 1,
        lambda t: (tags[(t // 2) % 3], t) if t % 2 == 0 else None,
        lambda p, t: t % 5 == 3,
    )
    assert oracle["sat_clock"]["L0.I0"] == sat_clock
    assert res["producer_stats"]["max_sustainable_rate_tokens_per_clock"] == pytest.approx(0.5)


def test_bounded_trace_does_not_extrapolate_saturation():
    image, _ = tripc.compile_text("program noextrap\nconnect L0.I0 <- HOST_IN tap\n")
    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 10,
        "offers": [[t, 0, t] for t in range(10)],
        "consumers": {"L0.I0": {"take_edges": []}},
    })
    c = res["consumers"]["L0.I0"]
    assert c["overwritten"] == 9
    assert c["drop_counter_saturated"] is False
    assert c["drop_counter_will_saturate"] is False
    assert c["drop_saturation_clock"] is None


def test_direct_culprits_and_collateral_victims_q_stalls_p():
    source = (
        "program shared\n"
        "connect L0.I0 <- HOST_IN require_delivery\n"
        "connect L1.I0 <- HOST_IN\n"
    )
    image, _ = tripc.compile_text(source)
    req = required_delivery_ports(source)
    assert req == frozenset({"L0.I0"})

    # Case 1: P (L0.I0, required) takes at clock 1; Q (L1.I0) never takes before clock 2 -> Q alone stalls P!
    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 5,
        "offers": [[0, 0, 10], [2, 0, 20]],
        "consumers": {
            "L0.I0": {"take_edges": [1]},
            "L1.I0": {"take_edges": [3]},
        },
    }, required_ports=req)
    _check_schema_and_conservation(res, image)
    ps = res["producer_stats"]
    assert ps["first_reject_clock"] == 2
    assert [c["port"] for c in ps["direct_culprits"]] == ["L1.I0"]
    assert ps["direct_culprits"][0]["reason"] == "pending_matched"
    assert ps["direct_culprits"][0]["required_delivery"] is False
    assert ps["collateral_victims"] == ["L0.I0"]

    # Case 2: Both P and Q still hold at clock 2 -> P is NOT the sole culprit, so still collateral victim.
    res2 = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 5,
        "offers": [[0, 0, 10], [2, 0, 20]],
        "consumers": {
            "L0.I0": {"take_edges": [2]},  # same-edge take!
            "L1.I0": {"take_edges": [3]},
        },
    }, required_ports=req)
    ps2 = res2["producer_stats"]
    assert [c["port"] for c in ps2["direct_culprits"]] == ["L0.I0", "L1.I0"]
    assert ps2["direct_culprits"][0]["same_edge_take"] is True
    assert ps2["direct_culprits"][1]["same_edge_take"] is False
    assert ps2["collateral_victims"] == ["L0.I0"]
    adm1 = next(d for d in res2["diagnostics"] if d["id"] == "ADM-001")
    assert "same-edge registered release" in adm1["message"]

    # Case 3: P alone holds -> sole culprit, NOT a collateral victim.
    res3 = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 5,
        "offers": [[0, 0, 10], [2, 0, 20]],
        "consumers": {
            "L0.I0": {"take_edges": [3]},
            "L1.I0": {"take_edges": [1]},
        },
    }, required_ports=req)
    ps3 = res3["producer_stats"]
    assert [c["port"] for c in ps3["direct_culprits"]] == ["L0.I0"]
    assert ps3["collateral_victims"] == []


def test_duplicate_connect_last_binding_wins():
    image, _ = tripc.compile_text(
        "program dup\n"
        "connect L0.I0 <- HOST_IN\n"
        "connect L0.I0 <- HOST_IN tap accept=DATA\n"
        "connect L1.I0 <- L0.O1\n"
        "connect L1.I0 <- HOST_IN\n"
    )
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 2,
        "arrival_phase": 0,
        "arrival_tags": [S.TAGS["DATA"], S.TAGS["CTRL"]],
        "consumers": {
            "L0.I0": {"service_period": 4, "service_phase": 1},
            "L1.I0": {"service_period": 2, "service_phase": 1},
        },
    })
    _check_schema_and_conservation(res, image)
    assert res["sustainable_verdict"] == "periodic_proven_no_overrun"
    assert res["consumers"]["L0.I0"]["role"] == "tap"
    assert res["consumers"]["L0.I0"]["accept_mask"] == (1 << S.TAGS["DATA"])
    assert res["consumers"]["L1.I0"]["role"] == "blocking"
    assert res["consumers"]["L1.I0"]["accept_mask"] == 0xF


def test_finite_undrained_backlog_and_periodic_horizon():
    image, _ = tripc.compile_text("program backlog\nconnect L0.I0 <- HOST_IN\n")
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 3,
        "arrival_phase": 0,
        "horizon": 7,
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 1}},
    })
    _check_schema_and_conservation(res, image)
    assert res["sustainable_verdict"] == "finite_trace_only"
    assert res["classification"] == "conditional_pass"
    assert res["producer_stats"]["max_sustainable_rate_tokens_per_clock"] is None
    c = res["consumers"]["L0.I0"]
    assert c["delivered"] == 2
    assert c["pending_matched"] == 1
    assert c["pending_filtered"] == 0
    assert "ADM-005" in {d["id"] for d in res["diagnostics"]}


def test_burst_and_stall_profiles():
    image, _ = tripc.compile_text("program burst\nconnect L0.I0 <- HOST_IN\n")
    # Burst of 2 with intra_gap=2, inter_gap=4, phase=1, repeat_count=2 -> offers at 1, 3, 7, 9
    # Consumer service_period=2, service_phase=0, stall=[2, 6) -> takes at 0, 6, 8, 10
    res = analyze_admission(image, {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 12,
        "burst": {
            "burst_len": 2,
            "intra_gap": 2,
            "inter_gap": 4,
            "phase": 1,
            "repeat_count": 2,
            "arrival_tags": [0, 1],
        },
        "consumers": {
            "L0.I0": {
                "service_period": 2,
                "service_phase": 0,
                "stall_start": 2,
                "stall_len": 4,
            }
        },
    })
    _check_schema_and_conservation(res, image)
    assert res["producer_stats"]["offers"] == 4
    # Clock 1 accepted; clock 3 rejected (stall suppressed take at 2, 4!);
    # clock 6 takes clock-1 token; clock 7 accepted; clock 8 takes clock-7 token; clock 9 accepted; clock 10 takes clock-9 token.
    assert res["producer_stats"]["accepted"] == 3
    assert res["producer_stats"]["rejected"] == 1
    assert res["producer_stats"]["first_reject_clock"] == 3
    assert res["consumers"]["L0.I0"]["delivered"] == 3
    assert res["consumers"]["L0.I0"]["pending_end"] == 0
    assert res["classification"] == "violation"


def test_max_cycle_unknown_emits_adm006():
    # Partial tag mask places this outside the single-consumer accept in (0x0, 0xf) GCD fast-path.
    image, _ = tripc.compile_text("program unk\nconnect L0.I0 <- HOST_IN accept=DATA\n")
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 101,
        "arrival_phase": 0,
        "arrival_tags": [0, 1],
        "max_cycle": 50,
        "consumers": {"L0.I0": {"service_period": 103, "service_phase": 1}},
    })
    _check_schema_and_conservation(res, image)
    assert res["classification"] == "unknown"
    assert res["sustainable_verdict"] == "unknown"
    assert res["producer_stats"]["max_sustainable_rate_tokens_per_clock"] is None
    assert "ADM-006" in {d["id"] for d in res["diagnostics"]}


def test_required_delivery_ports_matches_compiler_and_image_preserved():
    base = (
        "program reqdemo\n"
        "connect L0.I0 <- HOST_IN\n"
        "connect L1.I0 <- HOST_IN tap\n"
    )
    req_src = (
        "program reqdemo\n"
        "connect L0.I0 <- HOST_IN require_delivery\n"
        "connect L1.I0 <- HOST_IN tap\n"
    )
    comp = Compiler(req_src)
    comp.parse()
    assert required_delivery_ports(req_src) == frozenset(comp.required_ports) == frozenset({"L0.I0"})
    assert required_delivery_ports(base) == frozenset()
    img_legacy, _ = tripc.compile_text(base)
    img_req, _ = tripc.compile_text(req_src)
    assert img_req == img_legacy


def test_format_admission_report_contains_key_sections():
    image, _ = tripc.compile_text("program rep\nconnect L0.I0 <- HOST_IN\n")
    res = analyze_admission(image, {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 3,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 1}},
    })
    text = format_admission_report(res)
    assert "tripwire.admission.v1" in text
    assert "periodic_proven_no_overrun" in text
    assert "ADM-009" in text
    assert "L0.I0" in text
    assert "NOT a whole-chip bound" in text


def test_malformed_inputs_rejected():
    image, _ = tripc.compile_text(
        "program bad\nconnect L0.I0 <- HOST_IN\nconnect L1.I0 <- HOST_IN tap\n"
    )
    dup_image, _ = tripc.compile_text(
        "program dupbad\nconnect L0.I0 <- HOST_IN\nconnect L0.I0 <- HOST_IN tap\n"
    )
    filtered_image, _ = tripc.compile_text(
        "program fbad\nconnect L0.I0 <- HOST_IN accept=DATA\n"
    )

    bad_cases = [
        # Producer with no bound subscriber
        (image, {"mode": "periodic", "producer": "U0.rx", "arrival_period": 2, "consumers": {}}),
        # Missing tap subscriber in consumers
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
                 "consumers": {"L0.I0": {"service_period": 2}}}),
        # Extra consumer port
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2},
                               "HOST_OUT": {"service_period": 2}}}),
        # Bool instead of int
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": True,
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        # Negative / zero period
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 0,
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        # Phase outside [0, period)
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2, "arrival_phase": 2,
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
                 "consumers": {"L0.I0": {"service_period": 2, "service_phase": -1},
                               "L1.I0": {"service_period": 2}}}),
        # Empty / bad arrival_tags
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2, "arrival_tags": [],
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2, "arrival_tags": [4],
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2, "arrival_tags": [True],
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        # Unknown consumer key
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
                 "consumers": {"L0.I0": {"service_period": 2, "bogus": 1},
                               "L1.I0": {"service_period": 2}}}),
        # Extra unknown top-level key
        (image, {"mode": "periodic", "producer": "HOST_IN", "arrival_period": 2, "extra_key": 1,
                 "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}}}),
        # Unsupported mode
        (image, {"mode": "magic", "producer": "HOST_IN"}),
        # bounded_trace missing / both offers & burst
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "consumers": {"L0.I0": {"take_edges": []}, "L1.I0": {"take_edges": []}}}),
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "offers": [], "burst": {"burst_len": 1, "intra_gap": 1, "inter_gap": 1},
                 "consumers": {"L0.I0": {"take_edges": []}, "L1.I0": {"take_edges": []}}}),
        # Non-increasing offer clocks / out-of-range tag/data
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "offers": [[2, 0, 1], [2, 0, 2]],
                 "consumers": {"L0.I0": {"take_edges": []}, "L1.I0": {"take_edges": []}}}),
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "offers": [[5, 0, 1]],
                 "consumers": {"L0.I0": {"take_edges": []}, "L1.I0": {"take_edges": []}}}),
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "offers": [[0, 0, 0x10000]],
                 "consumers": {"L0.I0": {"take_edges": []}, "L1.I0": {"take_edges": []}}}),
        # Burst with gap < 1
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "burst": {"burst_len": 2, "intra_gap": 0, "inter_gap": 1},
                 "consumers": {"L0.I0": {"take_edges": []}, "L1.I0": {"take_edges": []}}}),
        # Mixing take_edges and service_period
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "offers": [[0, 0, 1]],
                 "consumers": {"L0.I0": {"take_edges": [1], "service_period": 2},
                               "L1.I0": {"take_edges": []}}}),
        # Partial stall spec
        (image, {"mode": "bounded_trace", "producer": "HOST_IN", "horizon": 5,
                 "offers": [[0, 0, 1]],
                 "consumers": {"L0.I0": {"service_period": 2, "stall_start": 1},
                               "L1.I0": {"take_edges": []}}}),
    ]
    for img, sched in bad_cases:
        with pytest.raises(ValueError):
            analyze_admission(img, sched)

    # Contradictory required_ports
    with pytest.raises(ValueError):
        analyze_admission(image, {
            "mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
            "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}},
        }, required_ports=["L1.I0"])  # tap cannot be required_delivery
    with pytest.raises(ValueError):
        analyze_admission(dup_image, {
            "mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
            "consumers": {"L0.I0": {"service_period": 2}},
        }, required_ports=["L0.I0"])  # duplicate binding cannot be required_delivery
    with pytest.raises(ValueError):
        analyze_admission(filtered_image, {
            "mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
            "consumers": {"L0.I0": {"service_period": 2}},
        }, required_ports=["L0.I0"])  # filtered binding cannot be required_delivery
    with pytest.raises(ValueError):
        analyze_admission(image, {
            "mode": "periodic", "producer": "HOST_IN", "arrival_period": 2,
            "consumers": {"L0.I0": {"service_period": 2}, "L1.I0": {"service_period": 2}},
        }, required_ports=["HOST_OUT"])  # unbound port


def test_short_periodic_matrix_matches_oracle():
    image, _ = tripc.compile_text(
        "program matrix\n"
        "connect L0.I0 <- HOST_IN\n"
        "connect L1.I0 <- HOST_IN tap accept=DATA|EVENT\n"
    )
    for ap in (2, 3, 4):
        for bp in (2, 3, 4):
            for tp in (1, 2, 3):
                res = analyze_admission(image, {
                    "mode": "periodic",
                    "producer": "HOST_IN",
                    "arrival_period": ap,
                    "arrival_phase": 0,
                    "arrival_tags": [0, 1],
                    "consumers": {
                        "L0.I0": {"service_period": bp, "service_phase": 1 % bp},
                        "L1.I0": {"service_period": tp, "service_phase": 0},
                    },
                })
                _check_schema_and_conservation(res, image)
                assert res["sustainable_verdict"] in (
                    "periodic_proven_no_overrun",
                    "periodic_overrun",
                )
                if res["sustainable_verdict"] == "periodic_overrun":
                    fc = res["producer_stats"]["first_reject_clock"]
                    oracle = _oracle_run(
                        image, "HOST_IN", fc + 1,
                        lambda t, ap=ap: ((t // ap) % 2, t) if t % ap == 0 else None,
                        lambda p, t, bp=bp, tp=tp: (
                            t % bp == 1 % bp if p == "L0.I0" else t % tp == 0
                        ),
                    )
                    assert oracle["first_reject"] == fc
