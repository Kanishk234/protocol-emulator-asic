"""Run against a real local bundle. Negative controls touch temporary copies only."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import tempfile

from review import SOURCES, check_status, read, review, sha


@contextmanager
def change(file, data):
    original = file.read_bytes()
    try:
        file.write_bytes(data)
        yield
    finally:
        file.write_bytes(original)


def exercise(source, run, seal, tmp):
    original = review(source, run, seal)
    copy = tmp / "bundle"
    # Copy only plain inputs consumed by the reviewer, not the full model workspace.
    for glob in ("result.json", "*.log", "*/status", "*/PASS", "*/FAIL", "*/logfile.txt",
                 "*/config.sby", "*/src/*", "*-source/*", "native/*", "*/engine_0/*.vcd"):
        for file in run.glob(glob):
            target = copy / file.relative_to(run)
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(read(file))
    for name in SOURCES:
        (tmp / name).parent.mkdir(exist_ok=True, parents=True)
        (tmp / name).write_bytes(read(source / name))
    receipt = copy / "result.json"

    @contextmanager
    def pristine():
        if review(tmp, copy, seal) != original:
            raise AssertionError("positive precondition")
        yield
        if review(tmp, copy, seal) != original:
            raise AssertionError("positive restoration")

    def reject(reason, digest=None):
        try:
            review(tmp, copy, digest or sha(read(receipt)))
        except ValueError as error:
            if str(error) != reason:
                raise AssertionError((reason, str(error))) from error
            print("Rejected:", reason)
        else:
            raise AssertionError("accepted " + reason)

    mutations = [
        ("source_sha256", {}, "source_sha256"),
        ("source_sha256/src/trw_pin_tx.v", SOURCES["src/trw_defs.vh"], "source_sha256"),
        ("parameters/FULL", 1, "parameters"),
        ("parameters/FRAC", 8.0, "parameters"),
        ("proved_zero_state_widths/ct", 26, "proved_zero_state_widths"),
        ("native_functional_text_unchanged", False, "native_functional_text_unchanged"),
        ("proofs/safety/engine", "smtbmc z3", "safety record"),
        ("proofs/reachable/status", "UNKNOWN", "reachable record"),
        ("proofs/reachable/witnesses_sha256", {}, "reachable record"),
        ("mutation_controls/bad_reset/status", "PASS", "bad_reset record"),
        ("mutation_controls/enable_carrier/witnesses_sha256", {}, "enable_carrier record"),
        ("mutation_controls/enable_pulse/status", "PASS", "enable_pulse record"),
        ("phase4_gate_complete", True, "phase4_gate_complete"),
        ("proofs/safety/log_sha256", "", "safety record"),
    ]
    # Re-seal deliberately malformed copies to exercise checks beyond the outer digest.
    for path, value, reason in mutations:
        doc = obj = json.loads(read(receipt))
        *keys, last = path.split("/", 1 if path.startswith("source_sha256/") else -1)
        for key in keys:
            obj = obj[key]
        obj[last] = value
        with pristine(), change(receipt, json.dumps(doc).encode()):
            reject(reason)

    reject("receipt digest", "0" * 64)
    with change(receipt, b'{"proofs":{},' + read(receipt)[1:]):
        reject("duplicate JSON field")
    with change(tmp / "src/trw_pin_tx.v", b"wrong input"):
        reject("source src/trw_pin_tx.v")
    with change(copy / "safety/src/service.sv", b"wrong harness"):
        reject("staged inputs")
    with change(copy / "enable_pulse/src/trw_pin_tx.v", read(copy / "native/trw_pin_tx.v")):
        reject("staged inputs")
    # A valid time pair may differ: CPU time, never wall time, owns column 3.
    check_status(["Elapsed clock time [H:MM:SS (secs)]: 0:00:08 (8)",
                  "Elapsed process time [H:MM:SS (secs)]: 0:00:05 (5)",
                  "engine_0 (abc pdr) returned PASS"], "PASS 0 5\n", "PASS", 0)
    with pristine(), change(copy / "safety/status", b"PASS 0 999999\n"):
        reject("status file")
    with change(copy / "bad_reset/status", b"PASS 0 0\n"):
        reject("status file")
    with change(copy / "reachable.log", b"unrelated log"):
        reject("reachable record")

    wave = copy / "enable_carrier/engine_0/trace.vcd"
    other = read(copy / "enable_pulse/engine_0/trace.vcd")
    doc = json.loads(read(receipt))
    doc["mutation_controls"]["enable_carrier"]["witnesses_sha256"]["engine_0/trace.vcd"] = sha(other)
    with change(wave, other), change(receipt, json.dumps(doc).encode()):
        reject("witness bytes")
    with change(copy / "safety.log", b"partial"), change(copy / "safety/logfile.txt", b"partial"):
        doc = json.loads(read(receipt))
        doc["proofs"]["safety"]["log_sha256"] = sha(b"partial")
        with change(receipt, json.dumps(doc).encode()):
            reject("task identity")
    if review(tmp, copy, seal) != original:
        raise AssertionError("positive restoration")
    wave.unlink()
    reject("wave inventory")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        exercise(args.source, args.run, args.receipt_sha256, Path(temp))
    print("PASS: positive replay and negative controls")
