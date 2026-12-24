"""Package the browser IDE for static hosting."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tarfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tripide.experiments import EXAMPLES, preset

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_SHA256 = "89d5d952675eb08e11286e52c7238f1248ce71726e896db9703e73bef23dc343"
RUNTIME_FILES = (
    "pyodide.js", "pyodide.js.map", "pyodide.asm.js", "pyodide.asm.wasm",
    "pyodide-lock.json", "python_stdlib.zip",
)
NOTICES = {
    "PYODIDE-LICENSE": "1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5",
    "CPYTHON-LICENSE": "3b2f81fe21d181c499c59a256c8e1968455d6689d269aa85373bfb6af41da3bf",
}


def build(output, runtime):
    if sha256(runtime.read_bytes()).hexdigest() != RUNTIME_SHA256:
        raise ValueError("Expected the official npm pyodide@0.27.7 archive.")
    notices = {name: runtime.with_name(name).read_bytes() for name in NOTICES}
    for name, content in notices.items():
        if sha256(content).hexdigest() != NOTICES[name]:
            raise ValueError(f"Unexpected license text in {name}.")
    output.mkdir(parents=True)
    (output / "runtime").mkdir()
    with tarfile.open(runtime, "r:gz") as bundle:
        for name in RUNTIME_FILES:
            with bundle.extractfile(f"package/{name}") as payload:
                (output / "runtime" / name).write_bytes(payload.read())

    web = Path(__file__).with_name("web")
    for name in ("app.js", "style.css", "browser-worker.js"):
        shutil.copyfile(web / name, output / name)
    html = (web / "index.html").read_text(encoding="utf-8")
    (output / "index.html").write_text(html.replace('data-runtime="local"', 'data-runtime="browser"'),
                                      encoding="utf-8")
    (output / ".nojekyll").touch()
    (output / "api" / "example").mkdir(parents=True)
    labels = {key: row[0] for key, row in EXAMPLES.items()}
    (output / "api" / "examples.json").write_text(json.dumps(labels), encoding="utf-8")
    for name in (*EXAMPLES, "sandbox"):
        (output / "api" / "example" / f"{name}.json").write_text(json.dumps(preset(name)),
                                                              encoding="utf-8")

    modules = ("tripc", "tripsim", "protomodels")
    inputs = [path for module in modules for path in (ROOT / "tools" / module).glob("*.py")]
    inputs += [ROOT / "tools" / name for name in (
        "tripide/__init__.py", "tripide/experiments.py", "tripide/sandbox.py",
        "kernels/__init__.py", "kernels/spi_controller.py", "tripwire_spec.py",
        "host/__init__.py", "host/host.py", "host/partners.py", "host/selftest.py",
    )]
    inputs += [ROOT / "programs" / f"{name}.trw" for name in {row[1] for row in EXAMPLES.values()}]
    with ZipFile(output / "tripwire.zip", "w") as archive:
        for path in sorted(inputs):
            info = ZipInfo(path.relative_to(ROOT).as_posix())
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)

    shutil.copyfile(ROOT / "LICENSE", output / "LICENSE")
    for name, content in notices.items():
        (output / name).write_bytes(content)
    (output / "README.md").write_text(
        "# TRIPWIRE IDE\n\n"
        "Browser build of the firmware editor and digital simulator.\n\n"
        "- [TRIPWIRE source and build instructions]"
        "(https://github.com/Kanishk234/protocol-emulator-asic/tree/main/tools/tripide)\n"
        "- [Pyodide 0.27.7 source]"
        "(https://github.com/pyodide/pyodide/tree/0.27.7) (MPL-2.0)\n"
        "- [Pyodide license](PYODIDE-LICENSE) and [CPython license](CPYTHON-LICENSE)\n",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="new output directory")
    parser.add_argument("--runtime", required=True, type=Path, help="pyodide-0.27.7.tgz from npm")
    args = parser.parse_args()
    try:
        build(args.out, args.runtime)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
