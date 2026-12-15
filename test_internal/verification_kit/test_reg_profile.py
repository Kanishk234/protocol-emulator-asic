"""Synthetic exact-unit and gate checks; no external drivers or actual unit execution."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

import case_contract as contract
import runner


class Regression(unittest.TestCase):
    def setUp(self):
        self.plan = contract.manifest()
        self.spec = self.plan["unit"]
        self.enterContext(mock.patch.object(contract, "package_version", self.spec["packages"].get))
        self.enterContext(mock.patch.object(contract.sys, "version", self.spec["python"]))
        self.unit = contract.unit_plan(self.spec)

    def test_required_roster(self):
        self.assertEqual(len(self.unit["required"]), 1265)
        self.assertEqual(self.unit["allowed_skips"], [])
        self.assertTrue(all(x in self.unit["required"] for x in self.plan["required"]))
        self.assertEqual(len(self.spec["excluded_slow"]), 5)
        self.assertEqual(self.plan["profiles"]["reg-exact"],
                         self.plan["profiles"]["fast-exact"] + ["unit"])

    def test_reject_drift(self):
        for key in ("count", "canonical_sha256", "roster_sha256", "python"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                contract.unit_plan(self.spec | {key: "wrong"})

    def test_full_size_mutations(self):
        for mode in ("reordered", "missing", "duplicate", "unknown", "skip"):
            with self.subTest(mode=mode):
                rows = self.unit["required"][::-1]
                if mode == "missing":
                    rows.pop()
                elif mode == "duplicate":
                    rows[-1] = rows[0]
                elif mode == "unknown":
                    rows[-1] = [rows[-1][0], "test_unexpected"]
                doc = ET.Element("testsuites")
                suite = ET.SubElement(doc, "testsuite", name="unit", tests=str(len(rows)),
                                      failures="0", errors="0", skipped=str(int(mode == "skip")))
                for group, name in rows:
                    case = ET.SubElement(suite, "testcase", classname=group, name=name)
                if mode == "skip":
                    ET.SubElement(case, "skipped")
                self.assertEqual(runner._counts(doc)["tests"], len(rows))
                result = contract.grade(doc, "unit", self.unit, runner._case_outcome)
                self.assertEqual(not result["issues"], mode == "reordered")

    def exercise(self, broken):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            cwd = Path(tmp).resolve()
            out = cwd/"out"
            repo = cwd/"ref"
            repo.mkdir()
            launched = []

            def fake(repo, argv, tools, timeout, log, xml, *, env, exact):
                launched.append(log.stem)
                if log.stem == "unit":
                    self.assertEqual(exact[0], self.unit)
                    self.assertNotEqual(exact[1], self.capture_tag)
                    self.assertIn("junit_suite_name=" + exact[1], argv)
                    self.assertIn("not slow", argv)
                    self.assertEqual(argv[argv.index("-n")+1], "6")
                    self.assertEqual(env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"], "1")
                if log.stem == "capture-oracle":
                    self.capture_tag = exact[1]
                return {"status": "fail" if broken == log.stem else "pass"}

            argv = ["runner.py", "--profile", "reg-exact", "--commit", self.plan["commit"],
                    "--repo", str(repo), "--out", str(out)]
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(mock.patch.dict(os.environ, {"PATH": os.defpath}, clear=True))
            stack.enter_context(mock.patch.object(sys, "argv", argv))
            stack.enter_context(mock.patch.object(runner, "identify", return_value=self.plan["tree"]))
            stack.enter_context(mock.patch.object(contract, "tools", return_value={}))
            stack.enter_context(mock.patch.object(contract, "preflight"))
            stack.enter_context(mock.patch.object(runner, "run_lane", side_effect=fake))
            state = "blocked" if broken == "fabric-v2" else "pass"
            stack.enter_context(mock.patch.object(runner, "run_fabric", return_value={"status": state}))
            rc = runner.main()
            receipt = json.loads((out/"receipt.json").read_text())
            return rc, launched, receipt

    def test_gate_before_unit(self):
        for broken in ("generator", "repo-audit", "capture-oracle", "fabric-v2"):
            with self.subTest(broken=broken):
                rc, lanes, result = self.exercise(broken)
                self.assertNotEqual(rc, 0)
                self.assertNotIn("unit", lanes)
                self.assertFalse(result["exact_cases_qualified"])
                self.assertEqual(result["lanes"]["unit"]["status"], "not-run")

    def test_unit_failure_not_overridden(self):
        rc, launched, result = self.exercise("unit")
        self.assertEqual(rc, 1)
        self.assertIn("unit", launched)
        self.assertFalse(result["exact_cases_qualified"])
