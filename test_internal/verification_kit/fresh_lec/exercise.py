"""Offline controls. No CAD tools. Temporary process controls require executable scratch."""
from pathlib import Path
import json
import os
import runpy
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
lec = runpy.run_path(str(HERE / "replay.py"))
spec = json.loads(lec["pinned"](HERE / "recipes.json", lec["RECIPES"]))


class FrozenReplay(unittest.TestCase):
    def test_inventory(self):
        from collections import Counter
        jobs = Counter()
        for key, case in spec["cases"].items():
            roster = lec["roster"](key)
            self.assertEqual(set(roster), set(case["build"]) | set(case["sat"]))
            self.assertEqual(len(roster), len(set(roster)))
            for job in roster:
                script = "\n".join(case["files"][job + ".ys"])
                if job in case["sat"]:
                    self.assertEqual(script.count("sat -timeout "), 1)
                    self.assertIn("-timeout 8 " if key == "sync" else "-timeout 20 ", script)
                    self.assertEqual("-verify" in script, job in lec["SOLVED"])
                    self.assertEqual("-falsify" in script, job in lec["NEGATIVE"])
                group, = [k for k in ("BUILD", "SOLVED", "NEGATIVE", "WITNESS") if job in lec[k]]
                jobs[group] += 1
        self.assertEqual(jobs, {"BUILD": 14, "SOLVED": 18, "NEGATIVE": 12, "WITNESS": 6})

    def test_inputs(self):
        for name, digest in spec["source"].items():
            src = lec["ROOT"] / "src" / name
            self.assertTrue(lec["pinned"](src, digest))
            with self.assertRaises(ValueError):
                lec["pinned"](src, "0" * 64)
        with patch("subprocess.Popen", side_effect=AssertionError("unexpected spawn")):
            with self.assertRaises((ValueError, OSError)):
                lec["preflight"](HERE, HERE / "recipes.json")
            for path in [Path("."), HERE, Path("/tmp/a;false")]:
                with self.assertRaises((ValueError, OSError)):
                    lec["replay"](path, spec, {}, {})

    def test_lifecycle(self):
        # A child that sleeps long enough to outlive every test deadline.
        # Scope by the unique session we launched, not a process name.
        for case, tail, expected in [
            ("no_child", "exit 0", None),
            ("no_child_failure", "exit 23", None),
            ("leader_success", "exit 0", ValueError),
            ("leader_failure", "exit 23", None),
            ("timeout", "wait", subprocess.TimeoutExpired),
        ]:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                tool = root / "probe"
                helper = not case.startswith("no_child")
                tool.write_text("#!/bin/sh\necho $$ > leader\n" +
                                ("/bin/sleep 12 &\necho $! > child\n" if helper else "") +
                                tail + "\n")
                tool.chmod(0o500)
                start = time.monotonic()
                end = start + (0.6 if case == "timeout" else 3)
                if expected:
                    with self.assertRaises(expected):
                        lec["execute"](root, tool, "probe", end)
                else:
                    rc, _, _ = lec["execute"](root, tool, "probe", end)
                    self.assertEqual(rc, 23 if tail == "exit 23" else 0)
                self.assertLess(time.monotonic() - start, 3)
                self.assertEqual(int((root / "probe.adopted").read_text()), int(helper))
                self.assertEqual(int((root / "probe.exit").read_text()),
                                 -9 if case == "timeout" else 23 if tail == "exit 23" else 0)
                for name in (["leader", "child"] if helper else ["leader"]):
                    pid = int((root / name).read_text())
                    self.assertFalse(Path(f"/proc/{pid}").exists())
                    with self.assertRaises(ChildProcessError):
                        os.waitpid(pid, os.WNOHANG)
                with self.assertRaises(ProcessLookupError):
                    os.getpgid(int((root / "leader").read_text()))

    def test_terminal(self):
        # Parser fixture alone; not eligible to replace any reviewed query.
        body = (b"No constraints for initial state found.\n"
                b"SAT proof finished - no model found: SUCCESS!\n")
        footer = ("End of script. Logfile hash: 0\n" + lec["VERSION"] + "\nTime spent: 0\n").encode()
        recipe = {"sat": {"same": lec["sha"](body)}}

        def check(rc, log):
            return lec["grade"](HERE, "sync", recipe, "same", rc, log)

        self.assertEqual(check(0, body + footer), "proved")
        with self.assertRaises(ValueError):
            check(124, body + footer)
        for log in [body, body + footer[:-1], body + body + footer,
                    body + b"Warning: unexpected\n" + footer, body + footer + footer,
                    body.replace(b"SUCCESS!", b"FAIL!") + footer,
                    body + b"altered witness\n" + footer, body + footer + b"extra\n"]:
            with self.assertRaises(ValueError):
                check(0, log)
        with self.assertRaises(ValueError):
            lec["grade"](HERE, "sync", spec["cases"]["sync"], "same", 0, body + footer)

    def test_untrusted_graph(self):
        with self.assertRaises((OSError, ValueError)):
            lec["grade"](HERE, "sync", spec["cases"]["sync"], "synth", 0,
                         ("End of script. Logfile hash: 0\n" + lec["VERSION"] +
                          "\nTime spent: 0\n").encode())


if __name__ == "__main__":
    unittest.main()
