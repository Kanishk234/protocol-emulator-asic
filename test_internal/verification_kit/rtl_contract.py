"""Bounded RTL-only controls. Never run Make inside the pinned design checkout."""
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from fabric_contract import digest, read, require
from decoder_tee import MAX_BYTES, MAX_CALLS, MAX_RECORD_BYTES, bounded, decode, records

TEE = Path(__file__).resolve().with_name("decoder_tee.py")
ROOTS = ("src", "spec", "tools", "programs", "macro", "test", "test_internal/chip",
         "test_internal/i2c_peer", "test_internal/vendor/verilog_i2c")


def _sources(repo, pin, work, create):
    # Copy only tracked blobs, never old Make outputs, wrappers, VCDs or bytecode.
    tree = subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(repo), "ls-tree", "-rz", pin, "--", *ROOTS],
        timeout=20)
    entries = tree.rstrip(b"\0").split(b"\0")
    for row in entries:
        meta, rel = row.decode().split("\t", 1)
        mode, kind, oid = meta.split()
        require(mode in ("100644", "100755") and kind == "blob", "unexpected source type")
        path = work / rel
        data = read((repo if create else work) / rel)
        header = f"blob {len(data)}\0".encode()
        require(hashlib.sha1(header + data).hexdigest() == oid, "tracked input drift")
        if create:
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as stream:
                stream.write(data)
            if mode == "100755":
                path.chmod(0o700)
    return {"tracked_files": len(entries), "git_inventory_sha256": digest(tree)}


VERILATOR = "Verilator 5.049 devel rev v5.048-343-g276f2f344 (mod)"
VLT_PINS = {
    "bin/verilator": "fb2cc573b1055cf096c90e1efc9966fe56bdb4b265c83590cf2a49f7a0defcdf",
    "bin/verilator_bin": "19a51f6d07a51570f3b1138e523c50990e9505fb23377150ee567bbdff1ce4a6",
    "libexec/verilator_bin": "a7c5aab09a6ae38808814f3f6dbd4f2488ccea48fc1dcc35e274095f7e836454",
}


def _verilator_tools(child, spec):
    directory = os.environ.get("VERILATOR_BIN_DIR", "")
    require(re.fullmatch(r"/[a-zA-Z0-9/._+-]+", directory) and Path(directory).name == "bin",
            "set absolute VERILATOR_BIN_DIR ending in bin")
    require(sys.version.split()[0] == spec["python"] and version("cocotb") == spec["cocotb"],
            "unexpected RTL runtime")
    install = Path(directory).parent
    for name, pin in VLT_PINS.items():
        require(digest(read(install / name)) == pin, "unsupported Verilator package: " + name)
    child.update(VERILATOR_BIN_DIR=directory, COCOTB_RANDOM_SEED=spec["seed"])
    tools = {}
    for name in ("verilator", "make", "g++", "cocotb-config"):
        path = shutil.which(name, path=directory if name == "verilator" else child["PATH"])
        require(path, "missing " + name)
        if name == "cocotb-config":
            require(Path(path).parent == Path(sys.executable).parent, "wrong cocotb-config")
        raw = subprocess.check_output([path, "--version"], text=True, env=child,
                                      stderr=subprocess.STDOUT, timeout=10)
        require(raw.splitlines() and raw.splitlines()[0], "no version: " + name)
        tools[name] = {"version": raw.splitlines()[0], "sha256": digest(Path(path).read_bytes())}
    require(tools["make"]["version"].startswith("GNU Make ")
            and tools["verilator"]["version"] == VERILATOR
            and tools["cocotb-config"]["version"] == spec["cocotb"], "unsupported simulator tools")
    tools["verilator"]["package"] = VLT_PINS
    return tools


def _tools(child, spec):
    if spec.get("backend") == "verilator":
        return _verilator_tools(child, spec)
    directory = os.environ.get("ICARUS_BIN_DIR", "")
    require(re.fullmatch(r"/[a-zA-Z0-9/._+-]+", directory), "set absolute ICARUS_BIN_DIR")
    require(sys.version.split()[0] == spec["python"] and version("cocotb") == spec["cocotb"],
            "unexpected RTL runtime")
    child.update(ICARUS_BIN_DIR=directory, COCOTB_RANDOM_SEED=spec["seed"])
    tools = {}
    for name, flag, prefix in (("iverilog", "-V", "Icarus Verilog version 12.0 (stable)"),
                               ("vvp", "-V", "Icarus Verilog runtime version 12.0 (stable)"),
                               ("make", "--version", "GNU Make "),
                               ("cocotb-config", "--version", spec["cocotb"])):
        path = shutil.which(name, path=directory if name in ("iverilog", "vvp") else child["PATH"])
        require(path, "missing " + name)
        if name == "cocotb-config":
            require(Path(path).parent == Path(sys.executable).parent, "wrong cocotb-config")
        raw = subprocess.check_output([path, flag], text=True, env=child, stderr=subprocess.STDOUT, timeout=10)
        require(raw.splitlines() and (raw.splitlines()[0] == prefix if name == "cocotb-config"
                                      else raw.startswith(prefix)), "unsupported " + name)
        tools[name] = {"version": raw.splitlines()[0], "sha256": digest(Path(path).read_bytes())}
    return tools


