"""Explicit Stage 2 cloud replay; does not change stock runner or discovery."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import tarfile
import time
from xml.etree import ElementTree as ET

BASE = "8d2a95c3ae624690077c06562ee2ba42d78a7b0b"
TREE = "c657c98848beaa93804d342a75cbf05d654f9a96"
SEED = "4194304"
KIT = Path(__file__).resolve().parent
FIXTURES = {
    "test_digital_mixed.py": "caa0c81cc90c1ff7e2b6a8b473d88a73a1b08465d91429a2092c24bbfc103681",
    "digital_mixed_decode.py": "1c940e593b808dce216fca141e9953ae32a2494aa06a795708ff80bea9fb5541",
    "test_digital_i2c_recovery.py": "4637e652dcf6851f3f6ba4cc4b4b83d9f2afa3f45137931919ac4bda13343d32",
    "test_digital_sram_return.py": "8ddb62108aa0e052debab47a5eed0d36609f6729bf22e87aeac1b474da50abff",
}
TOOLS = {
    "iverilog": "99633b21371b5fc6ddc3156c9402c10e2915a94feb99ddc5eb01ba8f02758462",
    "vvp": "dc287630d71c187dcf258a9d3c7d4aa77d2c3c2c4c7515debe91d000ea40c1df",
}
ROWS = {
    "mixed": ("test_digital_mixed", 75, (("simultaneous_uart_spi_rx_held_host_out", "918510.0"),),
              "2ef773128967e5e4bbb6dfedfb101e36366684ec8e8707c410cb5a63a14c997e"),
    "warm-i2c": ("test_digital_i2c_recovery", 100, (("warm_reset_during_guarded_address_ack", "3429130.0"),),
                 "d69311ff1afb1bc05ef479768442fb37e34309cdcf5680c682249a6f064968c1"),
    "sram-return": ("test_digital_sram_return", 100, (("test_top_sram_write_read_return", "3290850.0"),
                   ("test_top_sram_write_suppressed_control", "928790.0")),
                    "c9d6d63efcf2add94f012ac1540186629f41169659eae1d60a3b7aeec7b2febe"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_bytes(path, cap):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or not 0 < s.st_size <= cap:
        raise ValueError(f"invalid retained file: {path}")
    return path.read_bytes()


def git(repo, *args):
    return subprocess.check_output(
        ["/usr/bin/git", "--no-replace-objects", "-C", str(repo), *args],
        env={"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_OPTIONAL_LOCKS": "0"}, timeout=20,
    )


def stage(repo, dest):
    if (git(repo, "rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines() != [BASE, TREE]
            or git(repo, "status", "--porcelain", "--untracked-files=no")):
        raise ValueError("logical checkout must be clean at the exact source/tree")
    raw = git(repo, "archive", "--format=tar", BASE)
    if not 1 <= len(raw) <= 32 * 1024 * 1024:
        raise ValueError("logical archive exceeds cap")
    expected = {}
    for entry in git(repo, "ls-tree", "-rz", BASE).split(b"\0")[:-1]:
        meta, name = entry.split(b"\t")
        mode, kind, oid = meta.split()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError("unexpected source tree entry")
        expected[name.decode()] = (oid.decode(), mode)
    got = set()
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as tar:
        for m in tar:
            p = Path(m.name)
            if p.is_absolute() or ".." in p.parts:
                raise ValueError("archive path escape")
            if m.isdir():
                continue
            if not m.isfile() or m.name not in expected or m.name in got:
                raise ValueError(f"archive member differs: {m.name}")
            payload = tar.extractfile(m).read()
            oid, mode = expected[m.name]
            if hashlib.sha1(f"blob {len(payload)}\0".encode()+payload).hexdigest() != oid:
                raise ValueError(f"source blob differs: {m.name}")
            target = dest / p
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(payload)
            target.chmod(0o755 if mode == b"100755" else 0o644)
            got.add(m.name)
    if got != set(expected) or len(got) != 852:
        raise ValueError("incomplete source archive")
    return {"sha256": digest(raw), "blobs": len(got), "commit": BASE, "tree": TREE}


def score(xml, module, source, cases):
    payload = file_bytes(xml, 64 * 1024)
    root = ET.fromstring(payload)
    if (root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite"
            or [c.tag for c in root[0]] != ["property"] + ["testcase"] * len(cases)
            or root[0][0].attrib != {"name": "random_seed", "value": SEED}):
        raise ValueError("unexpected XML or seed")
    actual = [(c.get("name"), c.get("sim_time_ns")) for c in root[0][1:]]
    if tuple(actual) != cases:
        raise ValueError("missing, duplicate, foreign or altered testcase")
    for c in root[0][1:]:
        if c.get("classname") != module or c.get("file") != str(source):
            raise ValueError("cross-lane or stale source path in receipt")
        if len(c):
            if any(n.tag in {"failure", "error"} for n in c):
                return "fail", digest(payload)
            raise ValueError("skip or unexpected testcase content")
    return "pass", digest(payload)


def invoke(args, cwd, env, seconds, log):
    started = time.monotonic()
    with log.open("xb") as f:
        p = subprocess.Popen(
            ["/usr/bin/prlimit", "--fsize=134217728", "--core=0", "--", *args],
            cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            rc = p.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            for sig, allowance in ((signal.SIGTERM, 3), (signal.SIGKILL, 2)):
                try:
                    os.killpg(p.pid, sig)
                except ProcessLookupError:
                    pass
                try:
                    p.wait(timeout=allowance)
                except subprocess.TimeoutExpired:
                    continue
                break
            rc = p.returncode
        else:
            timed_out = False
        finally:
            # Also retire any descendants left after the leader exits.
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    return {"command": args, "exit": rc, "timeout": timed_out,
            "elapsed_s": round(time.monotonic()-started, 3),
            "log_sha256": digest(log.read_bytes())}


def lane(name, repo, output, env, iv, ivl, decoder, row):
    module, wall, cases, claimed_seal = ROWS[name]
    output.mkdir()
    (output/"home").mkdir()
    env = dict(env, HOME=str(output/"home"))
    design = output/"source"
    row["source"] = stage(repo, design)
    mixed = name == "mixed"
    if mixed:
        cwd = output
        fixture = output/(module+".py")
        tb = design/"test_internal/chip"
        extra = ["-f", str(tb/"Makefile"), f"SRC_DIR={design/'src'}",
                 f"MACRO_DIR={design/'macro/RM_IHPSG13_1P_512x16_c2_bm_bist'}", f"TB_DIR={tb}"]
        env["PYTHONPATH"] = f"{output}:{tb}"
    else:
        cwd = design/"test"
        fixture = cwd/(module+".py")
        extra = []
    blob = file_bytes(KIT/fixture.name, 128 * 1024)
    if digest(blob) != FIXTURES[fixture.name]:
        raise ValueError("fixture identity differs")
    with fixture.open("xb") as f:
        f.write(blob)
    xml = output/"results.xml"
    env.update(ICARUS_BIN_DIR=str(iv), COMPILE_ARGS=f"-B {ivl}", COCOTB_RANDOM_SEED=SEED)
    args = ["/usr/bin/make", "-j1", *extra, "GATES=no", "SIM=icarus",
            f"SIM_BUILD={output/'sim'}", f"COCOTB_TEST_MODULES={module}", f"COCOTB_RESULTS_FILE={xml}"]
    run = invoke(args, cwd, env, wall, output/"sim.log")
    row.update(simulation=run, fixture_sha256=digest(blob), approved_individual_receipt=claimed_seal)
    if run["timeout"]:
        return "timeout"
    if run["exit"] != 0:
        return "fail"
    status, row["xml_sha256"] = score(xml, module, fixture, cases)
    if status != "pass" or not mixed:
        return status
    helper = KIT/"digital_mixed_decode.py"
    row["decode"] = invoke([str(Path(env["PATH"].split(":")[0])/"python"), "-B", str(helper), str(decoder)],
                           output, env, 70, output/"decode.log")
    if row["decode"]["timeout"]:
        return "timeout"
    if row["decode"]["exit"] != 0:
        return "fail"
    inventory = ["mixed-ledger.json"] + [
        epoch+ext for epoch in ("overlap-control", "held-output", "recovery")
        for ext in (".json", ".vcd", ".uart.decode", ".spi.decode")]
    row["decode_files"] = {n: digest(file_bytes(output/n, 8*1024*1024)) for n in inventory}
    if score(xml, module, fixture, cases) != ("pass", row["xml_sha256"]):
        raise ValueError("mixed XML changed during independent decode")
    return "pass"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", nargs="?", default="plan", choices=("plan", "run"))
    p.add_argument("--lane", default="all", choices=("all", *ROWS))
    for flag in ("repo", "out", "venv", "icarus-bin", "ivl", "sigrok"):
        p.add_argument("--"+flag, type=Path)
    a = p.parse_args()
    selected = list(ROWS) if a.lane == "all" else [a.lane]
    scope = {"version": 1, "seed": SEED, "logical_commit": BASE, "logical_tree": TREE,
             "lanes": {n: {"module": ROWS[n][0], "simulation_cap_s": ROWS[n][1],
                           "decoder_cap_s": 70 if n == "mixed" else None, "cases": ROWS[n][2],
                           "approved_individual_receipt": ROWS[n][3], "status": "not-run"} for n in selected}}
    if a.action == "plan":
        print(json.dumps(scope, indent=2))
        return 0
    try:
        if not all((a.repo, a.out, a.venv, a.icarus_bin, a.ivl)) or ("mixed" in selected and not a.sigrok):
            raise ValueError("explicit --repo --out --venv --icarus-bin --ivl and, for mixed, --sigrok are required")
        repo, out, venv, iv, ivl = (x.resolve() for x in (a.repo, a.out, a.venv, a.icarus_bin, a.ivl))
        decoder = a.sigrok.resolve() if a.sigrok else None
        if any(out.is_relative_to(x) or x.is_relative_to(out) for x in (repo, KIT.parent.parent, venv, iv, ivl)):
            raise ValueError("out must be fresh, outside both repositories and tool directories")
        if a.out.is_symlink():
            raise ValueError("out may not be a symlink")
        out.mkdir(mode=0o700)
    except (ValueError, OSError) as exc:
        print(json.dumps(dict(scope, status="blocked", blocker=str(exc)), indent=2))
        return 2
    scope["status"] = "blocked"
    try:
        for name, pin in FIXTURES.items():
            if digest(file_bytes(KIT/name, 128*1024)) != pin:
                raise ValueError(f"fixture drift: {name}")
        for name, pin in TOOLS.items():
            if digest(file_bytes(iv/name, 64*1024*1024)) != pin:
                raise ValueError(f"unqualified simulator binary: {name}")
        if not (ivl/"vvp.tgt").is_file():
            raise ValueError("explicit Icarus support directory missing vvp.tgt")
        env = {"PATH": f"{venv/'bin'}:{iv}:/usr/bin:/bin", "HOME": str(out), "LC_ALL": "C.UTF-8",
               "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"}
        ver = subprocess.check_output([str(venv/"bin/python"), "-I", "-c",
                                       "import platform,cocotb; print(platform.python_version(),cocotb.__version__)"],
                                      env=env, timeout=15, text=True).strip()
        if ver != "3.11.18 2.0.1":
            raise ValueError("unqualified Python/cocotb pair")
        scope["tools"] = {"python_cocotb": ver, "icarus": TOOLS}
        if decoder:
            pin = digest(file_bytes(decoder, 64*1024*1024))
            if pin != "d06dde95b10b72cf5df6c40198fbc1058d89751655191c8e3ba1a936f3e64379":
                raise ValueError("unqualified sigrok launcher; no substitute decoder")
            scope["tools"]["sigrok_launcher_sha256"] = pin
        scope["status"] = "pass"
        for n, row in scope["lanes"].items():
            try:
                row["status"] = lane(n, repo, out/n, env, iv, ivl, decoder, row)
            except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
                row.update(status="unverified", error=str(exc))
            if row["status"] != "pass":
                scope["status"] = row["status"]
                break
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        scope["blocker"] = str(exc)
    with (out/"report.json").open("x", encoding="utf-8") as f:
        json.dump(scope, f, indent=2)
        f.write("\n")
    print(json.dumps(scope, indent=2))
    return {"pass": 0, "blocked": 2, "timeout": 124}.get(scope["status"], 1)


if __name__ == "__main__":
    raise SystemExit(main())
