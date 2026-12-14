"""Negative controls for standalone grading, independent of cross-engine checks."""
import os
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from strict_grade import grade, load
from fabric_workload import simulate


@unittest.skipUnless(os.environ.get("TRIPWIRE_ROOT"), "set TRIPWIRE_ROOT to exercise the real model")
class StrictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(Path(os.environ["TRIPWIRE_ROOT"]).resolve()/"tools"))
        cls.good = simulate()

    def setUp(self):
        self.rows = deepcopy(self.good)

    def test_positive(self):
        self.assertEqual(len(grade(self.rows)), 6)

    def test_non_offer_glitch(self):
        rows = self.rows["block-8"]
        rows[1]["post"]["free"] = rows[2]["pre"]["free"] = True
        with self.assertRaisesRegex(ValueError, "blocking heads"):
            grade(self.rows)

    def test_uniform_drop_offset(self):
        for row in self.rows["tap-8"]:
            for edge in ("pre", "post"):
                row[edge]["drops"]["late"] += 1
        with self.assertRaisesRegex(ValueError, "nonzero initial"):
            grade(self.rows)

    def test_counter_bounds(self):
        for value in (-1, 256, False, 0.0):
            with self.subTest(value=value):
                self.rows["tap-8"][0]["pre"]["drops"]["late"] = value
                with self.assertRaisesRegex(ValueError, "8-bit counter"):
                    grade(self.rows)

    def test_exact_native_types(self):
        for path, forged in ((("accepted",), 1), (("pre","free"), 1), (("take","fast"), 0),
                             (("cycle",), False), (("request",), 53.0),
                             (("post","head","fast"), 53.0)):
            with self.subTest(path=path):
                corrupted = deepcopy(self.good)
                dst = corrupted["block-4"][0]
                for key in path[:-1]:
                    dst = dst[key]
                dst[path[-1]] = forged
                with self.assertRaises(ValueError):
                    grade(corrupted)

    def test_extra_subscriber(self):
        self.rows["block-3"][1]["post"]["head"]["ghost"] = None
        with self.assertRaisesRegex(ValueError, "wrong object fields"):
            grade(self.rows)

    def test_missing_counter(self):
        del self.rows["block-3"][1]["pre"]["drops"]["fast"]
        with self.assertRaisesRegex(ValueError, "wrong object fields"):
            grade(self.rows)

    def test_duplicate_json_key(self):
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            path = Path(tmp)/"case.json"
            path.write_text('{"accept":true,"accept":false}')
            with self.assertRaisesRegex(ValueError, "duplicate key"):
                load(path)
