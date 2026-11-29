"""Offline physical analysis CLI for actual DEF/SPEF/native artifacts.

Example: python -m pdforge.physical_analysis archive ARCHIVE --sha256 SHA
--corner nom_slow_1p08V_125C --native-dir pdforge/.local/physical-artifact-RUN
"""
import argparse
import json
from pathlib import Path
import re
import sys
import uuid
import zipfile

from .core.diagnostics import parse_sta
from .core.evidence import ROOT, inside, sha, workspace
from .core.physical_analysis import (
    analyze_paths, compare_native_inventory, macro_context, map_yosys_origins,
    parse_congestion, parse_def, parse_lef, parse_spef,
)


def analyze(timing_path, def_path, spef_path, corner, stage="extracted", sta_unit=None,
            lef_paths=(), synthesis_path=None, module=None, congestion_path=None,
            native_directory=None, bin_um=100.):
    """Execute a selected-cone analysis and retain evidence, not opaque counts."""
    timing = parse_sta(timing_path, stage, corner, sta_unit)
    failing = [p for p in timing["paths"] if p["slack_ns"] < 0]
    instances = {t["pin"].rsplit("/", 1)[0] for p in failing for t in p["transitions"]
                 if t.get("phase") == "data" and "/" in t["pin"]}
    nets = {n["name"] for p in failing for n in p["nets"] if n.get("phase") == "data"}
    # Full placement retention is needed only when validating the complete native
    # inventory or finding masters from independently supplied macro LEFs.
    retain_instances = None if lef_paths or native_directory else instances
    geometry = parse_def(def_path, stage, selected_nets=nets,
                         selected_instances=retain_instances, include_special=True)
    parasitics = parse_spef(spef_path, stage, corner, selected_nets=nets,
                           retain_networks=True) if spef_path and nets else None
    result = analyze_paths(timing, geometry, parasitics, bin_um=bin_um)
    result["summary"] = {
        "reported_paths": len(timing["paths"]), "failing_paths": len(failing),
        "worst_reported_slack_ns": timing["worst_reported_slack_ns"],
        "def_inventory": geometry["section_counts"],
        "placement_status_counts": geometry["placement_status_counts"],
        "selected_data_instances": len(instances), "selected_data_nets": len(nets),
        "matched_data_instances": len(instances - set(result["missing_instances"])),
        "matched_data_nets": len(nets - set(result["missing_nets"])),
        "spef_network_inventory": parasitics["network_count"] if parasitics else None,
        "missing_parasitic_nets": parasitics["missing_selected_nets"] if parasitics else sorted(nets),
        "scope": "Reported failing paths only; no complete-design timing or physical qualification inferred",
    }
    if lef_paths:
        result["macro_context"] = macro_context(geometry, [parse_lef(p) for p in lef_paths])
    if synthesis_path:
        result["source_mapping"] = map_yosys_origins(synthesis_path, nets, module=module or geometry["design"])
    if congestion_path:
        result["congestion"] = parse_congestion(congestion_path, "global_route")
        result["congestion"]["association"] = "Earlier global-route/repair log; not inferred to be final detailed-route congestion"
    if native_directory:
        native = Path(native_directory)
        result["native_inventory_comparison"] = compare_native_inventory(
            geometry, native / "instances.tsv", native / "nets.tsv", native / "physical_result.json")
    return result


