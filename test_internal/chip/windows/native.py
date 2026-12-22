"""Reproduce the local Windows chip runs on the stock digital configuration."""

import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

from cocotb_tools.runner import get_runner

SEED = 4194304
CAD = Path(os.environ["TRIPWIRE_CAD"]).resolve()
ROOT = Path(os.environ["TRIPWIRE_ROOT"]).resolve()
CHIP = ROOT / "test_internal/chip"
BUILD = CAD / os.environ.get("TRIPWIRE_BUILD", "obj_ver")


def sources():
    """Mirror test_internal/chip/Makefile, including the licensed macro models."""
    macro = ROOT / "macro/RM_IHPSG13_1P_512x16_c2_bm_bist"
    files = (CHIP / "Makefile").read_text().split("CHIP_SOURCES =")[1].split("MACRO_MODELS =")[0]
    rtl = [ROOT / "src" / f for f in re.findall(r"trw_\w+\.v", files)]
    assert rtl
    return rtl + [
        macro / "RM_IHPSG13_1P_core_behavioral_bm_bist.v",
        macro / "RM_IHPSG13_1P_512x16_c2_bm_bist.v",
        CHIP / "tb_chip.v",
    ]


def digest():
    files = [*sources(), *sorted((ROOT / "src").rglob("*.vh"))]
    return hashlib.sha256(b"".join(hashlib.sha256(f.read_bytes()).digest() for f in files)).hexdigest()


def prepend_path(*paths):
    os.environ["PATH"] = os.pathsep.join([*map(str, paths), os.environ["PATH"]])


def build():
    """Link cocotb directly because its Windows wheel lacks Verilator VPI."""
    os.chdir(CAD)
    BUILD.mkdir()  # Never reuse generated C++ or objects from another build.
    d = BUILD.relative_to(CAD)
    gcc = Path("mingw64/bin/g++.exe")
    suite = Path("v49/oss-cad-suite")
    v = suite / "share/verilator"
    py = Path(sys.base_prefix)
    prepend_path(CAD / gcc.parent, CAD / suite / "lib", py)
    os.environ["VERILATOR_ROOT"] = str(v)
    src = Path(os.path.relpath(ROOT / "src")).as_posix()
    before = digest()
    subprocess.run([
        suite / "bin/verilator_bin.exe", "-cc", "-Mdir", d, "--top-module", "tb_chip",
        "--timing", "-Wno-fatal", "--timescale", "1ns/1ps", "--vpi", "--public-flat-rw",
        "--prefix", "Vtop", "-I" + src, "-DFUNCTIONAL", "-DSIM_ASSERT",
        *(Path(os.path.relpath(f)).as_posix() for f in sources()),
    ], check=True)

    share = Path("cocotb-2.0.1/src/cocotb/share")
    libs = ["utils", "gpi_log", "py_gpi_log", "gpi", "vpi", "simulator"]
    cocotb = [f for lib in libs for f in (share / "lib" / lib).glob("*.cpp")]
    cocotb.extend([share / "lib/embed/gpi_embed.cpp", Path(__file__).with_name("entry.cpp")])
    model = [v / "include" / f"verilated{s}.cpp" for s in ("", "_threads", "_timing", "_vpi")]
    model += [share / "lib/verilator/verilator.cpp", *d.glob("*.cpp")]

    def compile_one(f):
        obj = d / (f.stem + ".o")
        args = [gcc, "-std=c++20", "-O1", "-DNOMINMAX", "-DWIN32_LEAN_AND_MEAN", "-c", f, "-o", obj]
        if f in cocotb:
            macros = ("SINGLETON_HANDLES LIB_EXT=dll VERILATOR COCOTBVPI_EXPORTS COCOTB_EMBED_EXPORTS "
                      "GPILOG_EXPORTS PYGPILOG_EXPORTS GPI_EXPORTS COCOTBUTILS_EXPORTS __STDC_FORMAT_MACROS")
            args += ["-D" + x for x in macros.split()]
            args += [f"-I{share}/include", f"-I{share.parent}", f"-I{py}/include"]
        else:
            args += [f"-I{v}/include", f"-I{v}/include/vltstd", f"-I{d}",
                     "-DVM_TIMING=1", "-DVM_TRACE=0", "-DVM_COVERAGE=0"]
        subprocess.run(args, check=True)
        return obj

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        objects = list(pool.map(compile_one, cocotb + model))
    # GCC 16.2 splits the default manifest argument when the prefix has spaces.
    # Pass it explicitly with a relative path and retain the normal crtend.
    (d / "link.spec").write_text("*endfile:\ncrtend.o%s\n\n")
    subprocess.run([
        gcc, *objects, f"-specs={d}/link.spec", "mingw64/x86_64-w64-mingw32/lib/default-manifest.o",
        f"-L{py}/libs", "-lpython312", "-lws2_32", "-o", d / "Vtop.exe",
    ], check=True)
    if before != digest():
        raise SystemExit("RTL changed during build")
    (d / "rtl.sha256").write_text(before)


def run(sim, modules, pattern):
    sys.path[:0] = [str(CHIP), str(Path.cwd())]
    if sim == "icarus":
        prepend_path(CAD / "oss-cad-suite/bin", CAD / "oss-cad-suite/lib")
        runner = get_runner("icarus")
        directory = Path("sim_chip")
        directory.mkdir()
        runner.build(
            build_args=["-gno-strict-declaration"], sources=sources(), includes=[ROOT / "src"],
            defines={"SIM_ASSERT": 1, "FUNCTIONAL": 1}, hdl_toplevel="tb_chip",
            timescale=("1ns", "1ps"), build_dir=directory,
        )
        xml = runner.test(hdl_toplevel="tb_chip", test_module=modules, seed=SEED, test_filter=pattern)
    else:
        if (BUILD / "rtl.sha256").read_text() != digest():
            raise SystemExit("RTL differs from compiled Verilator model")
        xml = Path("results.xml").resolve()
        if xml.exists():
            raise FileExistsError(xml)
        prepend_path(CAD / "mingw64/bin", sys.base_prefix)
        os.environ.update(
            PYTHONPATH=os.pathsep.join(sys.path), PYGPI_PYTHON_BIN=sys.executable,
            COCOTB_TOPLEVEL="tb_chip", COCOTB_TEST_MODULES=modules,
            COCOTB_RANDOM_SEED=str(SEED), COCOTB_RESULTS_FILE=str(xml), TOPLEVEL_LANG="verilog",
        )
        if pattern:
            os.environ["COCOTB_TEST_FILTER"] = pattern
        subprocess.run([BUILD / "Vtop.exe"], check=True)
    tests = ET.parse(xml).findall(".//testcase")
    if not any(t.find("skipped") is None for t in tests) or any(
        t.find("failure") is not None or t.find("error") is not None for t in tests
    ):
        raise SystemExit(f"Failed or empty run, see {xml}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "icarus", "verilator"))
    parser.add_argument("modules", nargs="?")
    parser.add_argument("pattern", nargs="?")
    args = parser.parse_args()
    if args.action == "build":
        build()
    elif args.modules:
        run(args.action, args.modules, args.pattern)
    else:
        parser.error("specify a cocotb module")
