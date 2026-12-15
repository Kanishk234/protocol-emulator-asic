"""Controls for the wrapper, never a substitute for stock simulator tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import case_contract
import runner
import rtl_contract
import decoder_tee
import suite


class Suite(unittest.TestCase):
    def setUp(self):
        self.stock = suite.stock_plan()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name).resolve()
        self.spec = suite.plan("smoke", self.stock)
        self.r = dict(schema=1, commit=suite.REV, tree=self.stock["tree"], profile=None,
                      exact_cases_qualified=False, status="pass",
                      lanes={name: dict(status="not-run") for name in suite.LANES})
        for name in suite.BASE:
            self.seed(name)

    def seed(self, name):
        log = name + ".log"
        (self.out / log).write_text("synthetic\n")
        self.r["lanes"][name] = dict(status="pass", log=log, exit_code=0,
                                     argv=runner.lanes(self.out)[name][0] if name in suite.BASE else [])

    def verify(self, code=0, minimum=0):
        (self.out / "receipt.json").write_text(json.dumps(self.r))
        return suite.verify(self.out, self.spec, self.stock, code, minimum, self.out)

    def test_smoke_is_not_exact(self):
        result = self.verify()
        self.assertEqual(result["status"], "pass")
        self.assertFalse(result["stock_exact_cases"])

    def test_no_pass_on_nonzero(self):
        self.assertEqual(self.verify(1)["status"], "unverified")
        self.r["lanes"]["generator"]["status"] = "timeout"
        self.assertEqual(self.verify(1)["status"], "timeout")
        self.r["lanes"]["generator"]["status"] = "fail"
        self.assertEqual(self.verify(1)["status"], "fail")

    def test_forged_green_lanes(self):
        for field, value in (("exit_code", 1), ("log", "repo-audit.log"), ("argv", [])):
            with self.subTest(field=field):
                before = self.r["lanes"]["generator"][field]
                self.r["lanes"]["generator"][field] = value
                with self.assertRaises(ValueError):
                    self.verify()
                self.r["lanes"]["generator"][field] = before

    def test_missing_stale_or_wrong_profile(self):
        with self.assertRaises(ValueError):
            self.verify(minimum=10**30)
        (self.out / "generator.log").unlink()
        with self.assertRaises(ValueError):
            self.verify()
        self.seed("generator")
        self.r["profile"] = "reg-exact"
        with self.assertRaises(ValueError):
            self.verify()

    def test_duplicate_receipt_key(self):
        f = self.out / "receipt.json"
        f.write_text(json.dumps(self.r)[:-1] + ', "profile": null}')
        with self.assertRaises(ValueError):
            suite.verify(self.out, self.spec, self.stock, 0, 0, self.out)

    def test_missing_prerequisite_not_a_skip(self):
        for name in suite.BASE:
            self.r["lanes"][name] = dict(status="not-run")
        self.r.update(status="blocked", reason="missing required fixture")
        self.assertEqual(self.verify(2)["status"], "blocked")

    def case_fixture(self, cases, skips=0, xml_tag=None):
        tag = "capture-" + "a"*32
        x = ET.Element("testsuites")
        group = ET.SubElement(x, "testsuite", name=xml_tag or tag, tests=str(len(cases)),
                              failures="0", errors="0", skipped=str(skips))
        for i, (klass, name) in enumerate(cases):
            c = ET.SubElement(group, "testcase", classname=klass, name=name)
            if i < skips:
                ET.SubElement(c, "skipped")
        raw = ET.tostring(x)
        self.seed("capture-oracle")
        (self.out / "capture.xml").write_bytes(raw)
        self.r["lanes"]["capture-oracle"].update(junit="capture.xml", junit_sha256=suite.digest(raw),
            junit_counts=runner._counts(x), case_check={"observed": [], "issues": [], "suite": tag})
        if xml_tag is None:
            self.r["lanes"]["capture-oracle"]["case_check"] = case_contract.grade(x, tag, self.stock, runner._case_outcome)
        self.seed("fabric-v2")
        self.r["lanes"]["fabric-v2"]["replay"] = {"synthetic": True}
        self.spec = suite.plan("fast", self.stock)
        self.r.update(profile="fast-exact", exact_cases_qualified=True, suite=tag,
                      required_lanes=self.stock["profiles"]["fast-exact"], required_cases=self.stock["required"],
                      allowed_skips=[], manifest_sha256=suite.STOCK["capture-exact.json"],
                      contract_sha256=suite.STOCK["case_contract.py"], runner_sha256=suite.STOCK["runner.py"])

    @patch("fabric_contract.verify", return_value={"synthetic": True})
    def test_exact_stock_fixture(self, qualify):
        self.case_fixture(self.stock["required"])
        self.assertTrue(self.verify()["stock_exact_cases"])
        qualify.assert_called_once()

    @patch("fabric_contract.verify", return_value={"synthetic": True})
    def test_exact_rejects_duplicates_omissions_stale_and_skips(self, _qualify):
        required = self.stock["required"]
        for cases, skips, tag in ((required + required[:1], 0, None), (required[1:], 0, None),
                                  (required, 0, "capture-"+"b"*32), (required, 1, None)):
            with self.subTest(size=len(cases), skips=skips, tag=tag):
                self.case_fixture(cases, skips, tag)
                with self.assertRaises(ValueError):
                    self.verify()

    def test_plan_default_and_stress_roster(self):
        before = set(self.out.iterdir())
        result = subprocess.check_output([sys.executable, "-B", str(suite.HERE / "suite.py")], cwd=self.out)
        self.assertFalse(json.loads(result)["executes"])
        self.assertEqual(set(self.out.iterdir()), before)
        stress = suite.plan("stress", self.stock)
        self.assertEqual(stress["capability"], "execution-gated")
        self.assertEqual(stress["lanes"], [])
        self.assertEqual([item["seed"] for item in stress["roster"]], list(range(0x400000, 0x400014)))



class DecoderArchive(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name).resolve()
        self.name = "rtl-i2c-peer"
        self.launcher = "c"*64
        self.config = suite.stock_plan()["rtl"]["lanes"][self.name]
        (self.path / "sigrok-cli").write_bytes(rtl_contract.TEE.read_bytes())
        self.folder = self.path / "decoder-blobs"
        self.folder.mkdir()
        self.calls = []
        self.sizes = {}
        for i, (source, protocol, annotation) in enumerate(rtl_contract._expected(self.name)):
            row = dict(args=["-i", source, "-I", "vcd", "-P", protocol, "-A", annotation],
                       exit=0, launcher_sha256=self.launcher)
            for role, suffix in (("input", ".vcd"), ("output", ".stdout")):
                raw = f"synthetic {role} {i}".encode()
                sha = suite.digest(raw)
                name = sha+suffix
                row[role+"_sha256"] = sha
                row[role+"_bytes"] = len(raw)
                self.sizes[name] = len(raw)
                (self.folder / name).write_bytes(raw)
            self.calls.append(row)
        self.ledger = self.path / "decoder.jsonl"
        self.row = dict(decoder_calls=4)
        self.refresh()
        self.row["decoder_archive"] = dict(schema="tripwire.decoder-archive.v1", replayed=4, distinct_vcds=4,
            unique_bytes=sum(self.sizes.values()), max_blob_bytes=decoder_tee.MAX_BYTES,
            max_calls=decoder_tee.MAX_CALLS, ledger_sha256=self.row["decoder_sha256"],
            inventory_sha256=suite.digest(json.dumps(self.sizes, sort_keys=True).encode()))

    def refresh(self):
        data = ("\n".join(json.dumps(x) for x in self.calls)+"\n").encode()
        self.ledger.write_bytes(data)
        self.row["decoder_sha256"] = suite.digest(data)

    def verify(self, start=0):
        return suite.verify_decoder(self.path, self.row, self.name, self.config, self.launcher, start)

    def test_complete_archive_no_redecode(self):
        with patch("rtl_contract.decode", side_effect=AssertionError("unexpected decoder invocation")):
            self.verify()

    def test_missing_ledger_and_blob(self):
        orig = self.ledger.read_bytes()
        self.ledger.unlink()
        with self.assertRaises(OSError):
            self.verify()
        self.ledger.write_bytes(orig)
        next(self.folder.iterdir()).unlink()
        with self.assertRaises(ValueError):
            self.verify()

    def test_altered_unexpected_or_unfresh_blob(self):
        blob = next(self.folder.iterdir())
        original = blob.read_bytes()
        blob.write_bytes(b"x"*len(original))
        with self.assertRaises(ValueError):
            self.verify()
        blob.write_bytes(original)
        fake = self.folder / "unexpected"
        fake.touch()
        with self.assertRaises(ValueError):
            self.verify()
        fake.unlink()
        with self.assertRaises(ValueError):
            self.verify(start=10**30)

    def test_retained_observer_drift(self):
        (self.path / "sigrok-cli").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            self.verify()

    def test_cross_lane_tool_and_type_mismatches(self):
        for field, bad in (("replayed", 4.0), ("distinct_vcds", True), ("unique_bytes", 0),
                           ("max_blob_bytes", 0), ("inventory_sha256", "0"*64)):
            with self.subTest(field=field):
                saved = self.row["decoder_archive"][field]
                self.row["decoder_archive"][field] = bad
                with self.assertRaises(ValueError):
                    self.verify()
                self.row["decoder_archive"][field] = saved
        self.row["decoder_calls"] = 4.0
        with self.assertRaises(ValueError):
            self.verify()
        self.row["decoder_calls"] = 4
        self.calls[0]["launcher_sha256"] = "0"*64
        self.refresh()
        with self.assertRaises(ValueError):
            self.verify()

    def test_rehashed_cross_lane_or_duplicate_calls(self):
        first = self.calls[0]
        first["args"][1] = "uart_tx.vcd"
        self.refresh()
        with self.assertRaises(ValueError):
            self.verify()
        self.calls[0] = self.calls[1]
        self.refresh()
        with self.assertRaises(ValueError):
            self.verify()


if __name__ == "__main__":
    unittest.main()
