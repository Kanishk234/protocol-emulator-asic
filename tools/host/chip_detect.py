"""Repeatable 10/10 board-check harness for TRIPWIRE Issue #54 chip detection.

Follows the board procedure documented in Issue #54:
  1. Confirm 'not known yet' before any program has run (even with allow_clear=True).
  2. Call `run_once()` (e.g., load & run `programs/uart.trw` without leaving rst_n active).
  3. Call `host.detect_chip_version(allow_clear=True)` and record raw hex registers.
  4. Repeat `iterations` times (default 10), preserving raw RUN/ident values on any mismatch.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .host import CHIP_VERSION_UNKNOWN, CHIP_VERSION_V1_1, CHIP_VERSION_V1_2, EXPECTED_IDENT, HM, Host


def verify_chip_detection_10x(
    host: Host,
    *,
    run_once,
    reset_once=None,
    expected_version: str | None = None,
    iterations: int = 10,
) -> dict:
    """Run `iterations` fresh detection cycles and return a structured report.

    `run_once()` must leave the chip halted (or halted right after running) with
    RUN[15] (`live`) = 1. If `reset_once` is provided, it runs once before step 1
    so the pre-run check confirms a freshly reset chip reports 'not known yet'
    on a healthy bus. On v1.1.0 boards, `run_once()` must reset before calling
    `host.load()` on iteration 2+ because v1.1.0 cannot be cleared in software.
    """
    if type(iterations) is not int or iterations < 1:
        raise ValueError("iterations must be a positive integer")
    if expected_version is not None and expected_version not in (CHIP_VERSION_V1_1, CHIP_VERSION_V1_2):
        raise ValueError(f"expected_version must be '{CHIP_VERSION_V1_1}', '{CHIP_VERSION_V1_2}', or None")

    pre_run_check = None
    if reset_once is not None:
        reset_once()
        host.reset_detection()
        ident_pre = host.ident()
        run_pre = host.read(HM["run"])[0]
        det_pre = host.detect_chip_version(allow_clear=True)
        pre_run_check = {
            "ident_hex": [hex(x) for x in ident_pre],
            "run_hex": hex(run_pre),
            "detected": det_pre,
            "ok": ident_pre == EXPECTED_IDENT and run_pre == 0 and det_pre == CHIP_VERSION_UNKNOWN,
        }

    records = []
    passed = 0
    for idx in range(1, iterations + 1):
        host.reset_detection()
        run_once()
        ident = host.ident()
        run_before = host.read(HM["run"])[0]
        detected = host.detect_chip_version(allow_clear=True)
        run_after = host.read(HM["run"])[0]
        ok = (detected == expected_version) if expected_version is not None else (detected != CHIP_VERSION_UNKNOWN)
        if ok:
            passed += 1
        records.append({
            "iter": idx,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "ident_hex": [hex(x) for x in ident],
            "run_before_hex": hex(run_before),
            "run_after_hex": hex(run_after),
            "detected": detected,
            "expected": expected_version,
            "ok": ok,
        })

    return {
        "schema": "tripwire.issue54.board_check.v1",
        "expected_version": expected_version,
        "iterations": iterations,
        "passed": passed,
        "all_ok": (passed == iterations) and (pre_run_check is None or pre_run_check["ok"]),
        "pre_run_check": pre_run_check,
        "records": records,
    }
