"""Issue #29 zero-gap / DMA-style host ceiling model (zero RTL edits).

Evaluates the exact v1.1.0 SPI host-link ceiling against the Issue #29 targets:
  p99 <= 454 us, 0 lost bytes, >= 194 KB/s.
Compares BOTH:
  1. Unpacked 1 B/word direct HOST_OUT (401 clks/word) -> honest stock limit (< 194 KB/s)
  2. Tagged multiplexed 2 B/word HOST_STATUS+HOST_OUT (522/529 clks/word)
  3. Single-stream tagless 2 B/word direct HOST_OUT (401 clks/word) -> >= 194 KB/s!
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metrics as M  # noqa: E402

CLK_HZ = 50_000_000.0


def _md1_summary(name: str, service_clks: float, bytes_per_word: int, target_kbs: float = 194.0) -> dict:
    mu_b_per_s = (CLK_HZ / service_clks) * bytes_per_word
    mu_kbs = mu_b_per_s / 1000.0
    svc_us = (service_clks / CLK_HZ) * 1e6
    lam = target_kbs * 1000.0
    rho = lam / mu_b_per_s
    wq_us = (rho / (2.0 * (mu_b_per_s / bytes_per_word) * (1.0 - rho))) * 1e6 if rho < 1.0 else None
    w_us = (wq_us + svc_us) if wq_us is not None else None
    # Deterministic D/D/1 worst-case burst with 3 simultaneous protocols (+1 word blocking)
    d_max_us = (3 * service_clks / CLK_HZ) * 1e6
    return {
        "model": name,
        "service_clks_per_word": service_clks,
        "bytes_per_word": bytes_per_word,
        "ceiling_kbs": round(mu_kbs, 2),
        "meets_194_kbs": mu_kbs >= target_kbs,
        "rho_at_194_kbs": round(rho, 4),
        "md1_mean_wait_us": round(w_us, 2) if w_us is not None else None,
        "dd1_3proto_max_us": round(d_max_us, 2),
        "meets_p99_454_us_at_194_kbs": (rho < 1.0) and (d_max_us <= 454.0),
    }


def evaluate_all() -> dict:
    return {
        "schema": "tripwire.issue29.zerogap.v1",
        "clock_hz": CLK_HZ,
        "target_p99_us": 454.0,
        "target_kbs": 194.0,
        "models": [
            _md1_summary("stock_poll_unpacked_1B", M.HOST_POLL_CLKS, 1),
            _md1_summary("irq_direct_unpacked_1B", M.HOST_DIRECT_CLKS, 1),
            _md1_summary("stock_poll_packed_2B", M.HOST_POLL_CLKS, 2),
            _md1_summary("tight_poll_packed_2B", M.HOST_TIGHT_POLL_CLKS, 2),
            _md1_summary("irq_direct_packed_2B_tagless", M.HOST_DIRECT_CLKS, 2),
        ],
    }


def test_zerogap_ceilings():
    r = evaluate_all()
    by_name = {m["model"]: m for m in r["models"]}
    assert not by_name["irq_direct_unpacked_1B"]["meets_194_kbs"]  # 124.69 KB/s < 194
    assert by_name["irq_direct_packed_2B_tagless"]["meets_194_kbs"]  # 249.38 KB/s >= 194
    assert by_name["irq_direct_packed_2B_tagless"]["meets_p99_454_us_at_194_kbs"]


if __name__ == "__main__":
    print(json.dumps(evaluate_all(), indent=2))
