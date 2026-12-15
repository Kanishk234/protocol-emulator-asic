"""Read-only admission of three linked, frozen historical replay checkpoints."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from xml.etree import ElementTree as ET

PIN = "63ccf2afaa0c6e50671043a945aedaaf4ad34c0e"
BACKEND = "Tiny Tapeout Icarus 13"
BUILD = "build/phase3-replay"
COUNTS = {"captures": 3, "peer": 2, "metamorphic": 13, "memory": 4, "personalities": 6}
EXCLUDED = [["test_ack_path", "test_ack_entry_path"]]
SEALS = {
    18: "57d40e30e070437de62c995394de71b0fadc57ec82ad27825dd6a822546fe389",
    22: "81448cfa0a4322f00a9f209a05bb803e5972958290fbed3f83df26e8faef8722",
    28: "b87a134c897ddeacf25dbda3f11cd6d97592f0521ba3be07fa0ba0fdacbc6076",
}
TERMINALS = {
    22: "54d7ba06e4425e2c912d4d1aa636a2a3bfa1170ee2114ad0313a7633c6d54337",
    28: "2a09ed9dbe84e9189fcdbdb2fa85616fe171a59067a085a9f93cafb78d9fa289",
}
LIMIT = 16 * 1024 * 1024


def require(condition, what):
    if not condition:
        raise ValueError(what)


@contextmanager
def directory(path):
    """Linux: refuse path traversal and links, including parent directories."""
    require(path.anchor == "/" and ".." not in path.parts, "absolute root required")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def names(path):
    with directory(path) as fd:
        return set(os.listdir(fd))


def read(root, name, digest=None):
    require(not {"", ".", ".."}.intersection(name.split("/")), "invalid relative name")
    path = root / name
    with directory(path.parent) as fd:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(path.name, flags, dir_fd=fd), "rb") as stream:
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode) and info.st_size <= LIMIT, name)
            data = stream.read(LIMIT + 1)
            require(len(data) == info.st_size, name)
    if digest is not None:
        require(hashlib.sha256(data).hexdigest() == digest, name)
    return data


def manifest(root, name, digest):
    # Never interpret file names from an unauthenticated manifest.
    entries = {}
    for line in read(root, name, digest).decode().splitlines():
        expected, filename = line.split("  ")
        require(filename not in entries, "duplicate manifest slot")
        read(root, filename, expected)
        entries[filename] = expected
    return entries


def inputs(root, physical, ident, compile_hash):
    run = json.loads(read(root, "source-run.json",
                          "693416b3565ea5582f1053307d34dd2cdcb7262dd349b18d8fd28adc8a8ad76b"))
    inventory = json.loads(read(root, "inventory.json",
                                "32be8362d43a25bc56c0582c0ea78f9bd52ed3e8b5551f4f23719f71acdb6650"))
    require(run["head_sha"] == physical["source_sha"] == inventory["source"] == ident["source_sha"] == PIN
            and run["id"] == physical["official_run"] == inventory["official_run"] == ident["official_run"] == 48423713607
            and run["conclusion"] == "success" and inventory["pdk"] == ident["pdk"], "source identity")
    require(physical["artifact_hashes"]["final/nl/tt_um_tripwire.nl.v"]
            == inventory["netlist_sha256"] == ident["netlist_sha256"], "netlist binding")
    commit = json.loads(read(root, "submission/tt_submission/commit_id.json",
                             "9a607c4b69e192ebdb924a3315d57c3610610250b5bdcbcf65902953c2e41d47"))
    pdk = json.loads(read(root, "submission/tt_submission/pdk.json",
                          "073c0106a38e13ebae26ec97a477faea6e7ff44a6f33b669ac3104c765c4e8b2"))
    require(commit["commit"] == PIN and pdk == ident["pdk"], "package binding")
    read(root, "submission/tt_submission/tt_um_tripwire.v", ident["netlist_sha256"])
    read(root, BUILD + "/compile.json", compile_hash)  # Never follow original paths.
    for mapping in (physical["physical_inputs"], ident["phase3_sources_sha256"], ident["software_inputs_sha256"]):
        for filename, digest in mapping.items():
            read(root, "candidate/" + filename, digest)
    for filename, digest in ident["model_hashes"].items():
        prefix = ("pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog/" if filename.startswith("sg13")
                  else "candidate/macro/RM_IHPSG13_1P_512x16_c2_bm_bist/")
        read(root, prefix + filename, digest)
    cache = json.loads(read(root, "candidate/test_internal/captures/manifest.json",
                            "c70d88298e5d1df7b082ffc180b6c31c7abc45cb080f8eb93d53f5651bcaba73"))
    for filename, item in cache["files"].items():
        read(root, "candidate/build/captures/" + filename, item["sha256"])


def cases(xml, row, measurements):
    doc = ET.fromstring(xml)
    require(doc.tag == "testsuites" and [n.tag for n in doc] == ["testsuite"], "suite structure")
    seen, excluded = {}, []
    for node in doc[0]:
        if node.tag == "property" and not len(node):
            continue
        require(node.tag == "testcase" and "status" not in node.attrib, "unexpected result")
        pair = [node.attrib["classname"], node.attrib["name"]]
        key = ".".join(pair)
        require(key not in seen and pair not in excluded, "duplicate ID")
        if pair in EXCLUDED:
            require(row["group"] == "memory" and [n.tag for n in node] == ["skipped"]
                    and not len(node[0]) and float(node.attrib["sim_time_ns"]) == 0, "RTL-only exclusion")
            excluded.append(pair)
        else:
            sim = float(node.attrib["sim_time_ns"])
            require(not len(node) and 0 < sim < float("inf"), "non-pass")
            seen[key] = {"sim_ns": sim, "wall_sec": float(node.attrib["time"])}
    require(excluded == row["excluded_rtl_only"] and len(seen) == row["count"]
            and set(seen) == {".".join(pair) for pair in row["passed"]} and seen == measurements,
            "case roster or measurements")


def group(root, row, run, ident):
    name = row["group"]
    xml = f"{BUILD}/results_{name}.xml"
    receipt = f"{BUILD}/receipt_{name}.json"
    bindings = {xml: run["xml_sha256"], receipt: run["receipt_sha256"], name + ".log": run["driver_log_sha256"]}
    if name in {"memory", "personalities"}:
        bindings[name + ".decoder"] = run["decoder_log_sha256"]
    seal = "".join(f"{d}  {p}\n" for p, d in bindings.items()).encode()
    require(read(root, name + ".sha256") == seal and read(root, name + ".exit") == b"0\n", "group seal or exit")
    for suffix, key in ((".began", "started_utc"), (".ended", "ended_utc")):
        require(read(root, name + suffix) == (run[key] + "\n").encode(), "group clock")
    read(root, name + ".log", run["driver_log_sha256"])
    decoder = read(root, name + ".decoder", run["decoder_log_sha256"])
    require(len(decoder.splitlines()) == run["sigrok_invocations"], "decoder count")
    actual = dict(row, xml_sha256=run["xml_sha256"])
    require(json.loads(read(root, receipt, run["receipt_sha256"])) == {"identity": ident, "results": actual},
            "unbound group")
    cases(read(root, xml, run["xml_sha256"]), row, run["test_ids"])
    return actual


def slots(root, total, groups):
    files = names(root)
    checkpoints = {f"phase3-local-{n}.{ext}" for n in SEALS if n <= total for ext in ("sha256", "json")}
    if total == 18:
        checkpoints.update({"phase3-local-5.json", "phase3-local-5.sha256"})  # ignored early checkpoint
    require({n for n in files if n.startswith("phase3-local-")} <= checkpoints, "unknown checkpoint")
    require(names(root / "build") == ({"phase3-replay", "full-suite"} if total == 28 else {"phase3-replay"}),
            "unknown build slot")
    if total == 28:
        require(names(root / "build/full-suite") == {"summary.json"}, "unknown summary slot")
    expected = {"compile.json", "identity.json"}
    for g in groups:
        expected.update({f"receipt_{g}.json", f"results_{g}.xml"})
    # The initial 18-case tree may still have the interrupted simulator scratch.
    sims = {18: {"captures", "peer", "metamorphic", "memory"}, 22: {"memory"}, 28: {"personalities"}}
    for extra in names(root / BUILD) - expected:
        require(extra in {"sim_" + s for s in sims[total]}
                and names(root / BUILD / extra) <= {"sim.vvp", "cmds.f"}, "unknown result slot")
    snapshot_dirs = {22: ("memory", 26), 28: ("personalities", 11)}
    allowed = {g + ".snapshots" for n, (g, _) in snapshot_dirs.items() if n <= total}
    if total == 18:
        allowed.add("memory.snapshots")  # ignored interrupted attempt
    require({n for n in files if n.endswith(".snapshots")} <= allowed, "unexpected snapshot group")
    for stage, (name, count) in snapshot_dirs.items():
        if total < stage:
            continue
        folder = root / (name + ".snapshots")
        require(names(folder) == {f"record-{i:04d}" for i in range(1, count + 1)}, "snapshot IDs")
        for key in names(folder):
            entries = names(folder / key)
            require(len(entries) == 6 and {"argv", "vendor", "stdout", "stderr", "returncode"} <= entries,
                    "unexpected record file")


def terminal(root, total):
    seal = manifest(root, "terminal.sha256", TERMINALS[total])
    recovery = manifest(root, "recovery.sha256", seal["recovery.sha256"])
    setup = manifest(root, "retry-setup.sha256", recovery["retry-setup.sha256"])
    require(read(root, "run.exit", seal["run.exit"]) == b"0\n"
            and read(root, "original.equal", seal["original.equal"]) == b"True\n"
            and seal["original-current.sha256"] == recovery["original-tree.sha256"], "terminal")
    if total == 28:
        prior = read(root, "prior-memory.sha256", seal["prior-memory-current.sha256"])
        require(f"{TERMINALS[22]}  ./terminal.sha256".encode() in prior.splitlines(), "unbound memory terminal")
        manifest(root, "finished.sha256", seal["finished.sha256"])
    return setup[BUILD + "/compile.json"]


def admit(initial, memory, final, reports, pin, backend):
    require(pin == PIN and backend == BACKEND, "wrong pin or backend")
    physical = json.loads(read(reports, "phase3_main_official_green_48423713607.json",
                               "7923172f9f3d5942323ecd6a31b06d942cb207f3fe796235d6ecf9eedcc8e067"))
    ref = json.loads(read(reports, "phase3_main_showcase_replay_48448054962.json",
                          "aab8dcd1abba4fd67324214ffd33325c62a000907b140a1921ad8cfce1760d68"))
    ident = ref["identity"]
    require(ref["functional_gate_level_only"] and ident["simulator"] == BACKEND and not ident["sdf_annotated"]
            and ident["rtl_only_exclusions"] == EXCLUDED and ident["selected_cases"] == ref["passed"] == 28
            and not ref["failed"] and not ref["selected_skips"], "scope")
    prior = {}
    for total, root in [(18, initial), (22, memory), (28, final)]:
        compile_hash = ("d231979cd51c5a9cd3a7e2a1de42d0b3d7b934308578cc03b10b1ed4bd67cc08"
                        if total == 18 else terminal(root, total))
        inputs(root, physical, ident, compile_hash)
        for stage, digest in SEALS.items():
            if stage < total:
                manifest(root, f"phase3-local-{stage}.sha256", digest)
        bindings = manifest(root, f"phase3-local-{total}.sha256", SEALS[total])
        name = f"phase3-local-{total}.json"
        record = json.loads(read(root, name, bindings[name]))
        groups = record["completed_groups"]
        pending = {k: v for k, v in COUNTS.items() if k not in groups}
        require(record["source"] == PIN and record["official_gds"] == 48423713607
                and record["reference_receipt"] == 48448054962 and not record["sdf_annotated"]
                and record["rtl_only_excluded"] == EXCLUDED and record["netlist_sha256"] == ident["netlist_sha256"]
                and json.loads(read(root, BUILD + "/identity.json", record["prepared_identity_sha256"])) == ident,
                "checkpoint identity")
        require(record["passed"] == total and set(groups) == set(COUNTS) - set(pending)
                and record["remaining_groups"] == pending and sum(pending.values()) == 28 - total
                and all(groups.get(k) == v for k, v in prior.items()), "checkpoint continuity")
        slots(root, total, groups)
        actual = [group(root, row, groups[row["group"]], ident) for row in ref["groups"] if row["group"] in groups]
        prior = groups
    summary = json.loads(read(final, "build/full-suite/summary.json",
                              "e9fc260e3daf4279c7b5f3577139152be8616458affc1598bbb93e4d92731660"))
    require(summary == dict(ref, groups=actual), "official aggregate mismatch")
    return {"status": "HISTORICAL_MATCH", "source": PIN, "backend": BACKEND, "groups": COUNTS,
            "historical_passed": 28, "scope": "historical port-only functional showcase", "excluded": EXCLUDED,
            "current_branch_credit": False, "sdf_annotated": False, "signoff": False, "seals": SEALS}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for flag in ("initial", "memory", "final", "reports"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--pin", required=True)
    parser.add_argument("--backend", required=True)
    args = parser.parse_args()
    try:
        result = admit(**vars(args))
    except (OSError, ValueError, KeyError, ET.ParseError) as exc:
        print(json.dumps({"status": "BLOCKED", "current_branch_credit": False,
                          "reason": str(exc) if type(exc) is ValueError else type(exc).__name__}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
