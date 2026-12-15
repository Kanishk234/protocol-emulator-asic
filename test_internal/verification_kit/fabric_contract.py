"""Admit only fresh, complete local runs of the existing strict fabric wrapper."""
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET

KIT = Path(__file__).resolve().parent
WRAPPER = KIT / "real_trace/v2/qualify.py"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    require(path.resolve() == path and path.is_file(), "missing or redirected evidence")
    return path.read_bytes()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def obj(data):
    def unique(items):
        require(len(items) == len(dict(items)), "duplicate JSON key")
        return dict(items)
    value = json.loads(data, object_pairs_hook=unique)
    require(isinstance(value, dict), "invalid JSON object")
    return value


def check_kit(spec):
    for name, sha in spec["strict_inputs"].items():
        require(digest(read(WRAPPER.parent / name)) == sha, "changed v2 wrapper or grader")
    for name, sha in spec["inputs"].items():
        require(digest(read(KIT / name)) == sha, "changed fabric input")


def environment(env, repo, output, spec):
    check_kit(spec)
    require(sys.version.split()[0] == spec["python"] and version("cocotb") == spec["cocotb"],
            "unsupported Python or cocotb version for fabric")
    child = env.copy()
    for key, tools in [("ICARUS_BIN_DIR", ("iverilog", "vvp")), ("VERILATOR_BIN_DIR", ("verilator",))]:
        folder = os.environ.get(key, "")
        require(os.path.isabs(folder) and all(shutil.which(tool, path=folder) for tool in tools),
                "missing tools or invalid " + key)
        child[key] = folder
    for path in (repo, output, KIT, sys.executable, child["ICARUS_BIN_DIR"], child["VERILATOR_BIN_DIR"]):
        require(re.fullmatch(r"/[a-zA-Z0-9/._+-]+", str(path)), "use simple absolute paths for Make")
    child["PATH"] += os.pathsep + child["VERILATOR_BIN_DIR"]
    for exe in ("timeout", "make", "g++", "cocotb-config"):
        require(shutil.which(exe, path=child["PATH"]), "missing " + exe)
    require(Path(shutil.which("cocotb-config", path=child["PATH"])).parent == Path(sys.executable).parent,
            "cocotb-config must be alongside Python")
    return child


def _observer(xml, spec, count):
    root = ET.fromstring(xml)
    require(count(root) == dict(tests=1, failures=0, errors=0, skipped=0), "bad observer totals")
    require(root.tag == "testsuites" and len(root) == 1 and root[0].tag == "testsuite",
            "wrong observer suite count")
    case, = root.iter("testcase")
    require([case.get("classname"), case.get("name")] == spec["case"]
            and case.get("sim_time_ns") == spec["sim_time_ns"]
            and case.get("file") == str(KIT / "real_trace/observe_native.py"), "wrong observer case or duration")
    seeds = [p.get("value") for p in root.iter("property") if p.get("name") == "random_seed"]
    require(seeds == [spec["seed"]], "wrong observer seed")


def verify(folder, repo, plan, count):
    """Validate the wrapper's *terminal* result, then bind nested files to this output."""
    spec = plan["fabric"]
    check_kit(spec)
    terminal = read(folder / "receipt.json")
    top = obj(terminal)
    replay = read(folder / "replay/receipt.json")
    prior = obj(replay)
    require(digest(replay) == top["replay_sha256"], "wrong replay digest")
    for key in ("schema", "strict_inputs", "checked", "cases_per_backend",
                "common_samples_sha256", "common_grade_sha256"):
        require(top[key] == spec[key], "wrong terminal field: " + key)
    require(top["tree"] == prior["tree"] == plan["tree"]
            and top["revision"] == prior["revision"] == plan["commit"], "wrong fabric revision")
    require(prior["inputs"] == spec["inputs"] and prior["python"] == spec["python"]
            and prior["cocotb"] == spec["cocotb"], "wrong fabric inputs or runtime")
    require(prior["tools"] == spec["tools"], "wrong simulator tools")
    require(type(top["cases_per_backend"]) is int, "noninteger terminal count")
    require(sorted(prior["lanes"]) == spec["checked"], "incomplete replay")
    checked = {}
    for name in spec["checked"]:
        lane = prior["lanes"][name]
        work = folder / "replay" / name
        files = {"samples.json", "graded.json"}
        if name != "tripsim":
            files.update(("results.xml", "runtime.json", "run.log"))
        require(set(lane["hashes"]) == files, "wrong evidence inventory")
        data = {key: read(work / key) for key in files}
        require({key: digest(raw) for key, raw in data.items()} == lane["hashes"], "changed evidence")
        require(digest(data["samples.json"]) == spec["common_samples_sha256"]
                and digest(data["graded.json"]) == spec["common_grade_sha256"]
                and sorted(obj(data["graded.json"])) == spec["cases"]
                and type(lane["cases"]) is int and lane["cases"] == spec["cases_per_backend"], "incorrect cases or trace hashes")
        checked[name] = {"cases": spec["cases"]}
        if name != "tripsim":
            require(read(work / "exit") == b"0\n", "unsuccessful simulator")
            chan, src = repo / "test_internal/chan", repo / "src"
            sources = [src / key for key in ("trw_chan_prod.v", "trw_chan_port.v", "trw_fabric.v")]
            expected = ["make", "-f", str(chan/"Makefile"), "SIM=" + name, "SRC_DIR=" + str(src),
                        "VERILOG_SOURCES=" + " ".join(map(str, [*sources, chan/"tb_chan.v"])),
                        "COCOTB_TEST_MODULES=observe_native", "COCOTB_RESULTS_FILE=" + str(work/"results.xml"),
                        "SIM_BUILD=" + str(work/"build")]
            require(lane["command"] == expected, "wrong simulator command, checkout or output path")
            runtime = obj(data["runtime.json"])
            require(runtime == lane["runtime"] == spec["runtime"][name], "wrong simulator runtime")
            _observer(data["results.xml"], spec, count)
            checked[name].update(runtime=runtime, observer=spec["case"], seed=spec["seed"],
                                 sim_time_ns=spec["sim_time_ns"], xml_sha256=lane["hashes"]["results.xml"])
    return dict(terminal_sha256=digest(terminal), receipt="fabric/receipt.json", checked=checked,
                tools=prior["tools"], samples_sha256=top["common_samples_sha256"],
                grade_sha256=top["common_grade_sha256"])
