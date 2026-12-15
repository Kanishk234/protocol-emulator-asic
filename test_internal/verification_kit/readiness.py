"""Aggregate an exact, previously reviewed private snapshot; never run a job."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import case_contract as cases
from decoder_tee import bounded, records
from fabric_contract import obj, require
import formal_evidence as proofs
import rtl_contract as rtl
import runner


# Local release register. Each runner record maps exact receipt bytes to
# (role, expected status, SHA-256 of sorted JSON relative-path -> SHA-256).
# Nonpassing entries are test controls, never design-failure evidence.
REG = "369a46564c7969294dde5417ae7e0bfd5ddfcc1aa4ddf4af233c3bbb0ddbedcc"
RTL = "bdcfebd585b9a1d87c16f5362765b1443ba84e9f054485b2a73f70587563f5e6"
FORMAL = "ede967296a23d23437db8594dd5ce3f18e16773eae3f44a84ac606110a14775a"
DECODER = "2c5ed33bece1f164d5c68af7a0d16215ffb463737edc1f1171a245e245666cd2"
NO_TOOLS = "6bfb1ef9e94eef69f7868c957fb39c92af5e7bce275034957508c61e4ec61f19"
APPROVED = {
    REG: ("reg", "PASS", "cb35ccdf7bbd72b1d4a6868072417d95076218829169f40748aaf082b6064be1"),
    RTL: ("rtl", "PASS", "6318ddd38a86cd2096b30b09a3e01c4c63c611ae83045d69068bf954d2f64f0c"),
    DECODER: ("rtl", "FAIL", "be398dda32308d9eb072097d49ed3e3b42e09d939de45f51380a2ae6bd879877"),
    NO_TOOLS: ("rtl", "BLOCKED", "4a85cda452d89d97f98c4d92f89a0430a95ed2b8aa30c0b9c7410438b4756e4e"),
    FORMAL: ("formal", "PASS", None),
}
PHYSICAL = {
    "routed-functional": (["logical"], "requires separate netlist and model pins"),
    "timing": (["routed-functional"], "no corner or timing-check admission"),
    "power": (["routed-functional"], "no matched activity and library admission"),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def gate(states):
    """Do not erase individual states; only reduce the requested dependency set."""
    if states and all(s == "PASS" for s in states):
        return "PASS"
    for result in ("FAIL", "TIMEOUT"):
        if result in states:
            return result
    return "BLOCKED"


def formal(doc):
    require(doc["profile"] == "formal-evidence" and doc["status"] == "pass"
            and doc["expected_pin"] == proofs.PIN and doc["tree"] == proofs.TREE
            and doc["pin_matches"] is True and doc["solvers_run"] is False
            and doc["coverage_credit"] is False and doc["whole_chip"] is False, "formal scope")
    require(doc["lanes"].keys() == proofs.ENGINE_PINS.keys(), "formal roster")
    for key, digest in proofs.ENGINE_PINS.items():
        lane = doc["lanes"][key]
        require(lane["status"] == "pass" and lane["engine_logs"] == {
            "file_count": 24 if key == "bitsync" else 5, "path_hash_map_sha256": digest}, "formal logs")
    groups = doc["lanes"]["bitsync"]["evidence"]
    for family, plan in proofs.PLAN.items():
        actual = groups[family]["cases"]
        require([c["id"] for c in actual] == [x for names in plan.values() for x in names], "proof IDs")
        for row in actual:
            name = row["id"]
            wanted = "negative" if name in proofs.FAULTS else "cover" if name in proofs.COVERS else "unbounded"
            goals = proofs.COVERS.get(name, proofs.FAULTS.get(name, []))
            require(row["kind"] == wanted and row["goals"] == list(map(list, goals))
                    and row["observed"] == ("FAIL" if wanted == "negative" else "PASS"), "proof claim")
    lean = doc["lanes"]["lean"]["evidence"]
    require(lean["input_pin"] == proofs.PIN and lean["lean_tx_receipt"] == "MATCH"
            and lean["coverage_credit"] is False and lean["expected_failures"] == proofs.tx.FAULTS
            and lean["cover_sites"] == {"service.sv:31": 2, "service.sv:32": 2}, "lean claim")
    return "8 scoped PDR proofs, 14 cover goals, 10 expected failures; sealed report only"


def software(get, doc, plan):
    unit = doc["lanes"]["unit"]
    raw = get("unit.xml")
    require(sha(raw) == unit["junit_sha256"] and doc["unit_expected"] == plan["unit"], "unit pin")
    root = ET.fromstring(raw)
    grade = cases.grade(root, doc["unit_suite"], cases.unit_plan(plan["unit"]), runner._case_outcome)
    require(not grade["issues"] and grade == unit["case_check"] and runner._counts(root) ==
            unit["junit_counts"] == dict(tests=1265, errors=0, failures=0, skipped=0), "unit cases")
    spec = plan["fabric"]
    receipt = doc["lanes"]["fabric-v2"]["replay"]
    terminal = obj(get("fabric/receipt.json", receipt["terminal_sha256"]))
    prior = obj(get("fabric/replay/receipt.json", terminal["replay_sha256"]))
    require(doc["fabric_expected"] == spec and terminal["checked"] == spec["checked"]
            and terminal["revision"] == prior["revision"] == proofs.PIN
            and terminal["tree"] == prior["tree"] == proofs.TREE, "fabric provenance")
    for name in spec["checked"]:
        lane = prior["lanes"][name]
        folder = "fabric/replay/" + name + "/"
        names = ["samples.json", "graded.json"]
        if name != "tripsim":
            names += ["run.log", "results.xml", "runtime.json"]
            require(get(folder + "exit") == b"0\n", "simulator exit")
        files = {n: get(folder + n, lane["hashes"][n]) for n in names}
        require(sha(files["samples.json"]) == spec["common_samples_sha256"]
                and sha(files["graded.json"]) == spec["common_grade_sha256"]
                and sorted(obj(files["graded.json"])) == spec["cases"], "fabric identity")
    return "1,265 non-slow software cases; 6 HOST_IN schedules on 3 backends"


def hardware(get, doc, plan, folder):
    spec = plan["rtl"]
    # Historical capture predated ledger framing hardening; never claim a fresh run.
    require(doc["rtl_expected"]["lanes"] == spec["lanes"], "RTL roster")
    for key, config in spec["lanes"].items():
        lane = doc["lanes"][key]
        get(key + "/run.log", lane["log_sha256"])
        xml = get(key + "/results.xml", lane["junit_sha256"])
        # Compare the recorded source path as text only. Never follow a recorded path.
        old = Path(lane["argv"][-1].split("=", 1)[1]).parent
        file = old / "source" / config["directory"] / (config["module"] + ".py")
        require(lane["seed"] == spec["seed"] and lane["observed"] ==
                rtl._cases(xml, spec["seed"], config, file, runner._counts), "RTL cases")
        raw = get(key + "/decoder.jsonl", lane["decoder_sha256"])
        require(rtl._decodes(raw, key, config, doc["tools"]["sigrok_launcher_sha256"]) ==
                lane["decoder_calls"] == lane["decoder_archive"]["replayed"], "decoder identity")
        sizes = {}
        for row in records(raw):
            for role, suffix in (("input", ".vcd"), ("output", ".stdout")):
                digest = row[role + "_sha256"]
                name = digest + suffix
                sizes[name] = len(get(key + "/decoder-blobs/" + name, digest))
                require(sizes[name] == row[role + "_bytes"], "decoder size")
        require({f.name for f in (folder / key / "decoder-blobs").iterdir()} == set(sizes),
                "unexpected decoder sidecars")
        require(sha(json.dumps(sizes, sort_keys=True).encode()) == lane["decoder_archive"]["inventory_sha256"],
                "decoder inventory")
    return "3 Icarus top + 2 I2C peer cases; 16 archived decoder calls, no new replay"


def logical(folder, raw, expected):
    role, state, seal = APPROVED[expected]
    doc, plan = obj(raw), cases.manifest()
    inventory = {"receipt.json": expected}

    def get(name, digest=None):
        data = bounded(folder / name, 1024 * 1024)
        inventory[name] = sha(data)
        require(digest is None or inventory[name] == digest, "artifact digest")
        return data

    profile = role + "-exact"
    lanes = doc["lanes"]
    required = plan["profiles"][profile]
    require(doc["profile"] == profile and doc["schema"] == 1 and doc["commit"] == proofs.PIN
            and doc["tree"] == proofs.TREE and required == doc["required_lanes"]
            and doc["required_cases"] == plan["required"] and doc["allowed_skips"] == [], "scope or pin")
    require(get("summary.txt") == runner.summary(doc).encode(), "summary drift")
    for name in ("generator", "repo-audit", "capture-oracle"):
        get(name + ".log")
    capture = lanes["capture-oracle"]
    root = ET.fromstring(get("capture.xml", capture["junit_sha256"]))
    grade = cases.grade(root, doc["suite"], plan, runner._case_outcome)
    require(grade == capture["case_check"] and runner._counts(root) == capture["junit_counts"]
            and bool(grade["issues"]) == (expected == DECODER), "capture preflight")
    actual = [lanes[k]["status"] for k in required]
    if state == "PASS":
        require(doc["status"] == "pass" and doc["exact_cases_qualified"] is True
                and all(lanes[k]["exit_code"] == 0 and lanes[k]["status"] == "pass" for k in required),
                "not exact")
        if role == "reg":
            get("unit.log")
            get("fabric-v2.log")
            scope = software(get, doc, plan)
        else:
            scope = hardware(get, doc, plan, folder)
    else:
        require(doc["status"] == "incomplete" and doc["exact_cases_qualified"] is False
                and actual == (["pass", "pass", "fail", "not-run", "not-run"] if expected == DECODER
                               else ["pass", "pass", "pass", "blocked", "blocked"]), "control result")
        scope = "Negative control only: " + ("decoder failed; RTL not run" if expected == DECODER
                                             else "missing simulator; RTL blocked")
    require(sha(json.dumps(inventory, sort_keys=True).encode()) == seal, "snapshot drift")
    return scope, len(inventory)


def admit(name, paths, digests, pin_ok):
    if not paths and not digests:
        return {"status": "NOT-RUN", "scope": "no receipt supplied"}
    try:
        require(pin_ok and len(paths) == len(digests) == 1, "pin, missing pair or duplicate argument")
        digest = digests[0]
        require(digest in APPROVED and APPROVED[digest][0] == name, "unreviewed or misapplied digest")
        path = paths[0].absolute()
        raw = bounded(path if name == "formal" else path / "receipt.json", 1024 * 1024)
        require(sha(raw) == digest, "receipt drift")
        if name == "formal":
            scope, count = formal(obj(raw)), 1
        else:
            scope, count = logical(path, raw, digest)
        return {"status": APPROVED[digest][1], "scope": scope, "sha256": digest, "files_checked": count}
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, IndexError, AttributeError,
            ImportError, ET.ParseError) as exc:
        if name == "reg" and (isinstance(exc, ImportError) or str(exc) == "unsupported unit tool versions"):
            return {"status": "BLOCKED", "scope": "requires Python 3.11.18, pytest-xdist 3.8.0, hypothesis 6.168.1",
                    "category": "unit-environment"}
        # Never emit personal paths, exception payloads or untrusted text.
        return {"status": "BLOCKED", "scope": "pin, prerequisites or evidence missing, conflicting or invalid",
                "category": type(exc).__name__}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--commit", action="append", required=True)
    parser.add_argument("--bounded", action="store_true", help="exit on the bounded gate, not full suite")
    for name in ("reg", "rtl", "formal"):
        parser.add_argument("--" + name, action="append", type=Path, default=[])
        parser.add_argument("--" + name + "-sha256", action="append", default=[])
    args = parser.parse_args()
    pin_ok = args.commit == [proofs.PIN]
    stages = {k: admit(k, getattr(args, k), getattr(args, k + "_sha256"), pin_ok)
              for k in ("reg", "rtl", "formal")}
    stages["logical"] = {"status": gate([stages[k]["status"] for k in ["reg", "rtl"]]),
                         "requires": ["reg", "rtl"], "scope": "software, isolated fabric and bounded RTL"}
    for name, (deps, reason) in PHYSICAL.items():
        stages[name] = {"status": "UNSUPPORTED", "requires": deps, "scope": reason}
    bounded_gate = gate([stages[n]["status"] for n in ("logical", "formal")])
    suite = gate([bounded_gate, *(stages[k]["status"] for k in PHYSICAL)])
    target = "bounded_gate" if args.bounded else "suite_gate"
    result = dict(schema="tripwire.readiness.v1", expected_pin=proofs.PIN, pin_matches=pin_ok,
                  expected_logical_tree=proofs.TREE, stages=stages, bounded_gate=bounded_gate,
                  suite_gate=suite, exit_target=target, jobs_started=0, signoff=False)
    print(json.dumps(result, sort_keys=True, indent=2))
    for key, item in stages.items():
        print(key + ":", item["status"], item["scope"], file=sys.stderr)
    print("Bounded:", bounded_gate, "| Full suite:", suite, "| Not sign-off", file=sys.stderr)
    return 0 if result[target] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
