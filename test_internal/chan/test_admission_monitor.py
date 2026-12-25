"""Admission contract monitor against the real trw_fabric RTL (sim-only, no RTL edits).

Independently drives the actual Verilog fabric (trw_fabric.v, trw_chan_prod.v,
trw_chan_port.v), records exact DUT accept/reject edges, (clock, tag, data) takes,
and live DUT ``dropped`` register values, then compares them against:
  - ``tripc.admission.analyze_admission`` (tripwire.admission.v1)
  - ``tripc.periodic_math.analyze_periodic_blocking_fast``
  - ``tripc.admission_witness.verify_witness``
  - ``tripc.periodic_channel.analyze_periodic_channel`` (brute-force reference)

Includes deliberate negative controls proving the comparison logic rejects
corrupted predictions and tampered witnesses.

Run explicitly via:
    make -C test_internal/chan SIM=icarus SIM_BUILD=sim_build/adm_ic \
        COCOTB_RESULTS_FILE=results_admission.xml COCOTB_TEST_MODULES=test_admission_monitor
    make -C test_internal/chan SIM=verilator SIM_BUILD=sim_build/adm_vl \
        COCOTB_RESULTS_FILE=results_admission_vl.xml COCOTB_TEST_MODULES=test_admission_monitor
"""
import cocotb

from cocotb.triggers import FallingEdge, ReadOnly

from test_chan import CONS, CTRL, DATA, HOST_IN, Harness, bits
from tripc import compile_text
from tripc.admission import analyze_admission
from tripc.admission_witness import verify_witness
from tripc.compiler import required_delivery_ports
from tripc.periodic_channel import analyze_periodic_channel
from tripc.periodic_math import analyze_periodic_blocking_fast


async def _post_edge_dropped(dut, c_idx, *, exit_to_falling=False):
    """Read DUT dropped register in ReadOnly() after the rising edge settles.

    Only pass exit_to_falling=True immediately before Harness.start(dut, clock=False);
    never before another h.clock() call (which already begins with FallingEdge).
    """
    await ReadOnly()
    val = bits(int(dut.dropped.value), c_idx, 8)
    if exit_to_falling:
        await FallingEdge(dut.clk)
    return val


def _check_rtl_matches_admission(adm, *, port_order, accepted, rejected, takes, dropped):
    """Independent checker comparing observed RTL trace against tripwire.admission.v1."""
    ps = adm["producer_stats"]
    if len(accepted) != ps["accepted"]:
        raise AssertionError(f"accepted count mismatch: rtl={len(accepted)} vs adm={ps['accepted']}")
    if len(rejected) != ps["rejected"]:
        raise AssertionError(f"rejected count mismatch: rtl={len(rejected)} vs adm={ps['rejected']}")
    expected_first_rej = rejected[0] if rejected else None
    if expected_first_rej != ps["first_reject_clock"]:
        raise AssertionError(
            f"first_reject_clock mismatch: rtl={expected_first_rej} vs adm={ps['first_reject_clock']}"
        )
    if adm["conservation_ok"] is not True:
        raise AssertionError("admission conservation_ok is not True")
    for port in port_order:
        c = adm["consumers"][port]
        if len(takes[port]) != c["delivered"]:
            raise AssertionError(f"{port}: delivered mismatch: rtl={len(takes[port])} vs adm={c['delivered']}")
        if dropped[port] != c["drop_counter_value"]:
            raise AssertionError(f"{port}: dropped mismatch: rtl={dropped[port]} vs adm={c['drop_counter_value']}")


