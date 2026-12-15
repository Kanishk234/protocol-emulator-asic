"""Model-free denial controls for Stage 3 archived receipt mapping."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree as ET

import coverage_matrix as m


class MatrixTests(unittest.TestCase):
    def setUp(self):
        self.ledger = [dict(id=n, pad_trace=n+".json", uart_input=u, spi_input=s, host_tokens=t,
                            uart_not_delivered=lost, uart_overrun=o, overlap_clocks=192, negative_controls=3)
                       for n,u,s,t,lost,o in copy.deepcopy(m.MIX)]

    def test_missing_not_green(self):
        report = m.evaluate({})
        self.assertEqual(report["scoped_claim_rows"], {"verified": 0, "total": 14, "chip_coverage_percent": None})
        self.assertEqual(report["status"], "unverified")
        self.assertEqual({r["status"] for r in report["matrix"] if r["denominator"]}, {"unverified"})

    def test_denominator_does_not_count_secondary_or_excluded(self):
        report = m.evaluate({})
        self.assertEqual(len({r["id"] for r in report["matrix"]}), len(report["matrix"]))
        self.assertTrue(all(not r["denominator"] for r in report["matrix"]
                            if r["id"].startswith(("CTRL-", "SYS-", "NATIVE-", "PHYS"))))

    def test_mixed_positive_and_loss_order_payload_controls(self):
        m.mixed(self.ledger)
        for change in (
                lambda l: l[1]["host_tokens"].reverse(),
                lambda l: l[1]["host_tokens"][0].__setitem__(1, 96),
                lambda l: l[1]["host_tokens"][2].__setitem__(0, 0),
                lambda l: l[1]["uart_not_delivered"].pop(),
                lambda l: l[1].__setitem__("uart_overrun", True),
                lambda l: l[2].__setitem__("overlap_clocks", 191),
                lambda l: l.append(l[0])):
            variant = copy.deepcopy(self.ledger)
            change(variant)
            with self.assertRaises(ValueError):
                m.mixed(variant)

    def test_i2c_logged_control_not_a_waveform(self):
        marker = m.I2C_MARKERS[0]
        m.markers(marker, m.I2C_MARKERS)
        for mutation in (
                marker.replace("active_address_ACK", "idle"),
                marker.replace("old_address=NACK", "old_address=ACK"),
                marker.replace("new_address=ACK", "new_address=NACK"),
                marker.replace("A6,5B", "A6,DE"), marker+marker, ""):
            with self.assertRaises(ValueError):
                m.markers(mutation, m.I2C_MARKERS)

    def test_sram_logged_pending_negative_and_store_count(self):
        log = "\n".join(m.SRAM_MARKERS)
        m.markers(log, m.SRAM_MARKERS)
        for mutation in (
                log.replace("status empty", "status pending"),
                log.replace("alone rejected", "alone accepted"),
                log.replace("exact_lane_stores=3", "exact_lane_stores=2"),
                "\n".join(reversed(m.SRAM_MARKERS)), log+m.SRAM_MARKERS[0]):
            with self.assertRaises(ValueError):
                m.markers(mutation, m.SRAM_MARKERS)

    def test_junit_cases_seed_source_duplicates_and_error(self):
        x = ET.Element("testsuites")
        suite = ET.SubElement(x, "testsuite")
        seed = ET.SubElement(suite, "property", name="random_seed", value="4194304")
        case = ET.SubElement(suite, "testcase", classname="dut", name="named", file="/bin/test.py")
        cases = [("dut", "named")]
        def score():
            return m.junit(ET.tostring(x), cases, "4194304", "/bin/test.py")
        score()
        seed.set("value", "4194305")
        with self.assertRaises(ValueError):
            score()
        seed.set("value", "4194304")
        suite.append(copy.deepcopy(case))
        with self.assertRaises(ValueError):
            score()
        suite.remove(suite[-1])
        case.set("file", "/stale/test.py")
        with self.assertRaises(ValueError):
            score()
        case.set("file", "/bin/test.py")
        ET.SubElement(case, "error")
        with self.assertRaises(ValueError):
            score()

    def test_nonzero_not_bool_alias(self):
        self.assertTrue(m.zero(0))
        for bad in (False, True, 1, 0.0, "0", None):
            self.assertFalse(m.zero(bad))

    def test_duplicate_key_and_digest_rejected(self):
        with self.assertRaises(ValueError):
            m.load(b'{"case": 1, "case": 1}')
        with self.assertRaises(ValueError):
            m.matched(b"alternate", m.sha(b"known"), "scope")
        with self.assertRaises(ValueError):
            m.eq(6.0, 6, "fabric mapper count")
        with self.assertRaises(ValueError):
            m.eq(["block-3"]*6, m.FABRIC, "duplicates or cross-scope alias")

    def test_nested_artifact_symlink_dotpath_and_missing_never_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            launch = root/"good.json"
            launch.write_text(json.dumps({"status": "pass"}))
            (root/"fake.json").symlink_to(launch)
            for unsafe in ("fake.json", "../good.json", "./good.json", "/etc/passwd"):
                with self.assertRaises(ValueError):
                    m.read(root, unsafe)
            with self.assertRaises(FileNotFoundError):
                m.read(root, "not-here.json")
            self.assertEqual(m.evaluate({"gaps": root})["status"], "unverified")

    def test_stock_attempt_swap_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"TERMINAL.sha").write_text(m.PINS["smoke"][1]+"  SHA256SUMS\n")
            result = m.evaluate({"fast": root})
            self.assertNotEqual(result["archive_status"]["fast"]["state"], "verified-retained")
            self.assertEqual(result["scoped_claim_rows"]["verified"], 0)
