"""Reconcile the saved run directories into compact, reproducible receipts.

Run from the checkout root. The selected directory names refer to the
December 2026 local execution. Raw logs and traces stay in ignored runs/.
"""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output

from latency_score import load, measure


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def receipt(path):
    row = load(path)
    metrics = measure(row)
    metrics.update(ledger=str(path.as_posix()), ledger_sha256=hash_file(path),
                   xml_sha256=hash_file(path.with_name("results.xml")))
    return metrics


def selected(root):
    # Later rows replace the initial age and active runs after independent
    # review. Keep the earlier ledgers and failing XML on disk.
    choices = {}
    for directory in ("V0", "V1", "V2", "V3", "V4"):
        for path in sorted((root / directory).glob("*/ledger.json")):
            name = path.parent.name
            if name in ("stress23-both", "stress23-irq"):
                continue
            assert json.loads(path.read_text())["name"] == name
            choices[name] = path
    modes = ("stock", "shared", "irq", "both")
    workloads = ("p1", "long", "early", "late", "stress22", "stress23",
                 "stress25", "stress70", "sparse", "short")
    expected = {f"{work}-{mode}" for work in workloads for mode in modes}
    expected.update(f"{kind}{phase}-{mode}" for kind in ("active", "passive", "uart")
                    for phase in range(4) for mode in modes)
    expected.update(("p1-minimal", "p1-age", "p1-small", "passive0-lost"))
    expected.update(f"{work}-{policy}" for work in ("sparse", "short")
                    for policy in ("age", "small", "gap"))
    expected.difference_update(("stress23-both", "stress23-irq"))
    assert choices.keys() == expected, (expected - choices.keys(), choices.keys() - expected)
    return choices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", default="runs", type=Path)
    parser.add_argument("--out", default="docs/reports", type=Path)
    args = parser.parse_args()
    root = args.runs
    choices = selected(root)
    rows = []
    expected_controls = []
    for name in ("stress23-both", "stress23-irq"):
        path = root / ("V1" if name.endswith("both") else "V2") / name / "ledger.json"
        row = json.loads(path.read_text())
        assert row["flags"] == [0, 0, 0] and len(row["events"]) == 208
        assert row["cursors"] == [208,208,771]
        assert "failure" in path.with_name("results.xml").read_text()
        expected_controls.append(dict(name=name, unexpected_clean=True, ledger=str(path),
                                      ledger_sha256=hash_file(path),
                                      xml_sha256=hash_file(path.with_name("results.xml"))))
    comparisons = []
    for name, path in sorted(choices.items()):
        row = json.loads(path.read_text())
        metrics = receipt(path)
        # Check actual pins and arrival timestamps within each paired workload.
        stock = choices.get(name.split("-")[0]+"-stock")
        if stock:
            control = json.loads(stock.read_text())
            for field in ("starts", "epoch", "service", "pads", "windows"):
                assert row[field] == control[field], (name, field)
        alternatives = [root/name/"sim_chip/ledger.json", root/"I1"/name/"sim_chip/ledger.json",
                        root/"I2"/name/"sim_chip/ledger.json"]
        if name == "active0-stock":
            alternatives.append(root/"hostactive/sim_chip/ledger.json")
        for other in alternatives:
            if other.is_file():
                other_row = load(other)
                assert other_row == row, (name, other)
                comparisons.append(dict(name=name, icarus=str(other.as_posix()),
                    icarus_sha256=hash_file(other), verilator=str(path.as_posix()),
                    verilator_sha256=hash_file(path)))
        rows.append(metrics)
    assert len(comparisons) == 39
    assert len({pair['name'] for pair in comparisons}) == 38
    artifacts = {}
    for path in (root/"pytest-base.log", root/"pytest-final.log", root/"host-base.log",
                 root/"host-final.log", root/"proof/verified.json", root/"proof/mismatch.json",
                 root/"digital/verified.json", root/"ifault/sim_chip/results.xml",
                 root/"vfault/results.xml", root/"scorer-mutations.log", root/"age-oracle.log", root/"native-final/results.xml", root/"native-final/ledger.json"):
        artifacts[str(path.as_posix())] = hash_file(path)
    rtl = sorted(Path("src").glob("*.v"))+sorted(Path("src").glob("*.vh"))
    manifest = dict(base="2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b",
                    sdk_git_blob=check_output(["git","hash-object","tools/host/rolling_core.py"],
                                              text=True).strip(),
                    inputs={str(p.as_posix()):hash_file(p) for p in rtl+
                            [Path("programs/uart_rolling_capture.trw"),
                             Path("tools/host/rolling_core.py"),
                             Path("test_internal/chip/test_latency_matrix.py"),
                             Path("test_internal/chip/latency_active.py"),
                             Path("test_internal/chip/latency_score.py"), Path("test_internal/chip/latency_age_oracle.py"),
                             Path("test_internal/chip/test_uart_ring_service.py"), Path("test_internal/chip/chiplib.py"),
                             Path("test_internal/chip/tb_chip.v"), Path("test_internal/chip/Makefile"),
                             Path("tools/protomodels/uart.py"), Path("tools/host/host.py"),
                             Path("tools/tripwire_spec.py"), Path("spec/tripwire.yaml")] +
                            sorted(Path("macro/RM_IHPSG13_1P_512x16_c2_bm_bist").glob("*.v"))},
                    clock_hz=50000000, seed=4194304,
                    simulators=["Verilator 5.049 devel", "Icarus 14.0 devel"],
                    cocotb="2.0.1", rows=rows, cross_simulator=comparisons,
                    failed_frozen_controls=expected_controls, receipts=artifacts,
                    proof=json.loads((root/"proof/verified.json").read_text()),
                    audit_mismatch=json.loads((root/"proof/mismatch.json").read_text()),
                    digital=json.loads((root/"digital/verified.json").read_text()))
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/"LATENCY_EVIDENCE.json").write_bytes((json.dumps(manifest, indent=2)+"\n").encode("utf-8"))
    fields = ["run","offered","accepted","committed","returned","released","rejects",
              "p50","p95","p99","worst","bps","peak","free","transactions","clocks_per_byte",
              "tx_per_byte","commit_max","metadata_clocks","payload_clocks","physical_payload",
              "drain","fault","ledger"]
    with (args.out/"LATENCY_MEASUREMENTS.csv").open("w",encoding="utf-8",newline="") as stream:
        writer = csv.DictWriter(stream,fieldnames=fields,extrasaction="ignore",lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} selected Verilator rows and {len(comparisons)} exact Icarus ledger matches; "
          f"{len(expected_controls)} frozen-control failures preserved")


if __name__ == "__main__":
    main()