async def _replay_trace(dut, source, offers, take_fn, horizon, *, clock=True):
    """Configure strictly before clock 0, then replay [0, horizon) on real RTL.

    Captures accepted/rejected offer clocks, exact (clock, tag, data) take events,
    filtered-token clears, and final DUT ``dropped`` register after an idle edge.
    """
    h = await Harness.start(dut, clock=clock)
    image, _ = compile_text(source)
    req_ports = required_delivery_ports(source)
    for port, producer, mode, accept in image["connect"]:
        assert producer == "HOST_IN"
        await h.connect(CONS.index(port), HOST_IN, tap=(mode == "tap"), accept=accept)

    port_idx = {port: CONS.index(port) for port, *_ in image["connect"]}
    accepted = []
    rejected = []
    takes = {port: [] for port in port_idx}
    for clk in range(horizon):
        load = {}
        if clk in offers:
            tag, data = offers[clk]
            load[HOST_IN] = (tag << 16) | data
        take_mask = 0
        for port, idx in port_idx.items():
            if take_fn(port, clk):
                take_mask |= 1 << idx
        r = await h.clock(load=load, take=take_mask)
        if clk in offers:
            if r["load"]:
                accepted.append(clk)
            else:
                rejected.append(clk)
        for c_idx, tok in r["take"]:
            for port, idx in port_idx.items():
                if idx == c_idx:
                    takes[port].append((clk, tok >> 16, tok & 0xFFFF))

    # Read DUT dropped register in ReadOnly() after the final clock's rising edge settles,
    # then advance to FallingEdge so subsequent Harness.start() writes are legal in cocotb.
    await ReadOnly()
    dropped = {port: bits(int(dut.dropped.value), idx, 8) for port, idx in port_idx.items()}
    await FallingEdge(dut.clk)
    return image, req_ports, accepted, rejected, takes, dropped


@cocotb.test()
async def test_six_historical_admission_schedules(dut):
    """Exact RTL event-timing, payload, and counter parity across the 6 baseline 10-clock schedules."""
    cases = [
        ("block_take3", "", [3, 7], [0, 4], [],
         {"L0.I0": [(1, DATA, 0xA1), (5, DATA, 0xB2)], "L1.I0": [(3, DATA, 0xA1), (7, DATA, 0xB2)]}, 0),
        ("block_take4", "", [4, 7], [0], [4],
         {"L0.I0": [(1, DATA, 0xA1)], "L1.I0": [(4, DATA, 0xA1)]}, 0),
        ("block_take8", "", [8], [0], [4],
         {"L0.I0": [(1, DATA, 0xA1)], "L1.I0": [(8, DATA, 0xA1)]}, 0),
        ("tap_take3", "tap", [3, 7], [0, 4], [],
         {"L0.I0": [(1, DATA, 0xA1), (5, DATA, 0xB2)], "L1.I0": [(3, DATA, 0xA1), (7, DATA, 0xB2)]}, 0),
        ("tap_take4", "tap", [4, 7], [0, 4], [],
         {"L0.I0": [(1, DATA, 0xA1), (5, DATA, 0xB2)], "L1.I0": [(4, DATA, 0xA1), (7, DATA, 0xB2)]}, 0),
        ("tap_take8", "tap", [8], [0, 4], [],
         {"L0.I0": [(1, DATA, 0xA1), (5, DATA, 0xB2)], "L1.I0": [(8, DATA, 0xB2)]}, 1),
    ]
    offers = {0: (DATA, 0xA1), 4: (DATA, 0xB2)}
    total_acc = total_rej = total_xfers = total_tap_drops = 0

    for idx, (name, mode, delayed, exp_acc, exp_rej, exp_takes, exp_drop) in enumerate(cases):
        source = (
            f"program {name}\n"
            "connect L0.I0 <- HOST_IN require_delivery\n"
            f"connect L1.I0 <- HOST_IN {mode}\n"
        )
        take_map = {"L0.I0": [1, 5], "L1.I0": delayed}
        image, req_ports, acc, rej, takes, dropped = await _replay_trace(
            dut, source, offers, lambda p, c, tm=take_map: c in tm[p], horizon=10, clock=(idx == 0)
        )
        schedule = {
            "mode": "bounded_trace",
            "producer": "HOST_IN",
            "horizon": 10,
            "offers": [[clk, tag, data] for clk, (tag, data) in sorted(offers.items())],
            "consumers": {port: {"take_edges": edges} for port, edges in take_map.items()},
        }
        adm = analyze_admission(image, schedule, required_ports=req_ports)

        assert acc == exp_acc, (name, acc)
        assert rej == exp_rej, (name, rej)
        assert takes == exp_takes, (name, takes)
        assert dropped["L0.I0"] == 0 and dropped["L1.I0"] == exp_drop, (name, dropped)
        _check_rtl_matches_admission(
            adm, port_order=("L0.I0", "L1.I0"),
            accepted=acc, rejected=rej, takes=takes, dropped=dropped,
        )
        if exp_rej:
            assert adm["classification"] == "violation"
            assert adm["witness"]["kind"] == "counterexample_trace"
            assert verify_witness(image, schedule, adm["witness"])["valid"] is True
            assert [c["port"] for c in adm["producer_stats"]["direct_culprits"]] == ["L1.I0"]
            assert adm["producer_stats"]["collateral_victims"] == ["L0.I0"]
            if name == "block_take4":
                assert adm["producer_stats"]["direct_culprits"][0]["same_edge_take"] is True
        else:
            assert adm["classification"] == "conditional_pass"
            assert adm["sustainable_verdict"] == "finite_trace_only"
            assert adm["tap_loss_observed"] is (exp_drop > 0)

        total_acc += len(acc)
        total_rej += len(rej)
        total_xfers += sum(len(v) for v in takes.values())
        total_tap_drops += dropped["L1.I0"]

    assert (total_acc, total_rej, total_xfers, total_tap_drops) == (10, 2, 19, 1)


