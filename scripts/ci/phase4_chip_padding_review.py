"""Reconcile native chip HOST port-status padding against the accepted inventory."""
import json

from phase4_bs_status_coverage_review import REMOTE, CHIP_PARENT, CHIP_AGGREGATE_PARENT
from phase4_coverage import ROOT, sha
from phase4_host_coverage_delta import counters, compare
from phase4_chip_lean_constant_review import lookup
from phase4_chip_state_review import GROUP

REPORTS = ROOT / "docs/reports"
PARENT = REPORTS / "phase4_bs_status_coverage_review_49144281243.json"
BASE = ROOT / "build/cloud-fixed-coverage-48892549945"
DIRECTED = ROOT / "build/cloud-fixed-directed-48939293933/phase4-fixed-directed-chip/coverage.dat"


def review():
    parent = json.loads(PARENT.read_text())
    baseline = BASE / "chip.dat"
    if (sha(baseline) != parent["baseline_sha256"] or sha(DIRECTED) != parent["directed_sha256"]
            or sha(BASE / "combined-report.json") != parent["baseline_receipt_sha256"]):
        raise ValueError("Chip coverage inputs differ from the accepted parent")
    sources = json.loads((BASE / "combined-report.json").read_text())["source_sha256"]
    anchors = {
        "src/trw_defs.vh": ["`define TRW_NCONS 9\n"],
        "src/trw_chip.v": ["localparam NC  = `TRW_NCONS;",
                           "trw_host #(.NL (NL), .NU (NU), .NC (NC), .LDW (LDW)) u_host ("],
        "src/trw_host.v": ["wire [16*NC-1:0] port_status_words;",
                           "for (status_port=0; status_port<NC; status_port=status_port+1)",
                           "assign port_status_words[16*status_port +: 16] = {6'd0, port_state[10*status_port +: 10]};"],
    }
    for name, fragments in anchors.items():
        path = ROOT / name
        if sha(path) != sources[name] or any(path.read_text().count(f) != 1 for f in fragments):
            raise ValueError("Changed native padding implementation: " + name)
    previous = list(parent["newly_explained_chip"])
    for path, field in [(CHIP_PARENT, "chip_parent_sha256"),
                        (CHIP_AGGREGATE_PARENT, "chip_aggregate_parent_sha256")]:
        if sha(path) != parent[field]:
            raise ValueError("Changed previous chip explanation receipt")
        previous.extend(row["native_identity"] for row in json.loads(path.read_text())["explained_native_points"])
    old = counters(baseline.read_text(), REMOTE)
    new = counters(DIRECTED.read_text(), REMOTE)
    compare(old, new)
    points = []
    for port in range(9):
        for bit in range(10, 16):
            for direction in ("0->1", "1->0"):
                point = dict(f="src/trw_host.v", h="tb_chip.u_chip.u_host", l="260", n="22",
                             page="v_toggle/trw_host__N2_NB4_NC9", t="toggle",
                             o=f"port_status_words[{16 * port + bit}]:{direction}")
                key = tuple(sorted(point.items()))
                if old.get(key) != 0 or new.get(key) != 0:
                    raise ValueError(f"Missing or exercised padding point: {point}")
                # The original two exclusions apply only to lean pin aliases and TX.
                if point in previous or point["h"] == GROUP or lookup(key, {key: True}):
                    raise ValueError("Duplicate chip explanation")
                points.append(point)
    return dict(parent_sha256=sha(PARENT), source_sha256={n: sources[n] for n in anchors},
                baseline_sha256=sha(baseline), directed_sha256=sha(DIRECTED),
                reviewer_sha256=sha(ROOT / "scripts/ci/phase4_chip_padding_review.py"),
                explained_native_points=points, newly_exercised=0,
                previous_unresolved=parent["chip_unresolved"],
                remaining_unresolved=parent["chip_unresolved"] - len(points),
                phase4_gate_complete=False)


if __name__ == "__main__":
    result = review()
    (REPORTS / "phase4_chip_padding_review.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Remaining chip directions", result["remaining_unresolved"])
