import io
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest

from runner import identify, junit, run_lane

class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name).resolve()
        self.repo = self.out / "repo"
        self.repo.mkdir()
        # Only the disposable synthetic fixture receives a commit. Never
        # inherit Git redirection, user signing settings or template hooks.
        self.git("init", "--template=", "-q")
        (self.repo / "tracked").write_text("a")
        self.git("add","tracked")
        self.git("-c", "user.name=Synthetic test fixture", "-c",
                 "user.email=fixture@example.invalid", "commit", "-qm", "Synthetic input")
        self.commit = self.git("rev-parse","HEAD").strip()

    def git(self, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_CEILING_DIRECTORIES=str(self.out))
        return sp.check_output(["git", "-C", str(self.repo), *args], text=True, env=env)

    def lane(self, cmd, *, xml=False, tools=(), seconds=2):
        result = self.out / "results.xml" if xml else None
        return run_lane(self.repo, [sys.executable, "-c", cmd], tools, seconds, self.out/"test.log", result)

    def test_sha_and_drift(self):
        self.assertEqual(identify(self.repo,self.commit), self.git("rev-parse","HEAD^{tree}").strip())
        for mutation in (lambda: None, lambda:(self.repo/"tracked").write_text("b"),
                         lambda:self.git("add","tracked")):
            mutation()
            with self.assertRaises(ValueError):
                identify(self.repo,"f"*40 if (self.repo/"tracked").read_text()=="a" else self.commit)

    def test_success(self):
        self.assertEqual(self.lane("print('hello')")["status"],"pass")
        self.assertEqual((self.out/"test.log").read_text(),"hello\n")

    def test_nonzero(self):
        r = self.lane("raise SystemExit(7)")
        self.assertEqual((r["status"],r["exit_code"]),("fail",7))

    def test_missing_tool(self):
        r = self.lane("raise SystemExit(9)", tools=["fake-trw-tool-abcdef"])
        self.assertEqual((r["status"],r["exit_code"]),("blocked",None))

    def test_timeout(self):
        r = self.lane("import time;time.sleep(10)",seconds=0.08)
        self.assertEqual((r["status"],r["exit_code"]),("timeout",-9))

    def test_xml_missing(self):
        self.assertEqual(self.lane("pass",xml=True)["status"],"fail")

    def write_xml(self, content):
        path = self.out/"results.xml"
        return self.lane(f"from pathlib import Path; Path({str(path)!r}).write_text({content!r})",xml=True)

    def test_xml_pass(self):
        r = self.write_xml('<testsuites><testsuite><testcase name="a"/></testsuite></testsuites>')
        self.assertEqual(r["status"],"pass")
        self.assertEqual(r["junit_counts"]["tests"],1)
        self.assertEqual(len(r["junit_sha256"]),64)

    def test_xml_false_pass_regression(self):
        r = self.write_xml('<testsuite tests="2" skipped="1">'
                           '<testcase name="a" status="skipped"/></testsuite>')
        self.assertEqual((r["exit_code"], r["status"]), (0, "fail"))
        self.assertNotIn("junit_counts", r)

    def test_xml_status_only_failure(self):
        r = self.write_xml('<testsuite><testcase name="a" status="failed"/></testsuite>')
        self.assertEqual((r["exit_code"], r["status"]), (0, "fail"))
        self.assertEqual(r["junit_counts"], dict(tests=1, failures=1, errors=0, skipped=0))

    def test_xml_error(self):
        r = self.write_xml('<testsuite><testcase><error/></testcase></testsuite>')
        self.assertEqual(r["status"],"fail")
        self.assertEqual(r["junit_counts"]["errors"],1)

    def test_xml_all_skipped(self):
        self.assertEqual(self.write_xml('<testsuite><testcase><skipped/></testcase></testsuite>')["status"],"fail")

    def test_cli_blocked_writes_receipt(self):
        dest = self.out/"fresh"
        cmd = [sys.executable, str(Path(__file__).parent/"runner.py"), "--repo", str(self.repo),
               "--commit", "f"*40, "--out", str(dest), "--lane", "generator"]
        self.assertEqual(sp.run(cmd).returncode,2)
        r = json.loads((dest/"receipt.json").read_text())
        self.assertEqual(r["status"],"blocked")
        self.assertTrue(all(x["status"] == "not-run" for x in r["lanes"].values()))


