"""Read-only coverage matrix for three explicitly admitted local archives."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
from xml.etree import ElementTree as ET

import digital_gaps as gaps

VERSION = "tripwire.coverage.v1"
KIT = "905508c293cb620b6443f462c261f157324c5432"
PINS = {
    "smoke": ("SHA256SUMS", "4b9678bc0b1a657d965c9801949988d9953b9329b139c9516a58885e9972e4f1"),
    "fast": ("TERMINAL.sha", "a4977544dd5906fd71b2b84a6b42bbd6f520dce46d7e0de3003b9890bcf1b71f"),
    "gaps": ("release/SHA256SUMS", "cef0d711a20ea261f50b56d0a414e28dcbefd37a15090de1093b914ab73aa73b"),
}
CAPTURE = tuple(("tools.kernels.tests.test_capture_replay",
                 f"test_original_recording_matches_independent_decoder[{x}]") for x in ("uart", "i2c", "spi"))
FABRIC = tuple(f"{mode}-{spacing}" for mode in ("block", "tap") for spacing in (3, 4, 8))
BACKENDS = ("tripsim", "icarus", "verilator")
SAFE = re.compile(r"[A-Za-z0-9._/-]+")
CHECK = re.compile(r"[0-9a-f]{64}")
INVOCATIONS = {"smoke": "41359c37ea3934b71fea69099df40163", "fast": "44f7256a00d9cd6641efd143672fd0d5"}
# Fixed bins. Contextual rows with no evidence group never enter the scored denominator.
ROWS = (
    ("PKG-GEN", "Pinned source generator command completes", "smoke", "covered", "generator", "Command only; not behavioral coverage."),
    ("PKG-AUDIT", "Standalone pinned repository audit completes", "smoke", "covered", "repo-audit", "Not the maintained historical-fixture test batch."),
    ("CAP-UART", "One original UART recording replays against independent decode", "fast", "covered", CAPTURE[0], "One named recording."),
    ("CAP-I2C", "One original I²C recording replays against independent decode", "fast", "covered", CAPTURE[1], "One named recording."),
    ("CAP-SPI", "One original SPI recording replays against independent decode", "fast", "covered", CAPTURE[2], "One named recording."),
    *((f"FAB-{n.upper()}", f"Isolated HOST_IN schedule {n} matches the frozen oracle", "fast", "covered", n,
       "Three observations of one schedule; not three distinct bins or whole-chip behavior.") for n in FABRIC),
    ("GAP-MIX", "Named mixed UART/SPI overlap, hold, ordered delivery/loss and recovery", "gaps", "covered",
     ("test_digital_mixed", gaps.ROWS["mixed"][2][0][0]), "Three epochs, 192 clocks each, six pad decoder observations; nine oracle controls are not additional cases."),
    ("GAP-I2C", "Named warm reset during target-owned ACK, guarded readdress and readback", "gaps", "covered",
     ("test_digital_i2c_recovery", gaps.ROWS["warm-i2c"][2][0][0]), "Test asserts release and no stale host token; log binds guarded ACK and A6/5B. Not generic reset-free recovery."),
    ("GAP-SRAM", "Named external lane store/read/HOST_OUT, guard and fresh reset-epoch check", "gaps", "covered",
     ("test_digital_sram_return", gaps.ROWS["sram-return"][2][0][0]), "Five scored writes, pending event checked separately; not retention."),
    ("CTRL-SRAM", "Suppressed-store firmware control rejects completion without memory write", "gaps", "covered",
     ("test_digital_sram_return", gaps.ROWS["sram-return"][2][1][0]), "Sensitivity control, not a positive requirement bin or broad mutation coverage."),
    ("SYS-FABRIC", "End-to-end multi-master fairness", "fast", "partial", list(FABRIC), "Related producer/two-subscriber study only; no fairness claim or arbiter saturation test."),
    ("SYS-PERF", "Sustained throughput, latency and overflow envelope", "gaps", "partial", "GAP-MIX", "Named bounded overlap/loss observation only; no sustained denominator or performance envelope."),
    ("SYS-RESET", "Reset-free recovery across protocol failures", None, "untested", None, "Warm I²C is a reset-based witness, not evidence for this gate."),
    ("SYS-RETENTION", "Active SRAM retention across reset", None, "untested", None, "Named SRAM test explicitly reinitializes; no retention inference."),
    ("SYS-REG", "Full digital regression and parameter/seed closure", None, "untested", None, "Not run by the scoped smoke/fast/gaps archives."),
    ("NATIVE-STRESS", "Native historical lockstep and official continuous acceptance", None, "excluded", None, "Separate admitted native history: 4.7M total over 20 seeds, disjoint lengths; not continuous or official 20×5M acceptance."),
    ("NATIVE-STRUCT", "Structural and whole-chip formal coverage", None, "excluded", None, "Separate history of scoped first-consumer LEC; no full-chip equivalence or coverage credit in this report."),
    ("PHYS", "Timing, SDF, power and physical signoff", None, "excluded", None, "Separate toolchain, artifacts and admission gates; this matrix does not evaluate them."),
)


def demand(ok, why):
    if not ok:
        raise ValueError(why)


def unique(pairs):
    result = {}
    for k, v in pairs:
        demand(k not in result, f"duplicate JSON key {k}")
        result[k] = v
    return result


def load(blob):
    return json.loads(blob, object_pairs_hook=unique,
                      parse_constant=lambda value: demand(False, f"invalid constant {value}"))


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def read(root, rel, cap=16*1024*1024):
    p = PurePosixPath(rel)
    demand(bool(SAFE.fullmatch(rel)) and not p.is_absolute() and all(x not in (".", "..") for x in p.parts)
           and p.as_posix() == rel, f"invalid artifact path: {rel}")
    f = root
    for part in p.parts:
        f /= part
        demand(not f.is_symlink(), f"symlink artifact: {rel}")
    with os.fdopen(os.open(f, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as h:
        s = os.fstat(h.fileno())
        demand(stat.S_ISREG(s.st_mode) and 0 < s.st_size <= cap, f"invalid artifact size or kind: {rel}")
        data = h.read(cap+1)
    demand(len(data) == s.st_size, f"artifact changed while reading: {rel}")
    return data


def matched(blob, pin, label):
    demand(type(pin) is str and CHECK.fullmatch(pin) and sha(blob) == pin, f"artifact digest drift: {label}")
    return blob


def archive(root, which):
    manifest, pin = PINS[which]
    raw = matched(read(root, manifest), pin, manifest)
    base = root/PurePosixPath(manifest).parent
    out = {}
    for line in raw.decode("ascii").splitlines():
        h, path = line.split("  ", 1)
        demand(path not in out, f"duplicate manifest entry: {path}")
        out[path] = matched(read(base, path), h, path)
    return out


def zero(n):
    return type(n) is int and n == 0


def eq(actual, expected, label):
    demand(json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True), label)


def junit(blob, cases, seed=None, module_path=None):
    doc = ET.fromstring(blob)
    demand(doc.tag == "testsuites" and len(doc) == 1 and doc[0].tag == "testsuite", "bad suite root")
    rows = list(doc.iter("testcase"))
    eq([list((r.get("classname"), r.get("name"))) for r in rows], [list(v) for v in cases], "wrong/duplicate case")
    demand(all(not len(r) for r in rows), "fail/error/skip or unexpected XML testcase content")
    if seed is not None:
        eq([p.attrib for p in doc.iter("property")], [{"name": "random_seed", "value": seed}], "wrong seed")
    if module_path is not None:
        demand(all(r.get("file") == module_path for r in rows), "wrong source path")
    return rows


def check_suite(root, which):
    items = archive(root, which)
    pre = "smoke/" if which == "smoke" else "output/"
    report = load(items[pre+"suite.json"])
    plan = report["plan"]
    eq([report["schema"], report["invocation"], report["status"], plan["kit_base"],
        plan["logical_revision"], plan["profile"], plan["no_signoff"], report["stock_exact_cases"]],
       ["tripwire.suite.result.v1", INVOCATIONS[which], "pass", KIT, gaps.BASE, which, True, which == "fast"],
       "stock report profile or binding drift")
    lanes = ["generator", "repo-audit"] + (["capture-oracle", "fabric-v2"] if which == "fast" else [])
    demand(zero(report["child_exit"]) and set(report["lane_results"]) == set(lanes), "stock child or lanes incomplete")
    for row in report["lane_results"].values():
        demand(row["status"] == "pass" and zero(row["exit_code"]), "nonpassing lane")
    stockpath = pre+"stock/"
    raw = items[stockpath+"receipt.json"] if which == "fast" else read(root, stockpath+"receipt.json")
    stock = load(matched(raw, report["stock_receipt_sha256"], "stock receipt"))
    eq([stock["status"], stock["commit"], stock["tree"]], ["pass", gaps.BASE, gaps.TREE], "source or status")
    for n in ("generator", "repo-audit"):
        lane = stock["lanes"][n]
        demand(lane["status"] == "pass" and zero(lane["exit_code"]) and lane["log"] == f"{n}.log", "command lane mismatch")
        if which == "smoke":
            # Smoke's live summary binds the receipt, but the stock command lane does not hash its log.
            read(root, stockpath+lane["log"])
    if which == "fast":
        demand(items["exit"] == b"0\n", "nonzero retained stock exit")
        eq(plan["capture_cases"], CAPTURE, "capture mapper mismatch")
        eq(stock["required_cases"], CAPTURE, "stock capture roster mismatch")
        eq(plan["fabric"]["cases"], FABRIC, "fabric mapper mismatch")
        cap = stock["lanes"]["capture-oracle"]
        counts = {"tests": 3, "errors": 0, "failures": 0, "skipped": 0}
        eq(cap["junit_counts"], counts, "capture counts")
        eq(report["lane_results"]["capture-oracle"]["junit_counts"], counts, "outer capture counts")
        capture = matched(items[stockpath+"capture.xml"], cap["junit_sha256"], "capture XML")
        junit(capture, CAPTURE)
        fabric(root, items, stockpath)
    return {"archive_manifest_sha256": PINS[which][1], "invocation": report["invocation"], "state": "verified-retained"}


def fabric(root, items, pre):
    nested = pre+"fabric/replay/"
    receipt = load(items[nested+"receipt.json"])
    demand(receipt["revision"] == gaps.BASE and receipt["tree"] == gaps.TREE, "nested fabric provenance")
    demand(set(receipt["lanes"]) == set(BACKENDS), "fabric backend inventory")
    for name in BACKENDS:
        lane = receipt["lanes"][name]
        files = {"graded.json", "samples.json"}
        if name != "tripsim":
            files |= {"results.xml", "runtime.json", "run.log"}
        eq(lane["cases"], len(FABRIC), "fabric mapper count")
        demand(set(lane["hashes"]) == files, "nested artifact inventory")
        payload = {f: matched(read(root, nested+name+"/"+f), lane["hashes"][f], f) for f in sorted(files)}
        actual = load(payload["graded.json"])
        demand(type(actual) is dict and set(actual) == set(FABRIC), "fabric grade case alias inventory")
        samples = load(payload["samples.json"])
        demand(type(samples) is dict and set(samples) == set(FABRIC), "fabric sample case alias inventory")
        for case, stream in samples.items():
            eq([sample["cycle"] for sample in stream], list(range(10)), f"fabric {case} cycle denominator")
        if name != "tripsim":
            # Historical paths stay attached to their original case and need not exist on this host.
            row, = junit(payload["results.xml"], [("observe_native", "observe_drained_routes")], gaps.SEED)
            demand((row.get("file") or "").endswith("/kit/test_internal/verification_kit/real_trace/observe_native.py")
                   and row.get("sim_time_ns") == "1660.0", "fabric XML source/time")


MIX = [
    ("overlap-control", [49], [150], [[0,49],[2,150]], [], 0),
    ("held-output", [97,114,131,148,165,182], [105], [[0,97],[0,114],[2,105]], [131,148,165,182], 1),
    ("recovery", [199], [90], [[0,199],[2,90]], [], 0),
]
I2C_MARKERS = ("WARM_I2C_RECOVERY pre_reset=active_address_ACK reset_release=8 halted_release=12 "
               "old_address=NACK new_address=ACK data=A6,5B negative_oracle_controls=2",)
SRAM_MARKERS = ("SRAM top positive reset_epoch=1 exact_lane_stores=3 two_word_host_override=checked",
                "SRAM top boundary: pending completion before reset, then status empty in next epoch",
                "SRAM top positive reset_epoch=2 exact_lane_stores=2 two_word_host_override=checked",
                "SRAM top negative control: completion alone rejected; unchanged initialized word detected")


def markers(log, expected):
    demand(all(log.count(x) == 1 for x in expected) and
           sorted(log.index(x) for x in expected) == [log.index(x) for x in expected],
           "missing, duplicate or reordered diagnostic markers")


def mixed(ledger):
    expected = [dict(id=n, pad_trace=n+".json", uart_input=u, spi_input=s, host_tokens=t,
                     uart_not_delivered=lost, uart_overrun=o, overlap_clocks=192, negative_controls=3)
                for n,u,s,t,lost,o in MIX]
    eq(ledger, expected, "mixed data/order/loss/controls")


def check_gaps(root):
    items = archive(root, "gaps")
    report = load(items["report.json"])
    eq([report["version"], report["seed"], report["logical_commit"], report["logical_tree"], report["status"]],
       [1, gaps.SEED, gaps.BASE, gaps.TREE, "pass"], "digital gaps report identity")
    demand(items["exit"] == b"0\n" and list(report["lanes"]) == list(gaps.ROWS), "wrong integrated exit/roster")
    for name, (module, cap, cases, pin) in gaps.ROWS.items():
        row = report["lanes"][name]
        eq([row["status"], row["module"], row["cases"], row["approved_individual_receipt"],
            row["fixture_sha256"], row["source"]["commit"], row["source"]["tree"], row["source"]["blobs"]],
           ["pass", module, cases, pin, gaps.FIXTURES[module+".py"], gaps.BASE, gaps.TREE, 852], "gap case/source binding")
        run = row["simulation"]
        demand(zero(run["exit"]) and run["timeout"] is False and 0 < run["elapsed_s"] <= cap, "gap runtime")
        where = f"replay-2/{name}/"
        result = matched(read(root, where+"results.xml"), row["xml_sha256"], name)
        demand(result == items[name+".xml"], "integrated archived XML copy mismatch")
        bound = [part for part in run["command"] if part.startswith("COCOTB_RESULTS_FILE=")]
        demand(len(bound) == 1 and bound[0].endswith("/"+where+"results.xml"), "gap command XML scope")
        prefix = bound[0].removeprefix("COCOTB_RESULTS_FILE=").removesuffix("results.xml")
        module_path = prefix + ("" if name == "mixed" else "source/test/") + module+".py"
        cases_in = junit(result, [(module, case) for case,_ in cases], gaps.SEED, module_path)
        eq([r.get("sim_time_ns") for r in cases_in], [duration for _,duration in cases], "gap sim-time roster")
        log = matched(read(root, where+"sim.log"), run["log_sha256"], "gap simulation log").decode()
        if name == "mixed":
            decode = row["decode"]
            demand(zero(decode["exit"]) and decode["timeout"] is False and 0 < decode["elapsed_s"] <= 70, "independent decoder failed")
            proof = matched(read(root, where+"decode.log"), decode["log_sha256"], "independent decode summary")
            demand(proof == items["mixed-decode-summary.log"], "decoder summary copy mismatch")
            required = {"mixed-ledger.json"} | {n+ext for n,*_ in MIX
                        for ext in (".json", ".vcd", ".uart.decode", ".spi.decode")}
            demand(set(row["decode_files"]) == required, "mixed archive incomplete")
            evidence = {f: matched(read(root, where+f), row["decode_files"][f], f) for f in sorted(required)}
            mixed(load(evidence["mixed-ledger.json"]))
        else:
            markers(log, I2C_MARKERS if name == "warm-i2c" else SRAM_MARKERS)
    return {"archive_manifest_sha256": PINS["gaps"][1], "state": "verified-retained"}


def evaluate(paths):
    results = {}
    for group in PINS:
        if group not in paths:
            results[group] = {"state": "unverified", "reason": "explicit local archive not supplied"}
            continue
        try:
            root = paths[group].absolute()
            demand(root.resolve(strict=True) == root and root.is_dir(), "archive root must be a real path")
            results[group] = check_gaps(root) if group == "gaps" else check_suite(root, group)
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError, AttributeError, IndexError) as exc:
            results[group] = {"state": "unverified", "reason": str(exc)}
    matrix = []
    for key, req, group, status, case, detail in ROWS:
        admitted = group and results[group]["state"] == "verified-retained"
        matrix.append(dict(id=key, requirement=req, evidence=group, case=case,
                           status=("unverified" if group and not admitted else status), detail=detail,
                           denominator=key != "CTRL-SRAM" and status == "covered"))
    expected = sum(row["denominator"] for row in matrix)
    verified = sum(r["denominator"] and r["status"] == "covered" for r in matrix)
    return {"schema": VERSION, "scope": "admitted retained local evidence, not fresh execution",
            "source_commit": gaps.BASE, "source_tree": gaps.TREE, "kit_base": KIT,
            "archive_status": results, "matrix": matrix,
            "scoped_claim_rows": {"verified": verified, "total": expected, "chip_coverage_percent": None},
            "reason": "Denominator counts explicit positive assertions, not RTL branches, protocol permutations, or tests.",
            "status": "verified-retained" if verified == expected else "unverified"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for lens in PINS:
        ap.add_argument("--"+lens, type=Path)
    ap.add_argument("--format", choices=("json", "text"), default="json")
    args = ap.parse_args()
    report = evaluate({group: getattr(args, group) for group in PINS if getattr(args, group)})
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        counts = report["scoped_claim_rows"]
        print(f"{VERSION}: {counts['verified']}/{counts['total']} fixed-scope claim rows; no chip-wide percentage.")
        for group, evidence in report["archive_status"].items():
            print(f"{group}: {evidence['state']} {evidence.get('reason', '')}".rstrip())
        for row in report["matrix"]:
            print(f"{row['id']}: {row['status']} | {row['requirement']} | {row['detail']}")
    return 0 if report["status"] == "verified-retained" else 2


if __name__ == "__main__":
    raise SystemExit(main())
