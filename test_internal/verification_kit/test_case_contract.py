"""Exercise the public CLI parser, process boundary and receipts with local fake pytest output."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

import case_contract
import runner

# No reference checkout, decoder or input recordings needed for these controls.
# This child does not import the case manifest or grader.
CHILD = """
import os, sys, time
from pathlib import Path
import xml.etree.ElementTree as ET

path, mode = Path(sys.argv[1]), sys.argv[2]
assert os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
assert "TEST_PRIVATE_MARKER" not in os.environ
assert sys.flags.isolated and not sys.flags.optimize
if mode == "timeout":
    time.sleep(30)
if mode == "absent":
    sys.exit(0)
if mode == "malformed":
    path.write_text("<bad")
    sys.exit(0)
root = ET.Element("testsuites")
tag = sys.argv[-1].split("=", 1)[1]
suite = ET.SubElement(root, "testsuite", name="stale" if mode == "stale" else tag,
                      tests="3", skipped="0", errors="0", failures="0")
cases = ["spi", "uart", "i2c"]
if mode == "missing":
    cases.pop()
elif mode == "empty":
    cases.clear()
elif mode == "duplicate":
    cases[-1] = "spi"
elif mode == "unexpected":
    cases[-1] = "extra"
elif mode == "no-counter":
    del suite.attrib["errors"]
suite.set("tests", str(len(cases)))
for case in cases:
    node = ET.SubElement(suite, "testcase", classname="tools.kernels.tests.test_capture_replay",
                         name=f"test_original_recording_matches_independent_decoder[{case}]")
    if case == "spi":
        if mode in {"skip", "xfail"}:
            ET.SubElement(node, "skipped", type=mode)
            suite.set("skipped", "1")
        elif mode == "fail":
            ET.SubElement(node, "failure")
            suite.set("failures", "1")
        elif mode == "wrong-class":
            node.set("classname", "another.module")
ET.ElementTree(root).write(path)
sys.exit({"empty": 5, "nonzero": 3, "fail": 1}.get(mode, 0))
"""


class ExactCases(unittest.TestCase):
    def invoke(self, mode="pass", pin=None, selector=None, drift=False):
        with tempfile.TemporaryDirectory() as temp, contextlib.ExitStack() as stack:
            root = Path(temp).resolve()
            repo = root / "ref"
            repo.mkdir()
            out = root / "results"
            config = runner.lanes(out)
            config["capture-oracle"] = ([sys.executable, "-c", CHILD, str(out/"capture.xml"), mode],
                                         [], 0.3 if mode == "timeout" else 5, out/"capture.xml")
            env = {"PATH": os.defpath, "TEST_PRIVATE_MARKER": "private"}
            if selector:
                env[selector] = "private"
            plan = case_contract.manifest()
            argv = ["runner.py", "--profile", "capture-exact", "--commit", pin or plan["commit"],
                    "--repo", str(repo), "--out", str(out)]
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
            stack.enter_context(mock.patch.object(sys, "argv", argv))
            stack.enter_context(mock.patch.object(runner, "lanes", return_value=config))
            stack.enter_context(mock.patch.object(runner, "identify", return_value=plan["tree"]))
            stack.enter_context(mock.patch.object(case_contract, "tools", return_value={}))
            tokens = [None, ValueError("changed")] if drift else None
            stack.enter_context(mock.patch.object(case_contract, "preflight", side_effect=tokens))
            rc = runner.main()
            receipt = json.loads((out/"receipt.json").read_text())
            self.assertNotIn("private", json.dumps(receipt))
            self.assertEqual(receipt["exact_cases_qualified"], rc == 0)
            return rc, receipt["lanes"]["capture-oracle"]

    def test_reordered_complete(self):
        rc, lane = self.invoke()
        self.assertEqual(rc, 0)
        self.assertEqual(lane["case_check"]["issues"], [])
        self.assertEqual(lane["junit_counts"]["tests"], 3)

    def test_reject_incomplete_or_wrong_inventory(self):
        for mode, issue in [("missing", "missing case"), ("empty", "missing case"),
                            ("duplicate", "duplicate case"), ("unexpected", "unexpected case"),
                            ("wrong-class", "unexpected case"), ("no-counter", "missing pytest counters"),
                            ("skip", "nonpassing required case"), ("xfail", "nonpassing required case"),
                            ("fail", "nonpassing required case")]:
            with self.subTest(mode=mode):
                rc, lane = self.invoke(mode)
                self.assertEqual(rc, 1)
                self.assertIn(issue, lane["case_check"]["issues"])

    def test_nonzero_never_accepted(self):
        rc, lane = self.invoke("nonzero")
        self.assertEqual((rc, lane["exit_code"]), (1, 3))
        self.assertEqual(lane["case_check"]["issues"], [])

    def test_reject_missing_corrupt_stale_and_timeout(self):
        for mode in ["absent", "malformed", "stale", "timeout"]:
            with self.subTest(mode=mode):
                rc, lane = self.invoke(mode)
                self.assertEqual(rc, 1)
                self.assertEqual(lane["status"], "timeout" if mode == "timeout" else "fail")

    def test_wrong_pin_or_profile_selection_override(self):
        self.assertEqual(self.invoke(pin="0"*40), (2, {"status": "not-run"}))
        for name in ("MAKEFLAGS", "MAKEOVERRIDES", "TESTCASE", "COCOTB_TESTCASE",
                     "COCOTB_TEST_FILTER", "COCOTB_TEST_MODULES", "TRIPWIRE_SKIP_SIGROK",
                     "COCOTB_RESOLVE_X", "PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH",
                     "PYTHONOPTIMIZE", "GIT_INDEX_FILE", "GIT_CONFIG_COUNT"):
            with self.subTest(name=name):
                self.assertEqual(self.invoke(selector=name), (2, {"status": "not-run"}))

    def test_postflight_drift_blocks_even_with_green_xml(self):
        rc, lane = self.invoke(drift=True)
        self.assertEqual((rc, lane["status"]), (2, "pass"))

    def test_manifest_drift(self):
        with mock.patch.object(case_contract, "MANIFEST_SHA256", "0"*64):
            with self.assertRaisesRegex(ValueError, "manifest digest"):
                case_contract.manifest()


if __name__ == "__main__":
    unittest.main()
