"""Portable controls. Mutations are resealed unless specifically testing byte custody."""
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from compare import compare, deltas

HERE = Path(__file__).resolve().parent
PIN = "b48dbd28a79e5587c586a858a7144dbd1027e56cfe98a3e8cb68d12c30517fd8"


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Controls(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "pair"
        shutil.copytree(HERE / "fixture", self.root)

    def read(self, name):
        return json.loads((self.root / (name + ".json")).read_bytes())

    def reseal(self, row, arm="candidate", *, rebind_source=False, encoded=None):
        doc = self.read("manifest")
        record = doc["arms"][arm]
        if rebind_source:
            source = json.dumps(row["source"], sort_keys=True, separators=(",", ":"))
            record["source_sha256"] = digest(source.encode())
        data = encoded if encoded is not None else json.dumps(row).encode()
        (self.root / (arm + ".json")).write_bytes(data)
        record["receipt_sha256"] = digest(data)
        return self.plan(doc)

    def plan(self, doc):
        data = json.dumps(doc).encode()
        (self.root / "manifest.json").write_bytes(data)
        return digest(data)

    def reject(self, pin, status="no_comparison"):
        report = compare(self.root, pin)
        self.assertEqual(report["status"], status, report)
        for key in ("metrics", "pareto", "improved", "regressed"):
            self.assertNotIn(key, report)
        return report

    def test_fixed_tradeoff(self):
        r = compare(self.root, PIN)
        self.assertEqual((r["status"], r["pareto"]), ("compared", "tradeoff"))
        self.assertIn("synthetic", r["scope"])
        self.assertEqual(r["improved"], ["latency"])
        self.assertEqual(sorted(r["regressed"]), ["idle", "throughput"])
        for name, diff, pct in [("latency", "-2", "-20"), ("throughput", "-0.1", "-20"),
                                ("idle", "1", None)]:
            self.assertEqual(r["metrics"][name]["delta"], diff)
            self.assertEqual(r["metrics"][name]["relative_pct"], pct)

    def test_round_once_resealed(self):
        old = self.read("baseline")
        new = self.read("candidate")
        old["metrics"]["latency"]["value"] = 6652815763802
        new["metrics"]["latency"]["value"] = 8844487347280
        self.reseal(old, "baseline")
        pin = self.reseal(new)
        metric = compare(self.root, pin)["metrics"]["latency"]
        self.assertEqual(metric["delta"], "2191671583478")
        self.assertEqual(metric["relative_pct"], "32.9435183731")

    def test_rational_oracle(self):
        # Independent integer quotient/remainder oracle: no decimal arithmetic
        # in the expected difference or the percentage rounding.
        def rounded(value):
            if not value:
                return Fraction(0)
            n, d = abs(value.numerator), value.denominator
            order = len(str(n)) - len(str(d))
            if abs(value) < Fraction(10)**order:
                order -= 1
            scale = Fraction(10)**(order - 11)
            steps, rem = divmod(abs(value) / scale, 1)
            if rem > Fraction(1, 2) or (rem == Fraction(1, 2) and steps % 2):
                steps += 1
            return (steps if value > 0 else -steps) * scale

        def arm(value):
            return {"metrics": {"m": {"value": Decimal(value)}}}

        large = "9"*32 + "e100"
        for first, second in [("0", "0"), ("0", large), ("1e-100", large),
                              ("6652815763802", "8844487347280"),
                              ("12345678901234567890123456789012e-100",
                               "12345678901234567890123456789013e-100"),
                              ("1e100", "10000000000000000000000000000001e69"),
                              ("100000000000000", "112345678901250"),
                              ("100000000000000", "112345678901350")]:
            for old, new in [(first, second), (second, first)]:
                with self.subTest(old=old, new=new):
                    result = deltas({"m": {"prefer": "higher"}}, arm(old), arm(new))
                    metric = result["metrics"]["m"]
                    diff = Fraction(new) - Fraction(old)
                    self.assertEqual(Fraction(metric["delta"]), diff)
                    if Fraction(old):
                        self.assertEqual(Fraction(metric["relative_pct"]),
                                         rounded(100 * diff / Fraction(old)))
                    else:
                        self.assertIsNone(metric["relative_pct"])

    def test_dominance_and_ties(self):
        for rate, relation in [(0.6, "candidate_dominates"), (0.5, "equal"),
                               (0.4, "baseline_dominates")]:
            row = self.read("candidate")
            row["metrics"] = self.read("baseline")["metrics"]
            row["metrics"]["throughput"]["value"] = rate
            r = compare(self.root, self.reseal(row))
            self.assertEqual(r["pareto"], relation)
            self.assertIsNone(r["metrics"]["idle"]["relative_pct"])

    def test_context_mismatch(self):
        for key, v in [("clock_hz", 1000001), ("clock_hz", 1000000.0), ("seed", 12),
                       ("scope", "different"), ("workload_sha256", "f"*64),
                       ("runtime", "other"), ("tool", "other"),
                       ("start_inclusive", 11), ("stop_exclusive", 109)]:
            with self.subTest(key=key):
                row = json.loads((HERE / "fixture/candidate.json").read_bytes())
                row["context"][key] = v
                self.reject(self.reseal(row))

    def test_metric_semantics(self):
        for field in ("unit", "denominator", "prefer"):
            row = json.loads((HERE / "fixture/candidate.json").read_bytes())
            row["metrics"]["idle"][field] = "other"
            self.reject(self.reseal(row))
        del row["metrics"]["idle"]
        self.reject(self.reseal(row))

    def test_raw_invalid(self):
        for value in [True, None, -1, "2", float("inf"), float("-inf"),
                      float("nan"), 10**99, 1e-125, {}, []]:
            with self.subTest(value=value):
                row = self.read("candidate")
                row["metrics"]["idle"]["value"] = value
                self.reject(self.reseal(row))

    def test_gains_cannot_mask_failed_gate(self):
        for arm in ("baseline", "candidate"):
            for gate in ("timing", "correctness", "signoff"):
                with self.subTest(arm=arm, gate=gate):
                    row = self.read(arm)
                    row["gates"][gate] = "fail"
                    if arm == "candidate":
                        row["metrics"]["throughput"]["value"] = 1
                        row["metrics"]["idle"]["value"] = 0
                    r = self.reject(self.reseal(row, arm), "gate_failure")
                    self.assertEqual(r["failed"], [arm + ":" + gate])
                    row["gates"][gate] = "pass"
                    self.reseal(row, arm)

    def test_missing_gate_no_scores(self):
        for gate in ("timing", "correctness", "signoff"):
            row = json.loads((HERE / "fixture/candidate.json").read_bytes())
            del row["gates"][gate]
            self.reject(self.reseal(row))

    def test_unavailable_gate_or_arm(self):
        for status in ("timeout", "blocked", "not-run", "missing", "unsupported", "unknown"):
            for gate in (True, False):
                row = json.loads((HERE / "fixture/candidate.json").read_bytes())
                if gate:
                    row["gates"]["timing"] = status
                else:
                    row["status"] = status
                self.reject(self.reseal(row))

    def test_source_binding(self):
        row = self.read("candidate")
        row["source"]["model"] = "other"
        self.reject(self.reseal(row))
        self.reject(self.reseal(row, rebind_source=True))
        row["source"] = self.read("baseline")["source"]
        self.reject(self.reseal(row, rebind_source=True))

    def test_missing_or_invalid_experiment(self):
        for field, value in [("variable", ""), ("variable", "other"), ("schema", "silicon"),
                             ("metrics", {}), ("context", None)]:
            plan = json.loads((HERE / "fixture/manifest.json").read_bytes())
            plan[field] = value
            self.reject(self.plan(plan))

    def test_exact_bytes_and_missing(self):
        self.reject("0"*64)
        for path in self.root.iterdir():
            original = path.read_bytes()
            path.write_bytes(original + b" ")
            self.reject(PIN)
            path.unlink()
            self.reject(PIN)
            path.symlink_to(HERE / "fixture" / path.name)
            self.reject(PIN)
            path.unlink()
            path.write_bytes(original)

    def test_malformed_or_duplicate_fields(self):
        row = self.read("candidate")
        for data in [b'{', b'[]', b'\xff', b'{"status":"complete",' + json.dumps(row).encode()[1:]]:
            self.reject(self.reseal(row, encoded=data))

    def test_cli_exit_codes(self):
        row = self.read("candidate")
        row["gates"]["timing"] = "fail"
        for expected in (0, 2, 1):
            pin = PIN if expected == 0 else "bad" if expected == 2 else self.reseal(row)
            r = subprocess.run([sys.executable, "-B", str(HERE/"compare.py"), str(self.root),
                                "--pin", pin], capture_output=True, timeout=10)
            self.assertEqual(r.returncode, expected, r.stderr)
            self.assertIn("not chip results", json.loads(r.stdout)["scope"])


if __name__ == "__main__":
    unittest.main()
