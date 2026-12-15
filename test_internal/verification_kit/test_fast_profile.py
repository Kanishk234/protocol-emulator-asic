"""Synthetic wrapper receipt controls only; no simulator or project clone."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import case_contract
import fabric_contract as fabric
import runner


class FabricReceipt(unittest.TestCase):
    def fixture(self, folder, mode):
        # Small synthetic samples plus their own private pins, not a DUT result.
        plan = case_contract.manifest()
        spec = plan["fabric"]
        data = {"samples.json": b"{}", "graded.json": json.dumps(dict.fromkeys(spec["cases"])).encode()}
        spec.update(common_samples_sha256=fabric.digest(data["samples.json"]),
                    common_grade_sha256=fabric.digest(data["graded.json"]))
        terminal = {k: spec[k] for k in ("schema", "strict_inputs", "checked", "cases_per_backend",
                                          "common_samples_sha256", "common_grade_sha256")}
        terminal.update(revision=plan["commit"], tree=plan["tree"])
        prior = {k: spec[k] for k in ("python", "cocotb", "inputs", "tools")}
        prior.update(revision=plan["commit"], tree=plan["tree"], lanes={})
        for name in spec["checked"]:
            work = folder / "replay" / name
            work.mkdir(parents=True)
            files = data.copy()
            lane = prior["lanes"][name] = {"cases": 6}
            if name != "tripsim":
                runtime = dict(spec["runtime"][name])
                chan, src = folder.parent/"test_internal/chan", folder.parent/"src"
                lane["command"] = ["make", "-f", str(chan/"Makefile"), "SIM=" + name, "SRC_DIR=" + str(src),
                                   f"VERILOG_SOURCES={src}/trw_chan_prod.v {src}/trw_chan_port.v "
                                   f"{src}/trw_fabric.v {chan}/tb_chan.v", "COCOTB_TEST_MODULES=observe_native",
                                   "COCOTB_RESULTS_FILE=" + str(work / "results.xml"),
                                   "SIM_BUILD=" + str(work / "build")]
                xml = ('<testsuites><testsuite><property name="random_seed" value="4194304"/>'
                       '<testcase classname="observe_native" name="observe_drained_routes" '
                       f'file="{fabric.KIT}/real_trace/observe_native.py" sim_time_ns="1660.0"/>'
                       '</testsuite></testsuites>')
                if name == "icarus":
                    if mode == "seed":
                        xml = xml.replace("4194304", "1")
                    if mode == "duration":
                        xml = xml.replace("1660.0", "0.0")
                    if mode == "wrong-case":
                        xml = xml.replace("observe_drained_routes", "anonymous")
                    if mode == "extra-suite":
                        xml = xml.replace("</testsuites>", "<testsuite/></testsuites>")
                    if mode == "foreign-source":
                        lane["command"][4] = "SRC_DIR=/another/repository/src"
                    if mode == "foreign-output":
                        lane["command"].pop()
                    if mode == "duplicate-sim":
                        lane["command"].append("SIM=verilator")
                    if mode == "runtime":
                        runtime["simulator"] = "not Icarus Verilog"
                lane["runtime"] = runtime
                files.update({"results.xml": xml.encode(), "runtime.json": json.dumps(runtime).encode(),
                              "run.log": b"test"})
                (work/"exit").write_bytes(b"1\n" if mode == "exit" else b"0\n")
            lane["hashes"] = {n: fabric.digest(raw) for n, raw in files.items()}
            for file, raw in files.items():
                (work / file).write_bytes(raw)
        if mode == "bad-revision":
            terminal["revision"] = "0"*40
        if mode == "count":
            terminal["cases_per_backend"] = 6.0
        if mode == "backend":
            prior["lanes"].pop("tripsim")
        if mode == "tools":
            prior["tools"] = {}
        if mode == "changed":
            (folder/"replay/icarus/samples.json").write_bytes(b"changed")
        replay = json.dumps(prior).encode()
        (folder/"replay/receipt.json").write_bytes(replay)
        terminal["replay_sha256"] = fabric.digest(replay)
        if mode == "nested-digest":
            terminal["replay_sha256"] = "f"*64
        if mode != "no-terminal":
            (folder/"receipt.json").write_text(json.dumps(terminal))
        return plan

    def check(self, mode):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve() / "fabric"
            plan = self.fixture(folder, mode)
            with patch.object(fabric, "environment", return_value={}), \
                    patch.object(runner, "run_lane", return_value={"status": "pass", "exit_code": 0}):
                return runner.run_fabric(folder.parent, folder.parent, {}, plan)

    def test_complete(self):
        result = self.check("clean")
        self.assertEqual(result["status"], "pass")
        self.assertEqual(set(result["replay"]["checked"]), {"tripsim", "icarus", "verilator"})

    def test_invalid_evidence_after_successful_command(self):
        for mode in ("seed", "duration", "wrong-case", "extra-suite", "foreign-output", "duplicate-sim",
                     "runtime", "foreign-source", "exit", "no-terminal", "bad-revision", "count", "backend",
                     "tools", "changed", "nested-digest"):
            with self.subTest(mode=mode):
                self.assertEqual(self.check(mode)["status"], "fail")

    def test_reject_duplicate_json_keys(self):
        with self.assertRaises(ValueError):
            fabric.obj(b'{"a":1,"a":2}')

    def test_upstream_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            path = out/"fabric/replay/icarus"
            path.mkdir(parents=True)
            (path/"exit").write_text("124\n")
            with patch.object(fabric, "environment", return_value={}), \
                    patch.object(runner, "run_lane", return_value={"status": "fail", "exit_code": 1}):
                lane = runner.run_fabric(out, out, {}, case_contract.manifest())
                self.assertEqual(lane["status"], "timeout")
