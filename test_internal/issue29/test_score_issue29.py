"""Unit and negative-control tests for Issue #29 scorecard exit-code gating."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCORE_SCRIPT = Path(__file__).resolve().parent / "score_issue29.py"


def _proto_ok(offered: int = 100) -> dict:
    return {
        "offered": offered,
        "rx": offered,
        "dropped_count": 0,
        "tail_unmatched_count": 0,
        "in_order_ok": True,
        "ambiguous_match_count": 0,
        "conservation": {"ok": True},
        "latency_all": {"min": 10.0, "p50": 50.0, "p99": 100.0, "max": 120.0},
    }


def _load_row(mode: str, rate: str, spi_half: int, off: int, odd_tail: bool = False) -> dict:
    return {
        "key": f"{mode}_{rate}_off{off}" + ("_odd" if odd_tail else ""),
        "rate": rate,
        "spi_half": spi_half,
        "odd_tail": odd_tail,
        "unit_flags_final": [0, 0, 0, 0],
        "dropped_regs_final": [0] * 9,
        "ring_overflow_count": 0,
        "cs_events": 2,
        "i2c_ack_latency_clk": {"max": 2.0},
        "read_dur_clk": {"p50": 529.0 if mode == "d4" else 522.0},
        "spi": _proto_ok(201 if odd_tail else 1000),
        "uart": _proto_ok(120),
        "i2c": _proto_ok(64),
    }


def _write_passing_dataset(root: Path) -> None:
    for mode in ("d4", "d4_tight"):
        runs = []
        for rate, half in (("556k", 45), ("625k", 40)):
            for off in range(10):
                runs.append(_load_row(mode, rate, half, off))
        runs.append(_load_row(mode, "781k", 32, 0, odd_tail=True))
        (root / f"{mode}_verilator.json").write_text(
            json.dumps({"mode": mode, "source_sha": "deadbeef", "runs": runs}),
            encoding="utf-8",
        )
        pruns = [_load_row(mode, "556k", 45, 0), _load_row(mode, "625k", 40, 131)]
        for sim in ("verilator", "icarus"):
            (root / f"{mode}_{sim}_parity.json").write_text(
                json.dumps({"mode": mode, "source_sha": "deadbeef", "runs": pruns}),
                encoding="utf-8",
            )
    for sim in ("verilator", "icarus"):
        (root / f"uart8m_{sim}.json").write_text(
            json.dumps({
                "sim": sim,
                "exact_match": True,
                "offered_bytes": 1024,
                "received_bytes": 1024,
                "u0_flags": 0,
                "l0_framing_errors": 0,
                "l1_ring_overflow": 0,
                "xz_errors_post_reset": 0,
            }),
            encoding="utf-8",
        )


def _run_scorer(root: Path) -> tuple[int, dict]:
    out = root / "scorecard.json"
    proc = subprocess.run(
        [sys.executable, str(SCORE_SCRIPT), "--dir", str(root), "--out", str(out)],
        capture_output=True,
        text=True,
        check=False,
    )
    card = json.loads(out.read_text(encoding="utf-8"))
    return proc.returncode, card


class TestScoreIssue29(unittest.TestCase):
    def test_passing_dataset_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_passing_dataset(root)
            rc, card = _run_scorer(root)
            self.assertEqual(rc, 0)
            self.assertTrue(all(card["gates"].values()), card["gates"])

    def test_empty_dir_exits_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            rc, card = _run_scorer(Path(td))
            self.assertEqual(rc, 1)
            self.assertFalse(card["gates"]["beat_556k_10_of_10_zero_loss"])
            self.assertFalse(card["gates"]["uart_8mbaud_1024_dual_sim"])
            self.assertFalse(card["gates"]["parity_ok_all"])
            self.assertFalse(card["gates"]["odd_tail_ok"])

    def test_deliberate_lost_spi_byte_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_passing_dataset(root)
            p = root / "d4_verilator.json"
            data = json.loads(p.read_text(encoding="utf-8"))
            target = next(r for r in data["runs"] if r["rate"] == "556k" and not r["odd_tail"])
            target["spi"]["rx"] -= 1
            target["spi"]["dropped_count"] = 1
            p.write_text(json.dumps(data), encoding="utf-8")

            rc, card = _run_scorer(root)
            self.assertEqual(rc, 1)
            self.assertFalse(card["gates"]["beat_556k_10_of_10_zero_loss"])
            self.assertEqual(card["summaries"]["d4"]["rates"]["556k"]["zero_loss_runs"], 9)

    def test_deliberate_lost_uart_and_i2c_bytes_fail(self) -> None:
        for proto in ("uart", "i2c"):
            with self.subTest(proto=proto), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_passing_dataset(root)
                p = root / "d4_verilator.json"
                data = json.loads(p.read_text(encoding="utf-8"))
                target = next(r for r in data["runs"] if r["rate"] == "625k" and not r["odd_tail"])
                target[proto]["rx"] -= 1
                target[proto]["dropped_count"] = 1
                p.write_text(json.dumps(data), encoding="utf-8")

                rc, card = _run_scorer(root)
                self.assertEqual(rc, 1)
                self.assertFalse(card["gates"]["beat_556k_10_of_10_zero_loss"])

    def test_unit_flag_or_dropped_reg_or_tail_unmatched_fails(self) -> None:
        for field in ("unit_flags_final", "dropped_regs_final", "tail_unmatched_count"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_passing_dataset(root)
                p = root / "d4_verilator.json"
                data = json.loads(p.read_text(encoding="utf-8"))
                target = next(r for r in data["runs"] if r["rate"] == "556k" and not r["odd_tail"])
                if field == "unit_flags_final":
                    target["unit_flags_final"] = [0, 1, 0, 0]
                elif field == "dropped_regs_final":
                    target["dropped_regs_final"][0] = 1
                else:
                    target["spi"]["tail_unmatched_count"] = 1
                p.write_text(json.dumps(data), encoding="utf-8")

                rc, card = _run_scorer(root)
                self.assertEqual(rc, 1)
                self.assertFalse(card["gates"]["beat_556k_10_of_10_zero_loss"])

    def test_incomplete_run_count_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _write_passing_dataset(root)
            p = root / "d4_verilator.json"
            data = json.loads(p.read_text(encoding="utf-8"))
            data["runs"] = [r for r in data["runs"] if r["key"] != "d4_556k_off9"]
            p.write_text(json.dumps(data), encoding="utf-8")

            rc, card = _run_scorer(root)
            self.assertEqual(rc, 1)
            self.assertFalse(card["gates"]["beat_556k_10_of_10_zero_loss"])

    def test_odd_tail_cs_overflow_or_missing_fails(self) -> None:
        for case in ("cs_events", "ring_overflow", "missing"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_passing_dataset(root)
                p = root / "d4_tight_verilator.json"
                data = json.loads(p.read_text(encoding="utf-8"))
                if case == "missing":
                    data["runs"] = [r for r in data["runs"] if not r["odd_tail"]]
                else:
                    odd = next(r for r in data["runs"] if r["odd_tail"])
                    if case == "cs_events":
                        odd["cs_events"] = 1
                    else:
                        odd["ring_overflow_count"] = 1
                p.write_text(json.dumps(data), encoding="utf-8")

                rc, card = _run_scorer(root)
                self.assertEqual(rc, 1)
                self.assertFalse(card["gates"]["odd_tail_ok"])

    def test_uart8m_short_byte_or_bad_counter_fails(self) -> None:
        cases = (
            {"received_bytes": 1023},
            {"offered_bytes": 1025},
            {"l1_ring_overflow": 1},
            {"xz_errors_post_reset": 1},
        )
        for patch in cases:
            with self.subTest(patch=patch), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_passing_dataset(root)
                p = root / "uart8m_icarus.json"
                rec = json.loads(p.read_text(encoding="utf-8"))
                rec.update(patch)
                p.write_text(json.dumps(rec), encoding="utf-8")

                rc, card = _run_scorer(root)
                self.assertEqual(rc, 1)
                self.assertFalse(card["gates"]["uart_8mbaud_1024_dual_sim"])

    def test_conservation_or_rx_mismatch_without_drop_flag_fails(self) -> None:
        for is_odd, proto in ((False, "spi"), (True, "uart")):
            with self.subTest(odd=is_odd, proto=proto), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_passing_dataset(root)
                p = root / "d4_verilator.json"
                data = json.loads(p.read_text(encoding="utf-8"))
                target = next(r for r in data["runs"] if r["odd_tail"] == is_odd and (is_odd or r["rate"] == "556k"))
                target[proto]["rx"] -= 1
                target[proto]["conservation"]["ok"] = False
                p.write_text(json.dumps(data), encoding="utf-8")

                rc, card = _run_scorer(root)
                self.assertEqual(rc, 1)
                gate = "odd_tail_ok" if is_odd else "beat_556k_10_of_10_zero_loss"
                self.assertFalse(card["gates"][gate])

    def test_parity_mismatch_or_missing_tight_fails(self) -> None:
        for case in ("mismatch", "missing"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                _write_passing_dataset(root)
                p = root / "d4_tight_icarus_parity.json"
                if case == "missing":
                    p.unlink()
                else:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    data["runs"][0]["spi"]["rx"] -= 1
                    p.write_text(json.dumps(data), encoding="utf-8")

                rc, card = _run_scorer(root)
                self.assertEqual(rc, 1)
                self.assertFalse(card["gates"]["parity_ok_all"])


if __name__ == "__main__":
    unittest.main()
