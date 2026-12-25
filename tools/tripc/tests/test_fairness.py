"""Tests for static lane scheduling & fairness lint (Issue #11, candidate S1)."""
from __future__ import annotations

from pathlib import Path

from tripc import compile_file
from tripc.fairness import analyze_image_fairness, analyze_lane_fairness
from tripsim.asm import reflex

PROGRAMS = Path(__file__).resolve().parents[3] / "programs"


def test_shipped_catchall_programs_are_exempt_and_unsafe_for_slot_rr():
    for name in ("uart_rolling_capture.trw", "i2c_controller_arbitration.trw", "i2c_controller_arbitration_1mhz.trw"):
        img, _ = compile_file(str(PROGRAMS / name))
        rep = analyze_image_fairness(img)["lanes"]["L0"]
        assert rep["intentional_catchalls"], name
        assert rep["class_rr_safe"] is True
        assert rep["slot_rr_safe"] is False


def test_uart_spi_i2c_flags_l1_cross_class_and_l0_urgent_chain():
    img, _ = compile_file(str(PROGRAMS / "uart_spi_i2c.trw"))
    rep = analyze_image_fairness(img)
    l1 = rep["lanes"]["L1"]
    l0 = rep["lanes"]["L0"]
    assert l1["cross_class_contention"], "L1 SPI(I0) vs UART(I1) contention must be flagged"
    assert l1["class_rr_safe"] is True
    assert l0["max_urgent_chain"] > 4
    assert l0["exceeds_urgent_yield_k"] is True


def test_intra_class_overlap_and_always_ready_urgent_flagged():
    slots = [
        reflex(op="ADD", dst="r0", a="r0", b=1, urgent=False),
        reflex(op="ADD", dst="r1", a="r1", b=1, urgent=False),
        reflex(op="ADD", dst="r2", a="r2", b=1, urgent=True),
    ]
    rep = analyze_lane_fairness(slots)
    assert rep["always_ready_urgent"] == [2]
    assert rep["intra_class_overlap"] == [{"hi": 0, "lo": 1, "class": "OTHER"}]
    assert rep["slot_rr_safe"] is True
