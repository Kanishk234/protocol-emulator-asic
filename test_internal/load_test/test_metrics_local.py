"""Local unit tests + deliberate negative-control self-tests for Issue #28 metrics."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402


def test_default_offsets_cover_distinct_mod20_and_all_mod4():
    assert len(M.DEFAULT_OFFSETS_CLK) == 10
    assert M.DEFAULT_OFFSETS_CLK[0] == 0
    assert len({o % 20 for o in M.DEFAULT_OFFSETS_CLK}) == 10
    assert {o % 4 for o in M.DEFAULT_OFFSETS_CLK} == {0, 1, 2, 3}


def test_non_repeating_stream_is_bijective_per_256():
    block0 = [M.non_repeating_byte(i) for i in range(256)]
    assert len(set(block0)) == 256


def test_wilson_95_two_sided_exact_values():
    w10 = M.wilson_95_two_sided(10, 10)
    assert abs(w10["fail_upper_95"] - 0.277533) < 1e-4
    w59 = M.wilson_95_two_sided(59, 59)
    assert w59["fail_upper_95"] > 0.05  # two-sided Wilson needs n=73, NOT 59!
    w73 = M.wilson_95_two_sided(73, 73)
    assert w73["fail_upper_95"] <= 0.05


def test_utilization_math_flags_556k_headroom_and_781k_overload():
    u417 = M.utilization_budget(60, include_uart_tx_write=True, include_i2c_ev_write=True)
    assert not u417["exceeds_100pct_rx_only"]
    u556 = M.utilization_budget(45, include_uart_tx_write=False, include_i2c_ev_write=False)
    assert 0.97 <= u556["u_rx_only_sum"] <= 0.98
    u556_w = M.utilization_budget(45, include_uart_tx_write=True, include_i2c_ev_write=False)
    assert u556_w["exceeds_100pct_with_writes"]
    u781 = M.utilization_budget(32, include_uart_tx_write=False, include_i2c_ev_write=False)
    assert u781["u_spi_rx"] > 1.0 and u781["exceeds_100pct_rx_only"]


def test_negctrl_1byte_drop_and_conservation():
    offered = [M.non_repeating_byte(i) for i in range(40)]
    ots = [i * 720 for i in range(40)]
    rx = offered[:17] + offered[18:]
    rts = [ots[i] + 550 for i in range(40) if i != 17]
    m = M.match_forward_scan(offered, rx, ots, rts)
    assert m["in_order_ok"]
    assert m["dropped_indices"] == [17]
    assert m["ambiguous_match_count"] == 0
    assert M.conservation_check(40, 39, 1, 0)["ok"]
    assert not M.conservation_check(40, 39, 0, 0)["ok"]


def test_negctrl_1byte_swap_detected_out_of_order():
    offered = [M.non_repeating_byte(i) for i in range(20)]
    swapped = list(offered)
    swapped[5], swapped[6] = swapped[6], swapped[5]
    m = M.match_forward_scan(offered, swapped)
    assert not m["in_order_ok"]
    assert m["unmatched_rx_count"] >= 1


def test_negctrl_undrained_tail_caught():
    offered = [M.non_repeating_byte(i) for i in range(20)]
    m = M.match_forward_scan(offered, offered[:18])
    assert m["tail_unmatched_count"] == 2
    assert not M.conservation_check(20, 18, 0, 0)["ok"]
    assert M.conservation_check(20, 18, 0, 2)["ok"]


def test_ipdv_excludes_lost_pairs():
    lats = {0: 500, 1: 520, 2: 510, 4: 600, 5: 605}  # index 3 lost!
    res = M.ipdv_adjacent_offered(lats)
    assert res["pairs"] == 3  # (0,1)=+20, (1,2)=-10, (4,5)=+5
    assert res["signed"]["min"] == -10.0 and res["signed"]["max"] == 20.0
    assert res["abs"]["max"] == 20.0


def test_negctrl_parity_rejects_1clk_diff():
    a = {"556k_off0": {"spi_offered": 200, "spi_rx": 200, "spi_lat_max": 1200.0}}
    b = {"556k_off0": {"spi_offered": 200, "spi_rx": 200, "spi_lat_max": 1201.0}}
    assert M.diff_parity(a, a)["parity_ok"]
    diff = M.diff_parity(a, b)
    assert not diff["parity_ok"]
    assert len(diff["mismatches"]) == 1 and diff["mismatches"][0]["field"] == "spi_lat_max"
    assert not math.isnan(M.percentiles([1, 2, 3])["p99"])
