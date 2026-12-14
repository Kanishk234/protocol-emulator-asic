import copy
import json
from pathlib import Path
import unittest

from trace_metrics import summarize


class Contract(unittest.TestCase):
    def setUp(self):
        self.base = json.loads(Path(__file__).with_name("four_clock_fixture.json").read_text())

    def test_synthetic_tap_trace(self):
        result = summarize(self.base)
        self.assertEqual((result["offers"], result["accepted"], result["takes"], result["tap_misses"]), (2, 2, 3, 1))
        self.assertEqual(result["subscriber_delivery_loss_rate"], .25)
        self.assertEqual(result["take_latency_cycles"], {"p95_nearest_rank": 4, "max": 4})

    def test_blocking_offer_rejection(self):
        e = self.base["events"]
        self.base["events"] = [
            dict(e[0], subscribers={"fast": "block", "late": "block"}), e[1],
            {"cycle": 4, "kind": "reject", "token": "b"},
            {"cycle": 5, "kind": "take", "token": "a", "subscriber": "late"},
        ]
        result = summarize(self.base)
        self.assertEqual(result["offer_rejection_rate"], .5)
        self.assertEqual(result["tap_misses"], 0)

    def test_zero_denominators_are_not_rates(self):
        self.base["events"] = []
        result = summarize(self.base)
        self.assertIsNone(result["offer_rejection_rate"])
        self.assertIsNone(result["subscriber_delivery_loss_rate"])
        self.assertEqual(result["takes_per_cycle"], 0)

    def test_refuses_invalid_or_unresolved_trace(self):
        for mutate in (
            lambda t: t.update(boundary="unknown"),
            lambda t: t["events"].pop(),
            lambda t: t["events"][0]["subscribers"].update(late="block"),
            lambda t: t["events"][-1].update(cycle=10),
            lambda t: t["events"].append(dict(t["events"][-1])),
        ):
            with self.subTest(mutate=mutate):
                modified = copy.deepcopy(self.base)
                mutate(modified)
                with self.assertRaises(ValueError):
                    summarize(modified)


if __name__ == "__main__":
    unittest.main()
