"""Local contract mutations, not RTL or decoder efficacy evidence."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

import case_contract as contract
import rtl_contract as rtl
import runner


class RtlProfile(unittest.TestCase):
    def setUp(self):
        self.plan = contract.manifest()
        self.spec = self.plan["rtl"]
        self.lanes = self.spec["lanes"]

    def test_scope(self):
        self.assertEqual(self.plan["profiles"]["rtl-exact"],
                         ["generator", "repo-audit", "capture-oracle", "rtl-top", "rtl-i2c-peer"])
        self.assertEqual(set(self.lanes), {"rtl-top", "rtl-i2c-peer"})
        self.assertEqual(self.spec["backend"], "icarus")
        self.assertEqual(self.lanes["rtl-top"]["decodes"], 12)
        self.assertEqual(self.lanes["rtl-i2c-peer"]["decodes"], 4)
        self.assertEqual(rtl.digest(rtl.read(rtl.TEE)), self.spec["decoder_tee_sha256"])

    def test_case_inventory(self):
        source = Path("/fixture/test.py")
        for cfg in self.lanes.values():
            for fault in ("none", "missing", "duplicate", "unknown", "skip", "wrong-class",
                          "wrong-file", "duration", "seed", "extra-suite"):
                with self.subTest(module=cfg["module"], fault=fault):
                    root = ET.Element("testsuites")
                    suite = ET.SubElement(root, "testsuite")
                    seed = "0" if fault == "seed" else self.spec["seed"]
                    ET.SubElement(suite, "property", name="random_seed", value=seed)
                    pairs = list(cfg["expected_ns"].items())[::-1]
                    if fault == "missing":
                        pairs.pop()
                    if fault == "duplicate":
                        pairs[-1] = pairs[0]
                    for name, duration in pairs:
                        case = ET.SubElement(suite, "testcase", name=name, classname=cfg["module"],
                                             file=str(source), sim_time_ns=duration)
                    if fault == "skip":
                        ET.SubElement(case, "skipped")
                    if fault == "unknown":
                        case.set("name", "unknown")
                    if fault == "wrong-class":
                        case.set("classname", "other")
                    if fault == "wrong-file":
                        case.set("file", "other")
                    if fault == "duration":
                        case.set("sim_time_ns", "0.0")
                    if fault == "extra-suite":
                        ET.SubElement(root, "testsuite")
                    args = (ET.tostring(root), self.spec["seed"], cfg, source, runner._counts)
                    if fault == "none":
                        self.assertEqual(len(rtl._cases(*args)), len(pairs))
                    else:
                        with self.assertRaises(ValueError):
                            rtl._cases(*args)

    def test_decoder_inventory(self):
        for name, cfg in self.lanes.items():
            faults = ["none", "missing", "extra", "wrong", "empty", "failed", "digest", "launcher",
                      "bool-exit", "bool-bytes", "infinite", "extra-field", "empty-hash", "repeat"]
            if name == "rtl-top":
                faults += ["split-spi", "split-size", "reused-spi"]
            for fault in faults:
                with self.subTest(name=name, fault=fault):
                    rows = [{"args": ["-i", file, "-I", "vcd", "-P", dec, "-A", annot],
                             "input_sha256": "a"*64, "output_sha256": "b"*64, "exit": 0,
                             "input_bytes": 2, "output_bytes": 1, "launcher_sha256": "c"*64}
                            for file, dec, annot in rtl._expected(name)]
                    for i, row in enumerate(rows):
                        idx = i - 1 if name == "rtl-top" and i in (4, 6, 8) else i
                        row["input_sha256"] = rtl.digest(str(idx).encode())
                    if fault == "bool-exit":
                        rows[-1]["exit"] = False
                    if fault == "bool-bytes":
                        rows[-1]["output_bytes"] = True
                    if fault == "infinite":
                        rows[-1]["input_bytes"] = float("inf")
                    if fault == "extra-field":
                        rows[-1]["unrecognized"] = True
                    if fault == "empty-hash":
                        rows[-1]["output_sha256"] = rtl.digest(b"")
                    if fault == "repeat":
                        rows[-1]["input_sha256"] = rows[-2]["input_sha256"]
                    if fault == "split-spi":
                        rows[4]["input_sha256"] = rtl.digest(b"different")
                    if fault == "split-size":
                        rows[4]["input_bytes"] += 1
                    if fault == "reused-spi":
                        rows[5]["input_sha256"] = rows[6]["input_sha256"] = rows[3]["input_sha256"]
                    if fault == "missing":
                        rows.pop()
                    if fault == "extra":
                        rows.append(rows[-1])
                    if fault == "wrong":
                        rows[-1]["args"][1] = "another.vcd"
                    if fault == "empty":
                        rows[-1]["output_bytes"] = 0
                    if fault == "failed":
                        rows[-1]["exit"] = 1
                    if fault == "digest":
                        rows[-1]["input_sha256"] = "x"
                    if fault == "launcher":
                        rows[-1]["launcher_sha256"] = "0"*64
                    data = ("\n".join(map(json.dumps, rows)) + "\n").encode()
                    if fault == "none":
                        self.assertEqual(rtl._decodes(data, name, cfg, "c"*64), cfg["decodes"])
                    else:
                        with self.assertRaises(ValueError):
                            rtl._decodes(data, name, cfg, "c"*64)

    def test_tee_transparency(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root).resolve()
            real = path / "fake"
            vcd = path / "signal.vcd"
            vcd.write_bytes(b"fixture")
            record = path / "trace"
            env = dict(PATH=os.defpath, TRIPWIRE_REAL_DECODER=str(real), TRIPWIRE_DECODE_LOG=str(record))
            for status in (0, 1):
                real.write_text(f"#!/bin/sh\nprintf checked\nexit {status}\n")
                real.chmod(0o700)
                child = subprocess.run([sys.executable, "-B", str(rtl.TEE), "-i", vcd.name, "-I", "vcd",
                                        "-P", "fixture", "-A", "fixture"], cwd=root, env=env,
                                       capture_output=True, timeout=5)
                self.assertEqual((child.returncode, child.stdout), (status, b"checked"))
                last = json.loads(record.read_bytes().splitlines()[-1])
                self.assertEqual(last["exit"], status)
                self.assertEqual(last["input_sha256"], rtl.digest(b"fixture"))
                self.assertEqual(last["output_sha256"], rtl.digest(b"checked"))

    def fixture(self, failed="", selector=None, profile="rtl-exact"):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            root = Path(tmp).resolve()
            out = root / "out"
            argv = ["runner.py", "--profile", profile, "--repo", str(root/"ref"),
                    "--commit", self.plan["commit"], "--out", str(out)]
            env = {"PATH": os.defpath}
            if selector:
                env[selector] = "yes"
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
            stack.enter_context(mock.patch.object(sys, "argv", argv))
            stack.enter_context(mock.patch.object(runner, "identify", return_value=self.plan["tree"]))
            stack.enter_context(mock.patch.object(contract, "tools", return_value={"sigrok_launcher_sha256": "x"}))
            stack.enter_context(mock.patch.object(contract, "preflight"))
            stack.enter_context(mock.patch.object(runner, "run_lane", side_effect=lambda *a, **kw:
                                                   {"status": "fail" if a[4].stem == failed else "pass"}))
            run = stack.enter_context(mock.patch.object(rtl, "run", side_effect=lambda name, *a:
                                                         {"status": "fail" if name == failed else "pass"}))
            rc = runner.main()
            return rc, run.call_count, json.loads((out/"receipt.json").read_text())

    def test_smoke_gate_and_lane_independence(self):
        for failed in ("generator", "repo-audit", "capture-oracle", "rtl-top", "rtl-i2c-peer"):
            with self.subTest(failed=failed):
                rc, calls, receipt = self.fixture(failed=failed)
                self.assertEqual(rc, 1)
                self.assertFalse(receipt["exact_cases_qualified"])
                self.assertEqual(calls, 2 if failed in self.lanes else 0)
                self.assertEqual(receipt["lanes"]["unit"]["status"], "not-run")

    def test_distinct_verilator_profiles(self):
        for target, idle in (("rtl-i2c-peer", "rtl-top"), ("rtl-top", "rtl-i2c-peer")):
            profile = "rtl-verilator-" + target.split("-")[-1]
            for fault in ("", "capture-oracle", target):
                with self.subTest(profile=profile, failed=fault):
                    rc, count, report = self.fixture(failed=fault, profile=profile)
                    self.assertEqual(rc, int(bool(fault)))
                    self.assertEqual(count, int(fault != "capture-oracle"))
                    self.assertEqual(report["exact_cases_qualified"], not fault)
                    self.assertEqual(report["required_lanes"], [*self.plan["profiles"]["smoke-exact"], target])
                    self.assertEqual(report["lanes"][idle]["status"], "not-run")
                    self.assertEqual(report["rtl_expected"], dict(self.spec, backend="verilator",
                                                                 lanes={target: self.lanes[target]}))
            for key in ("SIM", "EXTRA_ARGS", "MAKEFLAGS", "GATES", "COCOTB_TEST_MODULES"):
                rc, count, report = self.fixture(selector=key, profile=profile)
                self.assertEqual((rc, count, report["status"]), (2, 0, "blocked"))

    def test_verilator_binary_drift_blocks_before_invocation(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root).resolve()
            for name in rtl.VLT_PINS:
                target = folder / name
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(b"wrong binary")
            pins = {name: rtl.digest(b"wrong binary") for name in rtl.VLT_PINS}
            with mock.patch.dict(os.environ, VERILATOR_BIN_DIR=str(folder / "bin")), \
                    mock.patch.object(rtl, "version", return_value=self.spec["cocotb"]), \
                    mock.patch.object(rtl.subprocess, "check_output") as call:
                spec = dict(self.spec, python=sys.version.split()[0], backend="verilator")
                for name in pins:
                    with mock.patch.object(rtl, "VLT_PINS", {**pins, name: "0"*64}):
                        with self.assertRaisesRegex(ValueError, "unsupported Verilator package"):
                            rtl._tools({}, spec)
                call.assert_not_called()

    def test_no_inherited_gate_or_simulator_overrides(self):
        for selector in ("GATES", "NETLIST", "SIM_BUILD", "VERILOG_SOURCES", "TRIPWIRE_SPEC_FILE",
                         "TESTCASE", "MAKEFLAGS", "COCOTB_TEST_FILTER", "TRIPWIRE_SKIP_SIGROK"):
            with self.subTest(selector=selector):
                rc, calls, receipt = self.fixture(selector=selector)
                self.assertEqual((rc, calls, receipt["status"]), (2, 0, "blocked"))


class PrivateDecoderArchive(unittest.TestCase):
    def setUp(self):
        import decoder_tee
        self.tee = decoder_tee
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.record = self.root / "decoder.jsonl"
        self.real = self.root / "fake"
        self.decoder('cat "$2"')
        self.vcd = self.root / "signal.vcd"
        self.blobs = self.root / "decoder-blobs"
        self.env = dict(PATH=os.defpath, TRIPWIRE_REAL_DECODER=str(self.real),
                        TRIPWIRE_DECODE_LOG=str(self.record))

    def decoder(self, body):
        self.real.write_text("#!/bin/sh\n" + body + "\n")
        self.real.chmod(0o700)
        self.launcher = rtl.digest(self.real.read_bytes())

    def invoke(self, raw=b"signal"):
        if raw is not None:
            self.vcd.write_bytes(raw)
        return subprocess.run([sys.executable, "-B", str(rtl.TEE), "-i", self.vcd.name, "-I", "vcd",
                               "-P", "fixture", "-A", "fixture"], cwd=self.root, env=self.env,
                              capture_output=True, timeout=10)

    def reproduce(self):
        return rtl.replay(self.root, self.record.read_bytes(), self.launcher, self.real, self.env)

    def test_overwritten_name_and_identical_dedup(self):
        for raw in (b"one", b"two", b"one"):
            child = self.invoke(raw)
            self.assertEqual((child.returncode, child.stdout), (0, raw))
        self.vcd.write_bytes(b"overwritten")
        stats = self.reproduce()
        self.assertEqual(stats["distinct_vcds"], 2)
        self.assertEqual(stats["replayed"], 3)
        self.assertEqual(stats["unique_bytes"], 12)
        self.assertEqual(stats["ledger_sha256"], rtl.digest(self.record.read_bytes()))
        self.assertEqual(len(list(self.blobs.iterdir())), 4)
        self.assertTrue(all(f.stat().st_mode & 0o777 == 0o400 for f in self.blobs.iterdir()))
        self.assertEqual(self.blobs.stat().st_mode & 0o777, 0o700)

    def test_size_ceiling_both_streams(self):
        self.assertNotEqual(self.invoke(b"x" * (self.tee.MAX_BYTES + 1)).returncode, 0)
        self.assertFalse(self.record.exists())
        self.assertEqual(self.invoke(b"x" * self.tee.MAX_BYTES).returncode, 0)
        self.decoder('head -c 65537 /dev/zero')
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(len(self.record.read_bytes().splitlines()), 1)
        self.assertTrue(all(f.stat().st_size <= self.tee.MAX_BYTES for f in self.blobs.iterdir()))

    def test_call_bound(self):
        self.assertEqual(self.invoke().returncode, 0)
        row = self.record.read_bytes()
        self.record.write_bytes(row * self.tee.MAX_CALLS)
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(self.record.read_bytes(), row * self.tee.MAX_CALLS)

    def test_strict_framing_before_append_and_replay(self):
        self.assertEqual(self.invoke().returncode, 0)
        row = self.record.read_bytes()
        for data in (b"", b"\n", b"{}\n", row[:-1], row + b"\n", row[:-1] + b"\r\n",
                     b" " * 2049 + row, b"x" * 24575, row * (self.tee.MAX_CALLS + 1)):
            with self.subTest(size=len(data)):
                self.record.write_bytes(data)
                self.assertNotEqual(self.invoke(b"new").returncode, 0)
                self.assertEqual(self.record.read_bytes(), data)
                self.assertFalse((self.blobs / (rtl.digest(b"new") + ".vcd")).exists())
                with self.assertRaises(ValueError):
                    self.reproduce()

    def test_record_budget_includes_lf(self):
        self.assertEqual(self.invoke().returncode, 0)
        row = self.record.read_bytes()
        padded = row[:1] + b" " * (self.tee.MAX_RECORD_BYTES - len(row)) + row[1:]
        self.assertEqual(len(self.tee.records(padded)), 1)
        with self.assertRaises(ValueError):
            self.tee.records(padded[:1] + b" " + padded[1:])

    def test_input_drift_and_redirection(self):
        self.decoder('echo changed >> "$2"; echo decoded')
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertFalse(self.record.exists())
        archive = self.root / "old"
        self.blobs.rename(archive)
        self.blobs.symlink_to(archive, target_is_directory=True)
        self.decoder('echo ok')
        self.assertNotEqual(self.invoke(b"fresh").returncode, 0)
        self.assertFalse(self.record.exists())

    def test_replay_rejects_changes(self):
        self.assertEqual(self.invoke().returncode, 0)
        self.assertEqual(self.reproduce()["replayed"], 1)
        extra = self.blobs / "extra"
        extra.write_bytes(b"unrelated")
        with self.assertRaises(ValueError):
            self.reproduce()
        extra.unlink()
        extra = self.root / "redirected"
        for suffix in ("*.vcd", "*.stdout"):
            path = next(self.blobs.glob(suffix))
            path.rename(extra)
            path.symlink_to(extra)
            with self.assertRaises(ValueError):
                self.reproduce()
            path.unlink()
            extra.rename(path)
            saved = path.read_bytes()
            path.chmod(0o600)
            path.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                self.reproduce()
            path.write_bytes(saved)
        self.decoder("echo different")
        with self.assertRaises(ValueError):
            self.reproduce()

    def test_replay_rejects_missing_blob(self):
        self.assertEqual(self.invoke().returncode, 0)
        next(self.blobs.glob("*.vcd")).unlink()
        with self.assertRaises(ValueError):
            self.reproduce()
