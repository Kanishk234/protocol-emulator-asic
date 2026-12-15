"""Model-free tests, deliberately outside stock test discovery."""
import tempfile
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET
import digital_gaps as gaps


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = Path(self.tmp.name)/"test_digital_mixed.py"
        self.output = self.source.with_suffix(".xml")
        self.module, _, self.cases, _ = gaps.ROWS["mixed"]
        self.xml = ET.Element("testsuites")
        self.suite = ET.SubElement(self.xml, "testsuite")
        self.seed = ET.SubElement(self.suite, "property", name="random_seed", value="4194304")
        self.case = ET.SubElement(self.suite, "testcase", name=self.cases[0][0], classname=self.module,
                                  file=str(self.source), sim_time_ns=self.cases[0][1])

    def score(self):
        ET.ElementTree(self.xml).write(self.output)
        return gaps.score(self.output, self.module, self.source, self.cases)[0]

    def test_exact(self):
        self.assertEqual(self.score(), "pass")

    def test_duplicate(self):
        self.suite.append(self.case)
        with self.assertRaises(ValueError):
            self.score()

    def test_missing(self):
        self.suite.remove(self.case)
        with self.assertRaises(ValueError):
            self.score()

    def test_cross_or_stale(self):
        self.case.set("file", "/different/run/test_digital_mixed.py")
        with self.assertRaises(ValueError):
            self.score()

    def test_seed(self):
        self.seed.set("value", "4194305")
        with self.assertRaises(ValueError):
            self.score()

    def test_wrong_duration(self):
        self.case.set("sim_time_ns", "918500.0")
        with self.assertRaises(ValueError):
            self.score()

    def test_skip_rejected(self):
        ET.SubElement(self.case, "skipped")
        with self.assertRaises(ValueError):
            self.score()

    def test_failure_not_green(self):
        ET.SubElement(self.case, "failure")
        self.assertEqual(self.score(), "fail")

    def test_refuses_symlink(self):
        real = self.output.with_suffix(".real")
        real.write_bytes(ET.tostring(self.xml))
        self.output.symlink_to(real)
        with self.assertRaises(ValueError):
            gaps.score(self.output, self.module, self.source, self.cases)
