"""Fixture failures must not be mistaken for qualifying observations."""
from pathlib import Path
import copy
import os
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
if os.environ.get("TRIPWIRE_ROOT"):
    sys.path.insert(0, str(Path(os.environ["TRIPWIRE_ROOT"]).resolve() / "tools"))
from fabric_workload import grade, simulate


@unittest.skipUnless(os.environ.get("TRIPWIRE_ROOT"), "set TRIPWIRE_ROOT to exercise the real model")
class DirectedFabric(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = simulate()

    def test_all_six_cases(self):
        result = grade(self.rows)
        for name, accepted, rejected, takes, misses, maximum in [
            ("block-3", 2, 0, 4, 0, 4),
            ("block-4", 1, 1, 2, 0, 4),
            ("block-8", 1, 1, 2, 0, 8),
            ("tap-3",   2, 0, 4, 0, 4),
            ("tap-4",   2, 0, 4, 0, 4),
            ("tap-8",   2, 0, 3, 1, 4),
        ]:
            m = result[name]["metrics"]
            self.assertEqual((m["accepted"], m["rejected"], m["takes"], m["tap_misses"],
                              m["take_latency_cycles"]["max"]), (accepted, rejected, takes, misses, maximum))

    def test_missing_case(self):
        changed = copy.deepcopy(self.rows)
        del changed["block-3"]
        with self.assertRaises(ValueError):
            grade(changed)

    def test_accepted_same_edge(self):
        changed = copy.deepcopy(self.rows)
        changed["block-4"][4]["accepted"] = True
        with self.assertRaises(ValueError):
            grade(changed)

    def test_suppressed_drop(self):
        changed = copy.deepcopy(self.rows)
        for r in changed["tap-8"][4:]:
            r["post"]["drops"]["late"] = 0
            r["pre"]["drops"]["late"] = 0
        with self.assertRaisesRegex(ValueError, "ledger"):
            grade(changed)

    def test_truncated_window(self):
        changed = copy.deepcopy(self.rows)
        changed["tap-3"].pop()
        with self.assertRaises(ValueError):
            grade(changed)

    def test_bad_head(self):
        changed = copy.deepcopy(self.rows)
        changed["block-4"][2]["pre"]["head"]["fast"] = 0x53
        with self.assertRaises(ValueError):
            grade(changed)

    def test_changed_stimulus(self):
        changed = copy.deepcopy(self.rows)
        changed["tap-4"][4]["take"]["late"] = False
        with self.assertRaises(ValueError):
            grade(changed)