class JUnitTest(unittest.TestCase):
    def reject(self, *documents):
        for doc in documents:
            with self.subTest(doc=doc), self.assertRaises(ValueError):
                junit(io.StringIO(doc))

    def test_grouped_realistic_mixed(self):
        doc = """<testsuites tests="4" skipped="3">
          <testsuite name="pytest" tests="1" errors="0" skipped="1" failures="0">
            <testcase name="not-selected"><skipped type="pytest.skip" message="skip"/></testcase>
          </testsuite>
          <testsuite name="all" package="all">
            <property name="random_seed" value="123"/>
            <testcase name="uart"><skipped/></testcase>
            <testcase name="spi" classname="test" file="test.py" lineno="16"
                      time="2.0" sim_time_ns="470" ratio_time="235"/>
            <testcase name="i2c"><skipped/></testcase>
          </testsuite>
        </testsuites>"""
        self.assertEqual(junit(io.StringIO(doc)), dict(tests=4, failures=0, errors=0, skipped=3))

    def test_matching_status_not_double_counted(self):
        doc = """<testsuite tests="5" errors="1" failures="1" skipped="2">
          <testcase name="a" status="passed"><system-out>ok</system-out></testcase>
          <testcase name="b" status="skipped"/>
          <testcase name="c" status="SKIPPED"><skipped/></testcase>
          <testcase name="d" status="failed"><failure message="m">trace</failure></testcase>
          <testcase name="e" status="error"><error/></testcase>
        </testsuite>"""
        self.assertEqual(junit(io.StringIO(doc)), dict(tests=5, failures=1, errors=1, skipped=2))

    def test_counter_mismatch_and_malformed(self):
        for attr in ('tests="2"', 'skipped="1"', 'errors="1"', 'failures="1"',
                     'tests="+1"', 'tests=" 1"', 'skipped="-0"', 'errors="0.0"',
                     'failures=""', 'skipped="0_0"', 'disabled="1"'):
            body = '<testcase name="a"/>'
            self.reject(f'<testsuite {attr}>{body}</testsuite>',
                        f'<testsuites {attr}><testsuite>{body}</testsuite></testsuites>')
        self.reject('<testsuites tests="2" skipped="1">'
                    '<testsuite skipped="1"><testcase name="a"/></testsuite>'
                    '<testsuite skipped="0"><testcase name="b"><skipped/></testcase></testsuite>'
                    '</testsuites>')

    def test_empty_and_unexecuted(self):
        self.reject('<testsuite/>', '<testsuites/>', '<testsuite><testcase/></testsuite>',
                    '<testsuite><testcase name="a" status="skipped"/></testsuite>',
                    '<testsuite><testcase name="b"><skipped/></testcase></testsuite>')

    def test_ambiguous_or_unknown_result_alongside_pass(self):
        for payload in ('status="pass"><skipped/>', 'status="passed"><failure/>',
                        'status="error"><skipped/>', 'status="skipped"><error/>',
                        'status="notrun">', 'status="">', 'status="pending">',
                        'result="failed">', '><skipped/><skipped/>', '><skipped/><failure/>',
                        '><error/><failure/>', '><failed/>', '><rerunFailure/>',
                        '>failed', '><system-out/>failed', '><system-out><error/></system-out>',
                        '><properties><failure/></properties>', '><skipped><error/></skipped>'):
            self.reject(f'<testsuite><testcase name="a"/><testcase name="b" {payload}'
                        '</testcase></testsuite>')

    def test_wrong_hierarchy(self):
        case = '<testcase name="a"/>'
        self.reject(f'<notjunit>{case}</notjunit>', f'<testsuites>{case}</testsuites>',
                    f'<testsuite><testsuite>{case}</testsuite></testsuite>',
                    f'<testsuite><testcase name="b">{case}</testcase></testsuite>',
                    f'<testsuite>{case}<skipped/></testsuite>',
                    f'<testsuite>{case}<unknown/></testsuite>',
                    f'<testsuite status="failed">{case}</testsuite>')

    @unittest.skipUnless(os.getenv("TRIPWIRE_RETAINED"), "requires retained XML")
    def test_retained_xml(self):
        root = Path(os.environ["TRIPWIRE_RETAINED"])
        for path, expected in (
            ("unit-pass.xml", (1265, 0, 0, 0)),
            ("helper-one-failure.xml", (694, 1, 0, 0)),
            ("decoder-unavailable.xml", (1265, 82, 0, 0)),
            ("decoder-partial.xml", (1265, 18, 0, 0)),
            ("capture.xml", (3, 0, 0, 0)),
            ("lockstep.xml", (1, 0, 0, 0)),
        ):
            with self.subTest(path=path):
                self.assertEqual(junit(root/path),
                                 dict(zip(("tests", "failures", "errors", "skipped"), expected)))


if __name__ == "__main__":
    unittest.main()
