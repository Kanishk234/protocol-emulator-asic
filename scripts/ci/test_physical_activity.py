import csv
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from physical_activity import measure, model


def macro_lib(ending):
    # Standalone handoff snapshot or scripts/ci within the repository.
    macro = Path(__file__).parent / "stock-physical-source" / "macro"
    if not macro.is_dir():
        macro = Path(__file__).resolve().parents[2] / "macro"
    return next(macro.glob(f"*/*_{ending}.lib"))


class ActivityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Path(self.tmp.name) / "edges.csv"
        self.lib = macro_lib("typ_1p20V_25C")

    def tearDown(self):
        self.tmp.cleanup()

    def run_case(self, rows, **kw):
        self.ledger.write_text("time_ns,A_MEN,A_WEN,A_REN\n" + rows, encoding="utf-8")
        args = dict(start=0, end=80, first_edge=5, period=20, source_sha="a"*40)
        args.update(kw)
        return measure(self.lib, self.ledger, **args)

    def test_all_real_liberty_corners(self):
        for ending, leakage in [("typ_1p20V_25C", "99.0077"), ("fast_1p32V_m55C", "234.7971"), ("slow_1p08V_125C", "653.2941")]:
            with self.subTest(ending=ending):
                table, leak = model(macro_lib(ending))
                self.assertEqual(len(table), 8)
                self.assertEqual(leak, Decimal(leakage))

    def test_joint_states_and_energy(self):
        result = self.run_case("5,1,1,0\n25,1,0,1\n45,0,1,0\n65,0,0,1\n")
        self.assertEqual(Decimal(result["liberty_estimated_clock_arc_energy_pJ"]), Decimal("43.8723"))
        self.assertEqual(Decimal(result["liberty_estimated_clock_arc_mean_power_uW"]), Decimal("548.40375"))
        self.assertIn("not measured", result["measurement_kind"])
        self.assertEqual(result["enabled_reads"], 1)
        self.assertEqual(result["enabled_writes"], 1)
        self.assertEqual(result["whole_chip_power"], "not measured")

    def test_missing_last_edge(self):
        with self.assertRaisesRegex(ValueError, "truncated"):
            self.run_case("5,0,1,0\n25,0,0,1\n45,0,1,0\n")

    def test_duplicate_or_missing_middle(self):
        with self.assertRaisesRegex(ValueError, "missing, duplicate"):
            self.run_case("5,0,1,0\n5,0,0,1\n45,0,1,0\n65,0,0,1\n")

    def test_unknown_enable(self):
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.run_case("5,x,1,0\n")

    def test_illegal_stock_enable(self):
        with self.assertRaisesRegex(ValueError, "complementary"):
            self.run_case("5,1,1,1\n")

    def test_outside_window(self):
        with self.assertRaisesRegex(ValueError, "out-of-window"):
            self.run_case("5,0,1,0\n25,0,0,1\n45,0,1,0\n65,0,0,1\n85,0,1,0\n")

    def test_bad_period(self):
        with self.assertRaisesRegex(ValueError, "period"):
            self.run_case("5,0,1,0\n", period=10)

    def test_wrong_lib_units(self):
        bad_lib = Path(self.tmp.name) / "bad.lib"
        original = self.lib.read_bytes()
        for old, new in [(b'(1,pf)', b'(1,ff)'), (b'1V', b'1mV'), (b'!A_MEN', b'!!A_MEN'), (b'RM_IHPSG13_1P_512x16_c2_bm_bist', b'NOT_STOCK_MACRO')]:
            with self.subTest(old=old):
                self.assertIn(old, original)
                bad_lib.write_bytes(original.replace(old, new))
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    model(bad_lib)

    def test_unterminated_quote(self):
        with self.assertRaises(csv.Error):
            self.run_case('5,0,1,"0', end=20)

    def test_ambiguous_timestamp(self):
        with self.assertRaisesRegex(ValueError, "missing, duplicate"):
            self.run_case("0_5,0,1,0\n")


if __name__ == "__main__":
    unittest.main()
