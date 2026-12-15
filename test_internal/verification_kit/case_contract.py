"""Exact case contract for the bounded capture-oracle lane, not a proof of DUT correctness."""
from collections import Counter
import hashlib
from importlib.metadata import version as package_version
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

MANIFEST = Path(__file__).with_name("capture-exact.json")
MANIFEST_SHA256 = "cf1802fa676f7722fe4eb92ec1e5af420914d59688ed8166940dc016e5e8e0f3"
_SELECTION_NAMES = {
    "MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES", "GNUMAKEFLAGS", "MAKEFILES",
    "TESTCASE", "TEST_FILTER", "MODULE", "TOPLEVEL", "SIM", "EXTRA_ARGS",
    "TRIPWIRE_SKIP_SIGROK", "SIGROKDECODE_DIR", "PYTHONPATH", "PYTHONHOME",
    "PYTHONOPTIMIZE", "PYTHONUSERBASE", "GIT_DIR", "GIT_WORK_TREE",
    "GATES", "NETLIST", "GATE_LEVEL_NETLIST", "SIM_BUILD", "VERILOG_SOURCES", "TRIPWIRE_SPEC_FILE",
    "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
}
_SELECTION_PREFIXES = ("PYTEST_", "COCOTB_", "GIT_CONFIG_", "GIT_REPLACE_")


def manifest():
    data = MANIFEST.read_bytes()
    if hashlib.sha256(data).hexdigest() != MANIFEST_SHA256:
        raise ValueError("case manifest digest mismatch")
    return json.loads(data)


def selection_override():
    return any(k in _SELECTION_NAMES or k.startswith(_SELECTION_PREFIXES)
               for k in os.environ)


def environment(output):
    # No inherited selectors, user site, plugin autoload or shared home config.
    # The trusted toolchain is installed outside the disposable reference checkout.
    if not os.environ.get("PATH") or any(not os.path.isabs(p) for p in os.get_exec_path()):
        raise ValueError("absolute tool search path required")
    return {
        "PATH": os.path.dirname(sys.executable) + os.pathsep + os.environ["PATH"],
        "LC_ALL": "C.UTF-8", "HOME": str(output), "PYTHONNOUSERSITE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_NO_REPLACE_OBJECTS": "1",
    }


def tools(env, expected):
    sigrok = shutil.which("sigrok-cli", path=env["PATH"])
    if sigrok is None:
        raise ValueError("missing sigrok-cli")
    output = subprocess.check_output([sigrok, "--version"], timeout=5, env=env,
                                     stderr=subprocess.STDOUT, text=True)
    match = re.match(r"sigrok-cli (\d+\.\d+\.\d+)(?:\s|$)", output)
    found = {
        "python_minor": f"{sys.version_info.major}.{sys.version_info.minor}",
        "pytest": package_version("pytest"),
        "PyYAML": package_version("PyYAML"),
        "sigrok-cli": match[1] if match else "unknown",
    }
    if found != expected:
        raise ValueError("unsupported tool profile")
    return dict(found, python=sys.version.split()[0],
                sigrok_launcher_sha256=hashlib.sha256(Path(sigrok).read_bytes()).hexdigest())


def preflight(repo, plan, tree, git):
    if tree != plan["tree"]:
        raise ValueError("wrong source tree")
    if git(repo, "ls-files", "--others", "--exclude-standard") or any(
            not row.startswith("H ") for row in git(repo, "ls-files", "-v").splitlines()):
        raise ValueError("untracked or masked inputs")
    for name in git(repo, "ls-files", "--others", "-z").split("\0"):
        if name.endswith((".py", ".so", ".pyd")):
            raise ValueError("untracked code in reference checkout")

    def checked(name, digest):
        src = repo / name
        if src.resolve() != src or not src.is_file():
            raise ValueError("missing or redirected source/capture input")
        data = src.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("changed source/capture input")
        return data
    checked(plan["test_module"], plan["test_module_sha256"])
    captures = json.loads(checked("test_internal/captures/manifest.json",
                                  plan["capture_manifest_sha256"]))
    for info in captures["captures"].values():
        rel = info["path"]
        checked("build/captures/" + rel, captures["files"][rel]["sha256"])


def grade(root, suite_name, plan, outcome):
    """Verify suite freshness and the complete multiset, not just the count."""
    if (root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite"
            or root[0].get("name") != suite_name):
        raise ValueError("wrong or stale pytest suite")
    rows = [{"id": [n.get("classname", ""), n.get("name", "")], "outcome": outcome(n)}
            for n in root[0].findall("testcase")]
    expected = {tuple(pair) for pair in plan["required"]}
    allowed = {tuple(pair) for pair in plan["allowed_skips"]}
    actual = Counter(tuple(row["id"]) for row in rows)
    issues = []
    if not {"tests", "failures", "errors", "skipped"} <= root[0].attrib.keys():
        issues.append("missing pytest counters")
    if actual.keys() - (expected | allowed):
        issues.append("unexpected case")
    if expected - actual.keys():
        issues.append("missing case")
    if any(count != 1 for count in actual.values()):
        issues.append("duplicate case")
    if any(row["outcome"] != "passed" and not (
            row["outcome"] == "skipped" and tuple(row["id"]) in allowed) for row in rows):
        issues.append("nonpassing required case")
    return {"observed": rows, "issues": issues, "suite": suite_name}


def unit_plan(spec):
    """Verify the pre-reviewed source roster; never learn it from the current run."""
    path = MANIFEST.with_name("unit-cases.json")
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing unit roster")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != spec["roster_sha256"]:
        raise ValueError("unit roster digest mismatch")
    rows = json.loads(data)
    canonical = json.dumps(rows, separators=(",", ":")).encode()
    if (hashlib.sha256(canonical).hexdigest() != spec["canonical_sha256"]
            or rows != sorted(rows) or len(rows) != spec["count"]
            or len(set(map(tuple, rows))) != len(rows)):
        raise ValueError("wrong unit inventory")
    if (sys.version.split()[0] != spec["python"] or any(
            package_version(k) != v for k, v in spec["packages"].items())):
        raise ValueError("unsupported unit tool versions")
    return {"required": rows, "allowed_skips": spec["allowed_skips"]}