@cocotb.test()
async def test_periodic_phase_rates_and_coprime_rtl_parity(dut):
    """Equal-rate phase collision vs disjoint safe, oversubscribed, and tractable coprime vs RTL."""
    source = "program single\nconnect L0.I0 <- HOST_IN require_delivery\n"
    cases = [
        # (name, P_a, phi_a, P_c, phi_c, horizon, exp_verdict, exp_first_rej)
        ("equal_rate_collide", 3, 0, 3, 0, 10, "periodic_overrun", 3),
        ("equal_rate_disjoint", 3, 0, 3, 1, 15, "periodic_proven_no_overrun", None),
        ("oversubscribed_2_3", 2, 0, 3, 1, 10, "periodic_overrun", 4),
        ("coprime_5_7", 5, 0, 7, 1, 30, "periodic_overrun", 15),
    ]
    for idx, (name, pa, pha, pc, phc, horizon, exp_verdict, exp_rej) in enumerate(cases):
        offers = {t: (DATA, (t // pa) & 0xFFFF) for t in range(pha, horizon, pa)}
        image, req_ports, acc, rej, takes, dropped = await _replay_trace(
            dut, source, offers, lambda _p, c, _pc=pc, _phc=phc: c % _pc == _phc,
            horizon=horizon, clock=(idx == 0),
        )
        sched = {
            "mode": "periodic",
            "producer": "HOST_IN",
            "arrival_period": pa,
            "arrival_phase": pha,
            "consumers": {"L0.I0": {"service_period": pc, "service_phase": phc}},
        }
        adm = analyze_admission(image, sched, required_ports=req_ports)
        fast = analyze_periodic_blocking_fast(pa, pc, arrival_phase=pha, service_phase=phc)
        bf = analyze_periodic_channel(pa, pc, arrival_phase=pha, service_phase=phc)

        assert adm["sustainable_verdict"] == exp_verdict, name
        assert adm["producer_stats"]["first_reject_clock"] == exp_rej, name
        assert (rej[0] if rej else None) == exp_rej, (name, rej)
        assert fast.get("clock") == exp_rej and bf.get("clock") == exp_rej, (name, fast, bf)
        assert verify_witness(image, sched, adm["witness"])["valid"] is True, name
        assert dropped["L0.I0"] == 0, name
        if exp_rej is None:
            assert rej == [] and len(acc) == len(offers)
            assert adm["classification"] == "conditional_pass"
            assert adm["witness"]["kind"] == "periodic_orbit"
        else:
            assert adm["classification"] == "violation"
            assert adm["witness"]["kind"] == "counterexample_trace"
            if name == "equal_rate_collide":
                assert adm["producer_stats"]["direct_culprits"][0]["same_edge_take"] is True


@cocotb.test()
async def test_multicast_culprit_victim_and_independent_tap(dut):
    """3-way multicast: slow blocking L1.I0 blocks HOST_IN and makes required L0.I0 a victim; tap unblocked."""
    source = (
        "program mc3\n"
        "connect L0.I0 <- HOST_IN require_delivery\n"
        "connect L1.I0 <- HOST_IN\n"
        "connect L0.I1 <- HOST_IN tap\n"
    )
    offers = {0: (DATA, 0x11), 4: (DATA, 0x22)}
    take_map = {"L0.I0": [1, 5], "L1.I0": [8], "L0.I1": [3, 7]}
    image, req_ports, acc, rej, takes, dropped = await _replay_trace(
        dut, source, offers, lambda p, c: c in take_map[p], horizon=10, clock=True
    )
    sched = {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 10,
        "offers": [[clk, tag, data] for clk, (tag, data) in sorted(offers.items())],
        "consumers": {p: {"take_edges": e} for p, e in take_map.items()},
    }
    adm = analyze_admission(image, sched, required_ports=req_ports)
    assert acc == [0] and rej == [4]
    assert takes == {
        "L0.I0": [(1, DATA, 0x11)],
        "L1.I0": [(8, DATA, 0x11)],
        "L0.I1": [(3, DATA, 0x11)],
    }
    assert dropped == {"L0.I0": 0, "L1.I0": 0, "L0.I1": 0}
    _check_rtl_matches_admission(
        adm, port_order=("L0.I0", "L1.I0", "L0.I1"),
        accepted=acc, rejected=rej, takes=takes, dropped=dropped,
    )
    assert [c["port"] for c in adm["producer_stats"]["direct_culprits"]] == ["L1.I0"]
    assert adm["producer_stats"]["collateral_victims"] == ["L0.I0"]
    assert verify_witness(image, sched, adm["witness"])["valid"] is True


@cocotb.test()
async def test_pending_tokens_at_finite_horizon_end(dut):
    """Finite trace ending with filtered or matched pending token at edge H-1."""
    source = "program pend\nconnect L0.I0 <- HOST_IN accept=DATA\n"
    for idx, (tag, exp_pm, exp_pf) in enumerate(((CTRL, 0, 1), (DATA, 1, 0))):
        offers = {0: (tag, 0x42)}
        image, req_ports, acc, rej, takes, dropped = await _replay_trace(
            dut, source, offers, lambda _p, _c: False, horizon=1, clock=(idx == 0)
        )
        sched = {
            "mode": "bounded_trace",
            "producer": "HOST_IN",
            "horizon": 1,
            "offers": [[0, tag, 0x42]],
            "consumers": {"L0.I0": {"take_edges": []}},
        }
        adm = analyze_admission(image, sched, required_ports=req_ports)
        assert acc == [0] and rej == [] and takes == {"L0.I0": []}
        assert dropped == {"L0.I0": 0}
        c = adm["consumers"]["L0.I0"]
        assert c["pending_matched"] == exp_pm and c["pending_filtered"] == exp_pf
        assert c["pending_end"] == 1 and c["filtered"] == 0 and c["delivered"] == 0
        assert adm["sustainable_verdict"] == "finite_trace_only"
        assert "ADM-005" in {d["id"] for d in adm["diagnostics"]}
        _check_rtl_matches_admission(
            adm, port_order=("L0.I0",), accepted=acc, rejected=rej, takes=takes, dropped=dropped
        )


@cocotb.test()
async def test_filtered_before_tap_drop_actual_and_predicted_saturation(dut):
    """RTL check: filtered precedes tap drop; DROPPED clamps at 255, beats clr; periodic sat_clock exact."""
    source = "program tap_sat\nconnect L0.I0 <- HOST_IN tap accept=DATA\n"
    h = await Harness.start(dut, clock=True)
    image, _ = compile_text(source)
    tap_idx = CONS.index("L0.I0")
    await h.connect(tap_idx, HOST_IN, tap=True, accept=1 << DATA)

    # clk 0: CTRL filtered; clk 1: DATA 0x01 clears CTRL without incrementing DROPPED.
    assert (await h.clock(load={HOST_IN: (CTRL << 16) | 0x55}))["load"]
    await h.clock(load={HOST_IN: (DATA << 16) | 0x01})
    assert await _post_edge_dropped(dut, tap_idx) == 0

    # clk 2..261 (i=0..259): 260 matching DATA overwrites; sample DUT dropped post-edge in ReadOnly().
    prev_drop = 0
    rtl_sat_clock = None
    for i in range(260):
        clr = (1 << tap_idx) if i == 258 else 0
        await h.clock(load={HOST_IN: (DATA << 16) | (i & 0xFFFF)}, clr=clr)
        cur = await _post_edge_dropped(dut, tap_idx)
        if prev_drop < 255 and cur == 255:
            rtl_sat_clock = 2 + i
        prev_drop = cur
    assert prev_drop == 255
    assert rtl_sat_clock == 256
    # Verify clr_dropped without simultaneous drop clears the counter to 0.
    await h.clock(clr=1 << tap_idx)
    assert await _post_edge_dropped(dut, tap_idx, exit_to_falling=True) == 0

    schedule = {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 265,
        "offers": [[0, CTRL, 0x55], [1, DATA, 0x01]] + [[2 + i, DATA, i & 0xFFFF] for i in range(260)],
        "consumers": {"L0.I0": {"take_edges": []}},
    }
    adm = analyze_admission(image, schedule)
    c = adm["consumers"]["L0.I0"]
    assert c["filtered"] == 1
    assert c["drop_counter_saturated"] is True
    assert c["drop_counter_will_saturate"] is True
    assert c["drop_saturation_clock"] == rtl_sat_clock
    assert c["drop_counter_value"] == 255
    assert c["overwritten"] == 260
    assert adm["conservation_ok"] is True

    # Predicted future saturation on a periodic tap (orbit finishes well before 255 drops).
    tap_src = "program tap_pred\nconnect L0.I0 <- HOST_IN tap\n"
    tap_img, _ = compile_text(tap_src)
    pred_sched = {
        "mode": "periodic",
        "producer": "HOST_IN",
        "arrival_period": 1,
        "arrival_phase": 0,
        "consumers": {"L0.I0": {"service_period": 3, "service_phase": 1}},
    }
    pred_adm = analyze_admission(tap_img, pred_sched)
    pc = pred_adm["consumers"]["L0.I0"]
    assert pred_adm["classification"] == "conditional_pass"
    assert pred_adm["sustainable_verdict"] == "periodic_proven_no_overrun"
    assert pc["drop_counter_saturated"] is False
    assert pc["drop_counter_will_saturate"] is True
    sat_clk = pc["drop_saturation_clock"]
    assert isinstance(sat_clk, int) and sat_clk >= 255

    # Replay real RTL through sat_clk + 1 and verify DUT hits 255 on the exact predicted clock.
    h2 = await Harness.start(dut, clock=False)
    await h2.connect(tap_idx, HOST_IN, tap=True, accept=0xF)
    prev_d = 0
    obs_sat = None
    for clk in range(sat_clk + 1):
        take = (1 << tap_idx) if clk % 3 == 1 else 0
        await h2.clock(load={HOST_IN: (DATA << 16) | (clk & 0xFFFF)}, take=take)
        cur_d = await _post_edge_dropped(dut, tap_idx, exit_to_falling=(clk == sat_clk))
        if prev_d < 255 and cur_d == 255:
            obs_sat = clk
        prev_d = cur_d
    assert obs_sat == sat_clk, (obs_sat, sat_clk)


@cocotb.test()
async def test_bounded_burst_stall_recovery_and_negative_controls(dut):
    """Finite burst + service stall + recovery vs RTL, plus deliberate mismatch negative controls."""
    source = "program burst\nconnect L0.I0 <- HOST_IN require_delivery\n"
    offers = {1: (0, 0), 3: (1, 1), 7: (0, 2), 9: (1, 3)}
    image, req_ports, acc, rej, takes, dropped = await _replay_trace(
        dut, source, offers,
        lambda _p, c: (not (2 <= c < 6)) and (c % 2 == 0),
        horizon=12, clock=True,
    )
    sched = {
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
            "L0.I0": {"service_period": 2, "service_phase": 0, "stall_start": 2, "stall_len": 4}
        },
    }
    adm = analyze_admission(image, sched, required_ports=req_ports)
    assert acc == [1, 7, 9] and rej == [3]
    assert takes == {"L0.I0": [(6, 0, 0), (8, 0, 2), (10, 1, 3)]}
    assert dropped == {"L0.I0": 0}
    _check_rtl_matches_admission(
        adm, port_order=("L0.I0",), accepted=acc, rejected=rej, takes=takes, dropped=dropped
    )
    assert verify_witness(image, sched, adm["witness"])["valid"] is True

    # Negative controls: corrupted predictions and tampered witness MUST be caught.
    bad_rej = dict(adm, producer_stats=dict(adm["producer_stats"], first_reject_clock=4))
    caught_rej = False
    try:
        _check_rtl_matches_admission(
            bad_rej, port_order=("L0.I0",), accepted=acc, rejected=rej, takes=takes, dropped=dropped
        )
    except AssertionError:
        caught_rej = True
    assert caught_rej

    bad_deliv = dict(
        adm,
        consumers={"L0.I0": dict(adm["consumers"]["L0.I0"], delivered=2)},
    )
    caught_deliv = False
    try:
        _check_rtl_matches_admission(
            bad_deliv, port_order=("L0.I0",), accepted=acc, rejected=rej, takes=takes, dropped=dropped
        )
    except AssertionError:
        caught_deliv = True
    assert caught_deliv

    tampered_witness = dict(adm["witness"], first_reject_clock=4)
    assert verify_witness(image, sched, tampered_witness)["valid"] is False