def analyze_archive(archive, expected_sha256, corner, *, stage="extracted", timing_member=None,
                    def_member=None, spef_member=None, synthesis_member=None, congestion_member=None,
                    lef_paths=(), native_directory=None, output_directory=None,
                    max_selected_bytes=200_000_000, sta_unit=None):
    """Bounded extraction into new owned scratch; no archive path becomes a write path."""
    archive = Path(archive)
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256) or sha(archive) != expected_sha256:
        raise ValueError("Archive hash/provenance mismatch")
    workspace()
    if output_directory is None:
        output_directory = ROOT / "pdforge/.local/geometry/replays" / str(uuid.uuid4())
    output = Path(output_directory).resolve()
    if not output.is_relative_to(ROOT / "pdforge/.local") or output.exists():
        raise ValueError("Analysis extraction requires a new directory in pdforge/.local")
    inside(ROOT, str(output.relative_to(ROOT)))
    output.mkdir(parents=True)
    with zipfile.ZipFile(archive) as bundle:
        names = bundle.namelist()

        def choose(explicit, filters, required=True):
            if explicit is not None:
                if names.count(explicit) != 1:
                    raise ValueError("Missing/ambiguous selected archive member: " + explicit)
                return explicit
            for predicate in filters:
                candidates = [n for n in names if predicate(n)]
                if len(candidates) == 1:
                    return candidates[0]
                if len(candidates) > 1:
                    raise ValueError("Ambiguous physical artifact selection; provide an explicit member")
            if required:
                raise ValueError("Required native physical artifact missing")
            return None

        selected = {
            "timing.rpt": choose(timing_member, [lambda n: "stapostpnr/" + corner + "/max.rpt" in n,
                                                lambda n: n.endswith("/" + corner + "/max.rpt")]),
            "layout.def": choose(def_member, [lambda n: "/physical/final/def/" in n and n.endswith(".def"),
                                              lambda n: "/final/def/" in n and n.endswith(".def")]),
            "parasitics.spef": choose(spef_member, [lambda n: "/final/spef/" in n and n.endswith(".spef")], False),
            "synthesis.json": choose(synthesis_member, [lambda n: "yosys-synthesis/" in n and n.endswith(".nl.v.json")], False),
            "routing.log": choose(congestion_member, [lambda n: n.endswith("/openroad-resizertimingpostgrt.log"),
                                                       lambda n: n.endswith("/openroad-globalrouting.log")], False),
        }
        if sum(bundle.getinfo(name).file_size for name in selected.values() if name) > max_selected_bytes:
            raise ValueError("Selected physical artifact byte budget exhausted")
        provenance = {}
        for local_name, member in selected.items():
            if member is None:
                continue
            info = bundle.getinfo(member)
            if info.is_dir() or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Selected member is not a regular artifact")
            target = output / local_name
            remaining = info.file_size
            with bundle.open(info) as source, target.open("xb") as destination:
                while data := source.read(min(1_048_576, remaining + 1)):
                    remaining -= len(data)
                    if remaining < 0:
                        raise ValueError("Decompressed artifact exceeded declared size")
                    destination.write(data)
            if remaining:
                raise ValueError("Selected artifact was truncated")
            provenance[local_name] = {"member": member, "sha256": sha(target), "bytes": info.file_size}
    result = analyze(output / "timing.rpt", output / "layout.def",
                     output / "parasitics.spef" if selected["parasitics.spef"] else None,
                     corner, stage, sta_unit=sta_unit, lef_paths=lef_paths,
                     synthesis_path=output / "synthesis.json" if selected["synthesis.json"] else None,
                     congestion_path=output / "routing.log" if selected["routing.log"] else None,
                     native_directory=native_directory)
    result["archive_provenance"] = {"path": str(archive.resolve()), "sha256": expected_sha256,
        "selected_artifacts": provenance, "scratch_directory": str(output),
        "corner_association": "Caller-supplied STA scenario; wire/cell corner relationship requires the flow manifest"}
    (output / "analysis.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("def", help="Read actual DEF placement and routed centerlines")
    p.add_argument("path"); p.add_argument("--stage", required=True)
    p.add_argument("--net", action="append"); p.add_argument("--instance", action="append")
    p.add_argument("--include-special", action="store_true")
    p = sub.add_parser("spef", help="Read detailed extracted resistance/capacitance with units")
    p.add_argument("path"); p.add_argument("--stage", required=True); p.add_argument("--corner", required=True)
    p.add_argument("--net", action="append"); p.add_argument("--retain-networks", action="store_true")
    p = sub.add_parser("congestion", help="Read native per-layer demand/capacity/overflow chronology")
    p.add_argument("path"); p.add_argument("--stage", required=True)
    p = sub.add_parser("join", help="Join actual STA paths to DEF/SPEF/LEF/native evidence")
    p.add_argument("timing"); p.add_argument("--def", dest="def_path", required=True)
    p.add_argument("--spef"); p.add_argument("--stage", required=True); p.add_argument("--corner", required=True)
    p.add_argument("--sta-unit", choices=("ns", "ps", "us")); p.add_argument("--synthesis-json")
    p.add_argument("--lef", action="append", default=[]); p.add_argument("--congestion-log")
    p.add_argument("--native-dir"); p.add_argument("--bin-um", type=float, default=100)
    p = sub.add_parser("archive", help="Hash-check and analyze a bounded set of actual flow artifacts")
    p.add_argument("path"); p.add_argument("--sha256", required=True); p.add_argument("--corner", required=True)
    p.add_argument("--stage", default="extracted"); p.add_argument("--native-dir")
    p.add_argument("--sta-unit", choices=("ns", "ps", "us"))
    p.add_argument("--lef", action="append", default=[])
    for member in ("timing", "def", "spef", "synthesis", "congestion"):
        p.add_argument("--" + member + "-member")
    args = parser.parse_args(argv)
    try:
        if args.command == "def":
            result = parse_def(args.path, args.stage, args.net, args.instance, args.include_special)
        elif args.command == "spef":
            result = parse_spef(args.path, args.stage, args.corner, args.net, args.retain_networks)
        elif args.command == "congestion":
            result = parse_congestion(args.path, args.stage)
        elif args.command == "join":
            result = analyze(args.timing, args.def_path, args.spef, args.corner, args.stage, args.sta_unit,
                args.lef, args.synthesis_json, congestion_path=args.congestion_log,
                native_directory=args.native_dir, bin_um=args.bin_um)
        else:
            result = analyze_archive(args.path, args.sha256, args.corner, stage=args.stage,
                timing_member=args.timing_member, def_member=args.def_member, spef_member=args.spef_member,
                synthesis_member=args.synthesis_member, congestion_member=args.congestion_member,
                lef_paths=args.lef, native_directory=args.native_dir, sta_unit=args.sta_unit)
        print(json.dumps(result, indent=2, allow_nan=False))
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile) as error:
        print(json.dumps({"error": str(error)}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
