"""Validate the frozen 18-case historical snapshot. This cannot emit PASS."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from xml.etree import ElementTree as ET


PIN = "63ccf2afaa0c6e50671043a945aedaaf4ad34c0e"
GDS = 48423713607
REFERENCE = 48448054962
SEAL = "57d40e30e070437de62c995394de71b0fadc57ec82ad27825dd6a822546fe389"
INVENTORY = "32be8362d43a25bc56c0582c0ea78f9bd52ed3e8b5551f4f23719f71acdb6650"
BUILD = "build/phase3-replay/"
ADMITTED = {"captures": 3, "peer": 2, "metamorphic": 13}
PENDING = {"memory": 4, "personalities": 6}
EXCLUDED = [["test_ack_path", "test_ack_entry_path"]]
LIMIT = 16 * 1024 * 1024


def require(condition, label):
    if not condition:
        raise ValueError(label)


def read(root, name, digest=None):
    """Linux: fixed relative names only; reject links at every path component."""
    require(root.is_absolute() and ".." not in root.parts, "evidence root")
    parts = name.split("/")
    require(not {"", ".", ".."}.intersection(parts), "unsafe component")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open("/", flags | os.O_DIRECTORY)
    try:
        for part in (*root.parts[1:], *parts[:-1]):
            nxt = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = nxt
        with os.fdopen(os.open(parts[-1], flags, dir_fd=fd), "rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_size <= LIMIT, name)
            data = stream.read(LIMIT + 1)
            require(len(data) == info.st_size, name)
    finally:
        os.close(fd)
    if digest is not None:
        require(hashlib.sha256(data).hexdigest() == digest, name)
    return data


def inputs(root, reports):
    physical = json.loads(read(
        reports, f"phase3_main_official_green_{GDS}.json",
        "7923172f9f3d5942323ecd6a31b06d942cb207f3fe796235d6ecf9eedcc8e067"))
    ref = json.loads(read(
        reports, f"phase3_main_showcase_replay_{REFERENCE}.json",
        "aab8dcd1abba4fd67324214ffd33325c62a000907b140a1921ad8cfce1760d68"))
    run = json.loads(read(root, "source-run.json",
                          "693416b3565ea5582f1053307d34dd2cdcb7262dd349b18d8fd28adc8a8ad76b"))
    inv = json.loads(read(root, "inventory.json", INVENTORY))
    ident = ref["identity"]
    require(run["head_sha"] == physical["source_sha"] == inv["source"] == ident["source_sha"] == PIN
            and run["id"] == physical["official_run"] == inv["official_run"] == ident["official_run"] == GDS
            and run["status"] == "completed" and run["conclusion"] == "success", "source")
    require(inv["pdk"] == ident["pdk"] and not inv["fresh_route"]
            and not inv["sdf_annotated"] and not ident["sdf_annotated"]
            and ref["functional_gate_level_only"], "functional scope")
    require(physical["artifact_hashes"]["final/nl/tt_um_tripwire.nl.v"]
            == inv["netlist_sha256"] == ident["netlist_sha256"], "netlist")
    read(root, "submission/tt_submission/tt_um_tripwire.v", ident["netlist_sha256"])
    cache = json.loads(read(root, "candidate/test_internal/captures/manifest.json",
                            "c70d88298e5d1df7b082ffc180b6c31c7abc45cb080f8eb93d53f5651bcaba73"))
    files = {"physical": physical["physical_inputs"], "software": ident["software_inputs_sha256"],
             "phase3": ident["phase3_sources_sha256"], "models": ident["model_hashes"],
             "recording_cache": {k: v["sha256"] for k, v in cache["files"].items()}}
    require({k: len(v) for k, v in files.items()} == inv["matched_input_counts"], "input counts")
    for kind, mapping in files.items():
        for name, digest in mapping.items():
            prefix = "candidate/"
            if kind == "recording_cache":
                prefix += "build/captures/"
            if kind == "models":
                prefix = ("pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog/"
                          if name.startswith("sg13") else "candidate/macro/RM_IHPSG13_1P_512x16_c2_bm_bist/")
            read(root, prefix + name, digest)
    # Compile metadata contains original machine paths. Authenticate, never follow them.
    read(root, BUILD + "compile.json", "d231979cd51c5a9cd3a7e2a1de42d0b3d7b934308578cc03b10b1ed4bd67cc08")
    return ref


def cases(xml, expected, observed):
    suite = ET.fromstring(xml)
    require(suite.tag == "testsuites" and [n.tag for n in suite] == ["testsuite"], "suite")
    seen = {}
    for case in suite[0]:
        if case.tag == "property" and not len(case):
            continue
        require(case.tag == "testcase" and not len(case) and "status" not in case.attrib, "non-pass")
        key = case.attrib["classname"] + "." + case.attrib["name"]
        require(key not in seen, "duplicate case")
        seen[key] = {"sim_ns": float(case.attrib["sim_time_ns"]), "wall_sec": float(case.attrib["time"])}
    require(set(seen) == expected and seen == observed, "case names or measurements")


def group(root, name, receipt, official, ident):
    xml_name = BUILD + "results_" + name + ".xml"
    json_name = BUILD + "receipt_" + name + ".json"
    log_name = name + ".log"
    bindings = {xml_name: receipt["xml_sha256"], json_name: receipt["receipt_sha256"],
                log_name: receipt["driver_log_sha256"]}
    seal = "".join(f"{d}  {p}\n" for p, d in bindings.items()).encode()
    require(read(root, name + ".sha256") == seal, "group manifest")
    require(read(root, name + ".exit") == b"0\n", "nonzero exit")
    for suffix, key in [(".began", "started_utc"), (".ended", "ended_utc")]:
        require(read(root, name + suffix) == (receipt[key] + "\n").encode(), "timestamp")
    read(root, log_name, bindings[log_name])
    run = json.loads(read(root, json_name, bindings[json_name]))
    require(run["identity"] == ident and run["results"] == dict(official, xml_sha256=bindings[xml_name]),
            "group identity or results")
    expected = {".".join(pair) for pair in official["passed"]}
    require(len(expected) == ADMITTED[name] and not official["excluded_rtl_only"]
            and not official["selected_skips"] and not official["failed"], "selection")
    cases(read(root, xml_name, bindings[xml_name]), expected, receipt["test_ids"])
    lines = read(root, name + ".decoder", receipt["decoder_log_sha256"]).decode().splitlines()
    require(len(lines) == receipt["sigrok_invocations"], "decoder count")
    return {"candidate/test_internal/chip/" + line.split()[1] for line in lines if " -I vcd " in line}


def scope(local, ident):
    require(local["source"] == PIN and local["official_gds"] == GDS and local["reference_receipt"] == REFERENCE
            and local["netlist_sha256"] == ident["netlist_sha256"] and local["sdf_annotated"] is False,
            "snapshot identity")
    require(local["passed"] == 18 and set(local["completed_groups"]) == set(ADMITTED)
            and local["remaining_groups"] == PENDING
            and local["rtl_only_excluded"] == ident["rtl_only_exclusions"] == EXCLUDED, "snapshot scope")


def admit(root, reports, pin):
    require(pin == PIN, "wrong historical pin")
    ref = inputs(root, reports)
    ident = ref["identity"]
    official = {g["group"]: g for g in ref["groups"]}
    require({k: v["count"] for k, v in official.items()} == ADMITTED | PENDING
            and ref["passed"] == ident["selected_cases"] == 28, "official selection")
    # Authenticate the manifest before interpreting any of its names or content.
    lines = read(root, "phase3-local-18.sha256", SEAL).decode().splitlines()
    bindings = {name: digest for digest, name in (line.split("  ") for line in lines)}
    require(len(lines) == len(bindings) == 17, "snapshot manifest")
    report = "phase3-local-18.json"
    local = json.loads(read(root, report, bindings.pop(report)))
    scope(local, ident)
    require(json.loads(read(root, BUILD + "identity.json", local["prepared_identity_sha256"])) == ident,
            "prepared identity")
    vcds = set()
    completed = local["completed_groups"]
    for name in ADMITTED:
        vcds.update(group(root, name, completed[name], official[name], ident))
    require(vcds == set(bindings), "decoder files")
    for name, digest in bindings.items():
        read(root, name, digest)
    return {"status": "PARTIAL", "full_coverage": False, "source": PIN, "snapshot_sha256": SEAL,
            "inventory_sha256": INVENTORY, "official_gds": GDS, "reference_receipt": REFERENCE,
            "scope": local["scope"], "admitted": 18, "selected": 28, "pending": PENDING,
            "rtl_only_excluded": EXCLUDED, "cases": {n: sorted(completed[n]["test_ids"]) for n in ADMITTED}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--reports", required=True, type=Path)
    parser.add_argument("--pin", required=True)
    args = parser.parse_args()
    try:
        result = admit(args.evidence, args.reports, args.pin)
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        print(json.dumps({"status": "BLOCKED", "full_coverage": False, "reason": reason}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 3


if __name__ == "__main__":
    sys.exit(main())
