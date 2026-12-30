"""Validate Issue #34 candidate configs against LibreLane Classic schema and PDK Liberty."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys


def load_lib_cells(pdk_root: pathlib.Path) -> set[str]:
    lib = (
        pdk_root
        / "ihp-sg13cmos5l"
        / "libs.ref"
        / "sg13cmos5l_stdcell"
        / "lib"
        / "sg13cmos5l_stdcell_slow_1p08V_125C.lib"
    )
    if not lib.is_file():
        raise FileNotFoundError(f"Missing Liberty file: {lib}")
    text = lib.read_text(encoding="utf-8", errors="replace")
    return set(re.findall(r"^\s*cell\s*\(\"?([A-Za-z0-9_]+)\"?\)", text, re.M))


def get_schema_keys() -> dict[str, dict]:
    """Extract every config variable accepted by LibreLane's Classic flow."""
    from librelane.flows.classic import Classic

    keys: dict[str, dict] = {}
    for var in getattr(Classic, "config_vars", []):
        keys[var.name] = {"type": str(var.type), "units": getattr(var, "units", None), "default": var.default}
    for step_cls in Classic.Steps:
        for var in getattr(step_cls, "config_vars", []):
            keys[var.name] = {"type": str(var.type), "units": getattr(var, "units", None), "default": var.default}
    for mod_name, attr_name in (
        ("librelane.config.flow", "universal_flow_config_variables"),
        ("librelane.config.universal", "universal_config_variables"),
        ("librelane.flows.flow", "universal_flow_config_variables"),
    ):
        try:
            mod = __import__(mod_name, fromlist=[attr_name])
            for var in getattr(mod, attr_name, []):
                keys[var.name] = {"type": str(var.type), "units": getattr(var, "units", None), "default": var.default}
        except Exception:
            pass
    # Fallback: add resolved keys from an instantiated Classic flow if any remain missing.
    try:
        from librelane.config.variable import Variable
        if hasattr(Classic, "get_all_config_variables"):
            for var in Classic.get_all_config_variables():
                if isinstance(var, Variable):
                    keys[var.name] = {"type": str(var.type), "units": getattr(var, "units", None), "default": var.default}
    except Exception:
        pass
    return keys


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--candidates", default="scripts/issue34/candidates.json")
    ap.add_argument("--base-config", default="src/config.json")
    ap.add_argument("--pdk-root", default="/home/runner/pdk")
    ap.add_argument("--output", default="build/issue34_schema_report.json")
    ap.add_argument("--offline", action="store_true", help="Skip LibreLane/PDK imports for local unit tests")
    args = ap.parse_args()

    spec = json.loads(pathlib.Path(args.candidates).read_text(encoding="utf-8"))
    base_cfg = json.loads(pathlib.Path(args.base_config).read_text(encoding="utf-8"))
    report: dict = {"candidates": {}, "errors": [], "notes": []}

    # Static honesty checks (always run).
    target = spec["target"]
    if abs(target["required_clock_uncertainty_ns"] - 0.25) > 1e-9:
        report["errors"].append("required_clock_uncertainty_ns must stay 0.25 ns")
    for name, c in spec["candidates"].items():
        ov = c["config_override"]
        for forbidden in ("SETUP_VIOLATION_CORNERS", "HOLD_VIOLATION_CORNERS", "PNR_SDC_FILE", "SIGNOFF_SDC_FILE", "CLOCK_UNCERTAINTY_CONSTRAINT"):
            if forbidden in ov:
                report["errors"].append(f"{name}: forbidden key {forbidden} (breaks apples-to-apples signoff)")
        merged = {**base_cfg, **ov}
        if merged.get("CLOCK_PERIOD") != target["target_period_ns"]:
            report["errors"].append(f"{name}: CLOCK_PERIOD mismatch")
        report["candidates"][name] = {"override_keys": sorted(ov.keys()), "merged_period_ns": merged.get("CLOCK_PERIOD")}

    if not args.offline:
        pdk_root = pathlib.Path(args.pdk_root)
        cells = load_lib_cells(pdk_root)
        a221_variants = sorted(c for c in cells if c.startswith("sg13cmos5l_a221oi"))
        report["a221oi_variants"] = a221_variants
        if "sg13cmos5l_a221oi_1" not in cells:
            report["errors"].append("sg13cmos5l_a221oi_1 not found in Liberty")
        if len(a221_variants) <= 1:
            report["notes"].append(f"Only {a221_variants} exists in stdcell Liberty; excluding it forces gate decomposition.")

        schema = get_schema_keys()
        report["schema_key_count"] = len(schema)
        interesting = sorted(
            k for k in schema
            if any(tok in k for tok in ("RESIZER", "LAYERS_RC", "VIAS_R", "HOLD", "SETUP", "CTS_DELAY", "EXTRA_EXCLUDED", "MAX_TRANSITION", "MAX_FANOUT", "ALLOW_SETUP"))
        )
        report["relevant_schema_vars"] = {k: {kk: str(vv) for kk, vv in schema[k].items()} for k in interesting}

        for name, c in spec["candidates"].items():
            ov = c["config_override"]
            unknown = sorted(k for k in ov if k not in schema)
            if unknown:
                report["errors"].append(f"{name}: unknown LibreLane Classic key(s): {unknown}")
            # Verify optional allow-setup-violations flags exist and report defaults.
            report["candidates"][name]["unknown_keys"] = unknown

    out_path = pathlib.Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"errors": report["errors"], "notes": report["notes"], "a221oi_variants": report.get("a221oi_variants")}, indent=2))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