def _expected(name):
    i2c = ("i2c:scl=scl:sda=sda", "i2c")
    if name == "rtl-top":
        return ([("uart_tx.vcd", f"uart:rx=tx:baudrate={baud}:format=hex", "uart=rx-data")
                 for baud in (1000000, 115200, 9600)] +
                [("spi.vcd", "spi:clk=sck:mosi=mosi:miso=miso:cs=cs", f"spi={way}-data")
                 for _ in range(3) for way in ("mosi", "miso")] + [("i2c.vcd", *i2c)] * 3)
    return [(f"i2c_target_eeprom{suffix}_peer_{prescale}.vcd", *i2c)
            for suffix in ("", "_guard") for prescale in (31, 11)]


def _decodes(data, name, config, launcher):
    rows = records(data)
    requested = _expected(name)
    require(len(rows) == config["decodes"] == len(requested), "missing or extra decoder invocation")
    for row, (path, protocol, annotation) in zip(rows, requested):
        require(set(row) == {"args", "exit", "input_bytes", "input_sha256", "output_bytes",
                             "output_sha256", "launcher_sha256"}, "wrong decoder fields")
        require(all(type(row[field]) is int for field in ("exit", "input_bytes", "output_bytes")),
                "non-integer decoder result")
        require(row["args"] == ["-i", path, "-I", "vcd", "-P", protocol, "-A", annotation],
                "unexpected decoder invocation")
        require(row["launcher_sha256"] == launcher and row["exit"] == 0
                and row["input_bytes"] > 0 and row["output_bytes"] > 0, "unsuccessful decoder")
        for field in ("input_sha256", "output_sha256"):
            require(isinstance(row[field], str) and re.fullmatch("[0-9a-f]{64}", row[field])
                    and row[field] != digest(b""), "invalid decoder digest")
    # Upstream reuses VCD names. Distinguish settings by input trace, not by
    # output digest: decoding the same payload at different rates is expected.
    hashes = [row["input_sha256"] for row in rows]
    if name == "rtl-top":
        for idx in (3, 5, 7):
            require(hashes[idx] == hashes[idx + 1]
                    and rows[idx]["input_bytes"] == rows[idx + 1]["input_bytes"],
                    "SPI directions must inspect the same input")
        require(len(set(hashes)) == 9, "missing distinct UART, SPI or I2C input")
    else:
        require(hashes[0] != hashes[1] and hashes[2] != hashes[3],
                "missing distinct prescale input")
    return len(rows)


def replay(lane, calls, launcher, real, env):
    """Re-decode each retained input offline and compare the exact output bytes.

    Only called after _decodes checks the fixed argv and strict hashes. The
    private store is not an import interface for third-party evidence.
    """
    folder = lane / "decoder-blobs"
    rows = records(calls)
    require(0 < len(rows) <= MAX_CALLS, "invalid replay count")
    expected = {row[key] + suffix for row in rows for key, suffix in
                (("input_sha256", ".vcd"), ("output_sha256", ".stdout"))}
    require(folder.resolve() == folder and {p.name for p in folder.iterdir()} == expected,
            "incomplete or unexpected decoder inventory")
    require(digest(Path(real).read_bytes()) == launcher, "decoder launcher drift")
    sizes = {}
    for row in rows:
        files = []
        for role, suffix in (("input", ".vcd"), ("output", ".stdout")):
            key = row[role + "_sha256"]
            path = folder / (key + suffix)
            data = bounded(path)
            require(digest(data) == key and len(data) == row[role + "_bytes"], "decoder blob drift")
            sizes[path.name] = len(data)
            files.append(path)
        argv = row["args"].copy()
        argv[1] = str(files[0])
        result = decode([str(real), *argv], env=env, cwd=lane, stdin=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, timeout=5)
        require(result.returncode == 0 and digest(result.stdout) == row["output_sha256"]
                and result.stdout == bounded(files[1]) and digest(bounded(files[0])) == row["input_sha256"],
                "decoder replay mismatch")
    require(digest(Path(real).read_bytes()) == launcher, "decoder changed during replay")
    return {"schema": "tripwire.decoder-archive.v1", "replayed": len(rows),
            "distinct_vcds": sum(n.endswith(".vcd") for n in expected),
            "unique_bytes": sum(sizes.values()), "max_blob_bytes": MAX_BYTES, "max_calls": MAX_CALLS,
            "ledger_sha256": digest(calls), "inventory_sha256": digest(json.dumps(sizes, sort_keys=True).encode())}


