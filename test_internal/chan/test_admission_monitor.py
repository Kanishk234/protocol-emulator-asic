"""Admission contract monitor against the real trw_fabric RTL (sim-only, no RTL edits).

Replays the six historical 10-clock schedules, filtered-before-tap-drop precedence,
8-bit saturating DROPPED counter (including drop-beats-clr_dropped), and verifies
exact agreement with ``tripc.admission.analyze_admission`` (tripwire.admission.v1).

Run explicitly via:
    make -C test_internal/chan SIM=icarus COCOTB_TEST_MODULES=test_admission_monitor
    make -C test_internal/chan SIM=verilator COCOTB_TEST_MODULES=test_admission_monitor
"""
import cocotb

from test_chan import CONS, DATA, CTRL, HOST_IN, Harness
from tripc import compile_text
from tripc.admission import analyze_admission
from tripc.compiler import required_delivery_ports


async def _replay_bounded(dut, source, offers, take_map, horizon, *, clock=True):
    """Configure strictly before clock 0, then replay [0, horizon) on RTL."""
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
        for port, edges in take_map.items():
            if clk in edges:
                take_mask |= 1 << port_idx[port]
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

    # One extra idle clock lets ReadOnly() inside Harness.clock check the final DUT dropped register.
    await h.clock()
    dropped = {port: h.m.dropped[idx] for port, idx in port_idx.items()}
    return image, req_ports, accepted, rejected, takes, dropped


@cocotb.test()
async def test_six_historical_admission_schedules(dut):
    """Exact RTL parity with tripwire.admission.v1 across the 6 baseline 10-clock schedules."""
    cases = [
        ("block_take3", "", [3, 7], 2, 0, 0),
        ("block_take4", "", [4, 7], 1, 1, 0),
        ("block_take8", "", [8], 1, 1, 0),
        ("tap_take3", "tap", [3, 7], 2, 0, 0),
        ("tap_take4", "tap", [4, 7], 2, 0, 0),
        ("tap_take8", "tap", [8], 2, 0, 1),
    ]
    offers = {0: (DATA, 0xA1), 4: (DATA, 0xB2)}
    total_acc = total_rej = total_xfers = total_tap_drops = 0

    for idx, (name, mode, delayed, exp_acc, exp_rej, exp_drop) in enumerate(cases):
        source = (
            f"program {name}\n"
            "connect L0.I0 <- HOST_IN require_delivery\n"
            f"connect L1.I0 <- HOST_IN {mode}\n"
        )
        take_map = {"L0.I0": [1, 5], "L1.I0": delayed}
        image, req_ports, acc, rej, takes, dropped = await _replay_bounded(
            dut, source, offers, take_map, horizon=10, clock=(idx == 0)
        )
        schedule = {
            "mode": "bounded_trace",
            "producer": "HOST_IN",
            "horizon": 10,
            "offers": [[clk, tag, data] for clk, (tag, data) in sorted(offers.items())],
            "consumers": {port: {"take_edges": edges} for port, edges in take_map.items()},
        }
        adm = analyze_admission(image, schedule, required_ports=req_ports)

        assert len(acc) == exp_acc == adm["producer_stats"]["accepted"], name
        assert len(rej) == exp_rej == adm["producer_stats"]["rejected"], name
        assert adm["conservation_ok"] is True, name
        for port in ("L0.I0", "L1.I0"):
            assert len(takes[port]) == adm["consumers"][port]["delivered"], (name, port)
            assert dropped[port] == adm["consumers"][port]["drop_counter_value"], (name, port)
        assert dropped["L1.I0"] == exp_drop, name
        total_acc += len(acc)
        total_rej += len(rej)
        total_xfers += sum(len(v) for v in takes.values())
        total_tap_drops += dropped["L1.I0"]

    assert (total_acc, total_rej, total_xfers, total_tap_drops) == (10, 2, 19, 1)


@cocotb.test()
async def test_filtered_before_tap_drop_and_saturation(dut):
    """RTL check: filtered tokens precede tap drop; DROPPED saturates at 255 and beats clr."""
    source = (
        "program tap_sat\n"
        "connect L0.I0 <- HOST_IN tap accept=DATA\n"
    )
    h = await Harness.start(dut)
    image, _ = compile_text(source)
    tap_idx = CONS.index("L0.I0")
    await h.connect(tap_idx, HOST_IN, tap=True, accept=1 << DATA)

    # Filtered token followed by load must NOT increment DROPPED.
    assert (await h.clock(load={HOST_IN: (CTRL << 16) | 0x55}))["load"]
    await h.clock(load={HOST_IN: (DATA << 16) | 0x01})
    assert h.m.dropped[tap_idx] == 0

    # Push 260 matching DATA tokens with zero takes -> DROPPED clamps at 255.
    for i in range(260):
        clr = (1 << tap_idx) if i == 258 else 0
        await h.clock(load={HOST_IN: (DATA << 16) | (i & 0xFFFF)}, clr=clr)
    # Extra idle clock checks final DUT dropped register inside ReadOnly().
    await h.clock()
    assert h.m.dropped[tap_idx] == 255

    # Verify admission ledger matches saturation on the exact same 1 CTRL + 261 DATA sequence.
    schedule = {
        "mode": "bounded_trace",
        "producer": "HOST_IN",
        "horizon": 265,
        "offers": [[0, CTRL, 0x55]] + [[t + 1, DATA, t & 0xFFFF] for t in range(261)],
        "consumers": {"L0.I0": {"take_edges": []}},
    }
    adm = analyze_admission(image, schedule)
    assert adm["consumers"]["L0.I0"]["filtered"] == 1
    assert adm["consumers"]["L0.I0"]["drop_counter_saturated"] is True
    assert adm["consumers"]["L0.I0"]["drop_counter_value"] == 255
    assert adm["consumers"]["L0.I0"]["overwritten"] == 260
    assert adm["conservation_ok"] is True