def _cases(data, seed, config, source, counts):
    root = ET.fromstring(data)
    require(root.tag == "testsuites" and len(root) == 1 and root[0].tag == "testsuite",
            "unexpected RTL suite")
    expected = config["expected_ns"]
    require(counts(root) == dict(tests=len(expected), errors=0, failures=0, skipped=0),
            "wrong RTL totals")
    require([p.get("value") for p in root.iter("property") if p.get("name") == "random_seed"]
            == [seed], "wrong RTL seed")
    rows = []
    for node in root[0].findall("testcase"):
        case = node.get("name")
        require(node.get("file") == str(source) and node.get("classname") == config["module"]
                and case in expected and node.get("sim_time_ns") == expected[case], "wrong RTL case")
        rows.append({"id": [config["module"], case], "sim_time_ns": expected[case]})
    require(sorted(r["id"][1] for r in rows) == sorted(expected), "missing or duplicate RTL case")
    return rows


def run(name, repo, output, env, plan, launcher, execute, counts):
    spec = plan["rtl"]
    config = spec["lanes"][name]
    lane = output / name
    work = lane / "source"
    decoder = lane / "sigrok-cli"
    record = lane / "decoder.jsonl"
    xml = lane / "results.xml"
    log = lane / "run.log"
    child = env.copy()
    try:
        require(re.fullmatch(r"/[a-zA-Z0-9/._+-]+", str(output)), "use simple output path for RTL")
        tools = _tools(child, spec)
        lane.mkdir(mode=0o700)
        inventory = _sources(repo, plan["commit"], work, True)
        data = read(TEE)
        require(digest(data) == spec["decoder_tee_sha256"], "changed decoder adapter")
        real = shutil.which("sigrok-cli", path=child["PATH"])
        require(real and digest(Path(real).read_bytes()) == launcher, "wrong decoder")
        decoder.write_bytes(data)
        decoder.chmod(0o500)
        child.update(PATH=str(lane) + os.pathsep + child["PATH"],
                     TRIPWIRE_REAL_DECODER=real, TRIPWIRE_DECODE_LOG=str(record))
    except (OSError, ValueError, ImportError, subprocess.SubprocessError) as exc:
        return {"status": "blocked", "exit_code": None, "reason": str(exc)}
    command = ["make", "-C", config["directory"], "SIM=" + spec["backend"], "GATES=no",
               "TOPLEVEL=" + config["top"], "COCOTB_TEST_MODULES=" + config["module"],
               f"SIM_BUILD={lane / 'build'}", f"COCOTB_RESULTS_FILE={xml}"]
    result = execute(work, command, [], 650, log, xml, env=child)
    result.update(tools=tools, source=inventory, seed=spec["seed"], log=name + "/run.log")
    if "junit" in result:
        result["junit"] = name + "/results.xml"
    if result["status"] != "pass":
        return result
    try:
        require(_sources(repo, plan["commit"], work, False) == inventory, "changed RTL input")
        require(_tools(child, spec) == tools and digest(read(decoder)) == spec["decoder_tee_sha256"],
                "RTL tool drift")
        raw = read(xml)
        require(digest(raw) == result["junit_sha256"], "RTL XML drift")
        source = work / config["directory"] / (config["module"] + ".py")
        result["observed"] = _cases(raw, spec["seed"], config, source, counts)
        calls = bounded(record, MAX_CALLS * MAX_RECORD_BYTES)
        result["decoder_calls"] = _decodes(calls, name, config, launcher)
        result["decoder_sha256"] = digest(calls)
        result["decoder_archive"] = replay(lane, calls, launcher, real, env)
        text = read(log)
        runtime = (b"Verilator version 5.049 devel" if spec["backend"] == "verilator"
                   else b"Icarus Verilog version 12.0 (stable)")
        require(text.count(b"Running on ") == 1 and b"Running on " + runtime + b"\n" in text
                and b"Initialized cocotb v2.0.1" in text, "wrong RTL runtime log")
        result["log_sha256"] = digest(text)
    except (OSError, ValueError, ImportError, subprocess.SubprocessError, ET.ParseError,
            LookupError, TypeError, AttributeError) as exc:
        result.update(status="fail", reason=str(exc))
    return result
