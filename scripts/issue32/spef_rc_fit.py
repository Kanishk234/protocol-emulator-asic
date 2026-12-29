#!/usr/bin/env python3
"""IEEE 1481 SPEF parser, ODB wirelength joiner, and stratified RC fitter for Issue #32.

Strictly read-only offline analysis. Handles dynamic *R_UNIT / *C_UNIT / *T_UNIT
headers, *NAME_MAP lookup, ground vs. coupling capacitance separation, separate
-signal vs. -clock fits, and a deterministic stratified 80/20 holdout split.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

# SI conversion factors relative to Ohm and Farad (we report Ohm/um and fF/um).
_R_SCALE_TO_OHM = {"OHM": 1.0, "KOHM": 1e3, "MOHM": 1e6}
_C_SCALE_TO_FF = {"FF": 1.0, "PF": 1e3, "NF": 1e6, "UF": 1e9, "F": 1e15}
_T_SCALE_TO_NS = {"PS": 1e-3, "NS": 1.0, "US": 1e3, "MS": 1e6, "S": 1e9}

_UNIT_RE = re.compile(r"^\*([RCTL])_UNIT\s+([0-9.eE+-]+)\s+(\S+)\s*$")
_NAME_MAP_RE = re.compile(r"^\*(\d+)\s+(\S+)\s*$")
_DNET_RE = re.compile(r"^\*D_NET\s+(\S+)\s+([0-9.eE+-]+)\s*$")


def _unescape_spef_name(name: str) -> str:
    """Unescape common IEEE 1481 backslash escapes without altering hierarchy slashes."""
    out: list[str] = []
    i = 0
    n = len(name)
    while i < n:
        if name[i] == "\\" and i + 1 < n and name[i + 1] in "[]/:.$\\":
            out.append(name[i + 1])
            i += 2
        else:
            out.append(name[i])
            i += 1
    return "".join(out)


def _normalize_net_key(name: str) -> str:
    """Canonical key for joining SPEF net names with OpenROAD ODB net names."""
    s = _unescape_spef_name(name.strip())
    if s.startswith("\\"):
        s = s[1:]
    return s


def _parse_unit_line(kind: str, val_str: str, unit_str: str) -> tuple[float, str]:
    val = float(val_str)
    unit_u = unit_str.upper()
    if kind == "R":
        if unit_u not in _R_SCALE_TO_OHM:
            raise ValueError(f"Unsupported *R_UNIT: {val_str} {unit_str}")
        return val * _R_SCALE_TO_OHM[unit_u], f"{val_str} {unit_str}"
    if kind == "C":
        if unit_u not in _C_SCALE_TO_FF:
            raise ValueError(f"Unsupported *C_UNIT: {val_str} {unit_str}")
        return val * _C_SCALE_TO_FF[unit_u], f"{val_str} {unit_str}"
    if kind == "T":
        if unit_u not in _T_SCALE_TO_NS:
            raise ValueError(f"Unsupported *T_UNIT: {val_str} {unit_str}")
        return val * _T_SCALE_TO_NS[unit_u], f"{val_str} {unit_str}"
    return val, f"{val_str} {unit_str}"


def _resolve_spef_name(token: str, name_map: dict[str, str]) -> str:
    if token.startswith("*"):
        m = re.match(r"^\*(\d+)(.*)$", token)
        if m:
            idx, rest = m.group(1), m.group(2)
            base = name_map.get(idx, token)
            return base + rest
    return token


def parse_spef(spef_path: Path | str) -> dict[str, Any]:
    """Parse an IEEE 1481 SPEF file into per-net Ohm and fF totals.

    Separates single-pin ground capacitance (C_g) from two-pin coupling
    capacitance (C_c). Note that in standard SPEF each coupling cap line appears
    once per coupled pair or once inside each net's *CAP section depending on
    the extractor; we record both:
      - cg_ff: sum of ground-cap entries listed in this net's *CAP section
      - cc_ff: sum of coupling-cap entries listed in this net's *CAP section
      - total_cap_header_ff: the *D_NET header capacitance scaled to fF
    """
    path = Path(spef_path)
    r_to_ohm: float | None = None
    c_to_ff: float | None = None
    t_to_ns: float | None = None
    raw_units: dict[str, str] = {}
    name_map: dict[str, str] = {}
    nets: dict[str, dict[str, Any]] = {}

    section: str | None = None
    cur_name: str | None = None
    cur_hdr_c_ff = 0.0
    cur_cg_ff = 0.0
    cur_cc_ff = 0.0
    cur_r_ohm = 0.0
    cur_res_segs = 0
    cur_cap_entries = 0
    cur_cc_entries = 0
    cur_conn_pins = 0

    def _flush() -> None:
        nonlocal cur_name, cur_hdr_c_ff, cur_cg_ff, cur_cc_ff, cur_r_ohm
        nonlocal cur_res_segs, cur_cap_entries, cur_cc_entries, cur_conn_pins
        if cur_name is None:
            return
        resolved = _resolve_spef_name(cur_name, name_map)
        key = _normalize_net_key(resolved)
        nets[key] = {
            "spef_name": resolved,
            "hdr_cap_ff": cur_hdr_c_ff,
            "cg_ff": cur_cg_ff,
            "cc_ff": cur_cc_ff,
            "c_total_ff": cur_cg_ff + cur_cc_ff,
            "c_half_cc_ff": cur_cg_ff + 0.5 * cur_cc_ff,
            "r_total_ohm": cur_r_ohm,
            "res_segments": cur_res_segs,
            "cap_entries": cur_cap_entries,
            "cc_entries": cur_cc_entries,
            "conn_pins": cur_conn_pins,
        }
        cur_name = None
        cur_hdr_c_ff = 0.0
        cur_cg_ff = 0.0
        cur_cc_ff = 0.0
        cur_r_ohm = 0.0
        cur_res_segs = 0
        cur_cap_entries = 0
        cur_cc_entries = 0
        cur_conn_pins = 0

    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("//"):
                continue

            if section is None or line.startswith("*"):
                um = _UNIT_RE.match(line)
                if um:
                    kind, val_s, unit_s = um.groups()
                    scale, raw = _parse_unit_line(kind, val_s, unit_s)
                    raw_units[kind] = raw
                    if kind == "R":
                        r_to_ohm = scale
                    elif kind == "C":
                        c_to_ff = scale
                    elif kind == "T":
                        t_to_ns = scale
                    continue
                if line == "*NAME_MAP":
                    section = "NAME_MAP"
                    continue
                dm = _DNET_RE.match(line)
                if dm:
                    _flush()
                    if r_to_ohm is None or c_to_ff is None:
                        raise ValueError(
                            f"SPEF {path} missing *R_UNIT or *C_UNIT before *D_NET"
                        )
                    cur_name = dm.group(1)
                    cur_hdr_c_ff = float(dm.group(2)) * c_to_ff
                    section = "D_NET"
                    continue
                if line == "*CONN":
                    section = "CONN"
                    continue
                if line == "*CAP":
                    section = "CAP"
                    continue
                if line == "*RES":
                    section = "RES"
                    continue
                if line == "*END":
                    _flush()
                    section = None
                    continue
                if line.startswith("*PORTS") or line.startswith("*POWER_NETS") or line.startswith("*GROUND_NETS"):
                    section = "SKIP"
                    continue

            if section == "NAME_MAP":
                nm = _NAME_MAP_RE.match(line)
                if nm:
                    name_map[nm.group(1)] = nm.group(2)
            elif section == "CONN":
                if line.startswith("*I") or line.startswith("*P"):
                    cur_conn_pins += 1
            elif section == "CAP" and c_to_ff is not None:
                parts = line.split()
                # Ground cap: <id> <node> <val> (3 tokens)
                # Coupling cap: <id> <node1> <node2> <val> (4 tokens)
                if len(parts) == 3:
                    val_ff = float(parts[2]) * c_to_ff
                    cur_cg_ff += val_ff
                    cur_cap_entries += 1
                elif len(parts) == 4:
                    val_ff = float(parts[3]) * c_to_ff
                    cur_cc_ff += val_ff
                    cur_cap_entries += 1
                    cur_cc_entries += 1
            elif section == "RES" and r_to_ohm is not None:
                parts = line.split()
                if len(parts) == 4:
                    cur_r_ohm += float(parts[3]) * r_to_ohm
                    cur_res_segs += 1

    _flush()
    return {
        "path": str(path),
        "raw_units": raw_units,
        "r_to_ohm": r_to_ohm,
        "c_to_ff": c_to_ff,
        "t_to_ns": t_to_ns,
        "net_count": len(nets),
        "nets": nets,
    }


def load_odb_wirelengths(csv_path: Path | str) -> dict[str, dict[str, Any]]:
    """Load ODB wirelength CSV dumped by extracted_audit.tcl."""
    rows: dict[str, dict[str, Any]] = {}
    with Path(csv_path).open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for r in reader:
            name = r["net_name"].strip()
            key = _normalize_net_key(name)
            routed_len = float(r["routed_len_um"])
            hpwl = float(r["hpwl_um"])
            fanout = int(r["fanout"])
            via_count = int(r.get("via_count", "0") or "0")
            is_clock = (
                r["is_clock"].strip().lower() in ("1", "true", "yes")
                or name in ("clk", "clk_regs")
                or name.startswith(("clknet_", "clkbuf_"))
            )
            dom_layer = r.get("dom_layer", "").strip() or "unknown"
            layers_raw = r.get("layers_json", "{}").strip() or "{}"
            try:
                layers = json.loads(layers_raw)
            except json.JSONDecodeError:
                layers = {}
            rows[key] = {
                "odb_name": name,
                "is_clock": is_clock,
                "sig_type": r.get("sig_type", "").strip(),
                "fanout": fanout,
                "hpwl_um": hpwl,
                "routed_len_um": routed_len,
                "dom_layer": dom_layer,
                "layers_um": layers,
                "via_count": via_count,
            }
    return rows


def _percentile(vals: list[float], pct: float) -> float:
    if not vals:
        return float("nan")
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * (pct / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return s[int(k)]
    return s[f] + (s[c] - s[f]) * (k - f)


def _rank_with_ties(vals: list[float]) -> list[float]:
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i + 1
        while j < n and vals[order[j]] == vals[order[i]]:
            j += 1
        avg_rank = 0.5 * (i + j - 1) + 1.0
        for k in range(i, j):
            ranks[order[k]] = avg_rank
        i = j
    return ranks


def spearman_rho(x: list[float], y: list[float]) -> float | None:
    """Compute Spearman rank correlation with average tie handling (pure Python)."""
    if len(x) != len(y) or len(x) < 2:
        return None
    rx = _rank_with_ties(x)
    ry = _rank_with_ties(y)
    mx = sum(rx) / len(rx)
    my = sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0.0 or dy == 0.0:
        return None
    return num / (dx * dy)


def _fanout_bucket(fo: int) -> str:
    if fo <= 1:
        return "fo1"
    if fo <= 3:
        return "fo2_3"
    if fo <= 7:
        return "fo4_7"
    return "fo8p"


def _layer_group(dom_layer: str) -> str:
    dl = dom_layer.strip()
    if dl in ("TopMetal1", "TopMetal2", "Metal5", "met5"):
        return "thick"
    if dl in ("Metal1", "Metal2", "Metal3", "Metal4"):
        return dl
    return "other"


def stratified_split(
    records: list[dict[str, Any]], holdout_frac: float = 0.2, seed: int = 20261229
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Deterministic stratified 80/20 split by (layer_group, length_quartile, fanout_bucket)."""
    ordered = sorted(records, key=lambda r: r["key"])
    lens = [r["routed_len_um"] for r in ordered]
    q25 = _percentile(lens, 25.0)
    q50 = _percentile(lens, 50.0)
    q75 = _percentile(lens, 75.0)

    def _lquart(length: float) -> str:
        if length <= q25:
            return "q1"
        if length <= q50:
            return "q2"
        if length <= q75:
            return "q3"
        return "q4"

    strata: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in ordered:
        sk = (_layer_group(r["dom_layer"]), _lquart(r["routed_len_um"]), _fanout_bucket(r["fanout"]))
        strata[sk].append(r)

    rng = random.Random(seed)
    train: list[dict[str, Any]] = []
    test: list[dict[str, Any]] = []
    for sk in sorted(strata):
        bucket = list(strata[sk])
        rng.shuffle(bucket)
        if len(bucket) == 1:
            train.extend(bucket)
            continue
        n_test = max(1, int(round(len(bucket) * holdout_frac)))
        if n_test >= len(bucket):
            n_test = len(bucket) - 1
        test.extend(bucket[:n_test])
        train.extend(bucket[n_test:])
    return train, test


def _fit_and_eval_group(
    records: list[dict[str, Any]],
    *,
    cap_field: str,
    holdout_frac: float,
    seed: int,
) -> dict[str, Any]:
    usable = [r for r in records if r["routed_len_um"] > 0.0 and r[cap_field] >= 0.0 and r["r_total_ohm"] >= 0.0]
    if len(usable) < 5:
        return {
            "count": len(usable),
            "insufficient_data": True,
            "cap_field": cap_field,
        }
    train, test = stratified_split(usable, holdout_frac=holdout_frac, seed=seed)

    r_per_um_train = [r["r_total_ohm"] / r["routed_len_um"] for r in train]
    c_per_um_train = [r[cap_field] / r["routed_len_um"] for r in train]
    sum_l = sum(r["routed_len_um"] for r in train)
    r_wavg = sum(r["r_total_ohm"] for r in train) / sum_l
    c_wavg = sum(r[cap_field] for r in train) / sum_l
    r_med = _percentile(r_per_um_train, 50.0)
    c_med = _percentile(c_per_um_train, 50.0)

    def _eval(model_r: float, model_c: float, subset: list[dict[str, Any]]) -> dict[str, Any]:
        r_apes: list[float] = []
        c_apes: list[float] = []
        r_actuals: list[float] = []
        r_preds: list[float] = []
        c_actuals: list[float] = []
        c_preds: list[float] = []
        for r in subset:
            L = r["routed_len_um"]
            pr = model_r * L
            pc = model_c * L
            ar = r["r_total_ohm"]
            ac = r[cap_field]
            r_preds.append(pr)
            r_actuals.append(ar)
            c_preds.append(pc)
            c_actuals.append(ac)
            if ar > 0.0:
                r_apes.append(100.0 * abs(pr - ar) / ar)
            if ac > 0.0:
                c_apes.append(100.0 * abs(pc - ac) / ac)
        return {
            "n_eval": len(subset),
            "r_median_ape_pct": _percentile(r_apes, 50.0) if r_apes else None,
            "r_p90_ape_pct": _percentile(r_apes, 90.0) if r_apes else None,
            "r_spearman_rho": spearman_rho(r_actuals, r_preds),
            "c_median_ape_pct": _percentile(c_apes, 50.0) if c_apes else None,
            "c_p90_ape_pct": _percentile(c_apes, 90.0) if c_apes else None,
            "c_spearman_rho": spearman_rho(c_actuals, c_preds),
        }

    # HPWL detour stats
    detours = [
        r["routed_len_um"] / r["hpwl_um"]
        for r in usable
        if r["hpwl_um"] > 0.0 and r["routed_len_um"] > 0.0
    ]
    hpwl_sum = sum(r["hpwl_um"] for r in usable if r["hpwl_um"] > 0.0)
    rlen_hpwl_sum = sum(r["routed_len_um"] for r in usable if r["hpwl_um"] > 0.0)

    ev_med = _eval(r_med, c_med, test)
    ev_wavg = _eval(r_wavg, c_wavg, test)

    return {
        "count": len(usable),
        "n_train": len(train),
        "n_test": len(test),
        "cap_field": cap_field,
        "unweighted_median": {
            "r_ohm_per_um": r_med,
            "c_ff_per_um": c_med,
            "r_p25_ohm_per_um": _percentile(r_per_um_train, 25.0),
            "r_p75_ohm_per_um": _percentile(r_per_um_train, 75.0),
            "c_p25_ff_per_um": _percentile(c_per_um_train, 25.0),
            "c_p75_ff_per_um": _percentile(c_per_um_train, 75.0),
            "holdout": ev_med,
        },
        "length_weighted": {
            "r_ohm_per_um": r_wavg,
            "c_ff_per_um": c_wavg,
            "holdout": ev_wavg,
        },
        "detour_factor": {
            "median": _percentile(detours, 50.0) if detours else None,
            "p90": _percentile(detours, 90.0) if detours else None,
            "length_weighted": (rlen_hpwl_sum / hpwl_sum) if hpwl_sum > 0.0 else None,
        },
        "c_only_gate_10pct_median_model": (
            ev_med["c_median_ape_pct"] is not None and ev_med["c_median_ape_pct"] <= 10.0
        ),
        "c_only_gate_10pct_weighted_model": (
            ev_wavg["c_median_ape_pct"] is not None and ev_wavg["c_median_ape_pct"] <= 10.0
        ),
        "gate_10pct_median_median_model": (
            ev_med["r_median_ape_pct"] is not None
            and ev_med["c_median_ape_pct"] is not None
            and ev_med["r_median_ape_pct"] <= 10.0
            and ev_med["c_median_ape_pct"] <= 10.0
        ),
        "gate_10pct_median_weighted_model": (
            ev_wavg["r_median_ape_pct"] is not None
            and ev_wavg["c_median_ape_pct"] is not None
            and ev_wavg["r_median_ape_pct"] <= 10.0
            and ev_wavg["c_median_ape_pct"] <= 10.0
        ),
    }


def _fit_r_length_via(records: list[dict[str, Any]], *, holdout_frac: float, seed: int) -> dict[str, Any]:
    """Pure-Python 2-parameter OLS fit: R_total = a * routed_len_um + b * via_count.

    Directly captures constant per-via resistance (e.g., ~20.1 Ohm/via in sg13cmos5l)
    that causes a single-scalar R/L model to fail on short nets.
    """
    usable = [r for r in records if r["routed_len_um"] > 0.0 and r["r_total_ohm"] >= 0.0]
    if len(usable) < 5:
        return {"insufficient_data": True, "count": len(usable)}
    train, test = stratified_split(usable, holdout_frac=holdout_frac, seed=seed)
    s_ll = sum(r["routed_len_um"] ** 2 for r in train)
    s_lv = sum(r["routed_len_um"] * r["via_count"] for r in train)
    s_vv = sum(float(r["via_count"]) ** 2 for r in train)
    s_lr = sum(r["routed_len_um"] * r["r_total_ohm"] for r in train)
    s_vr = sum(float(r["via_count"]) * r["r_total_ohm"] for r in train)
    det = s_ll * s_vv - s_lv * s_lv
    if abs(det) < 1e-18:
        return {"insufficient_data": True, "reason": "singular_matrix", "count": len(usable)}
    a_ohm_um = (s_vv * s_lr - s_lv * s_vr) / det
    b_ohm_via = (s_ll * s_vr - s_lv * s_lr) / det
    apes: list[float] = []
    actuals: list[float] = []
    preds: list[float] = []
    for r in test:
        pred = a_ohm_um * r["routed_len_um"] + b_ohm_via * float(r["via_count"])
        act = r["r_total_ohm"]
        preds.append(pred)
        actuals.append(act)
        if act > 0.0:
            apes.append(100.0 * abs(pred - act) / act)
    med_ape = _percentile(apes, 50.0) if apes else None
    return {
        "count": len(usable),
        "n_train": len(train),
        "n_test": len(test),
        "a_sheet_ohm_per_um": a_ohm_um,
        "b_via_ohm_per_via": b_ohm_via,
        "holdout": {
            "n_eval": len(test),
            "r_median_ape_pct": med_ape,
            "r_p90_ape_pct": _percentile(apes, 90.0) if apes else None,
            "r_spearman_rho": spearman_rho(actuals, preds),
        },
        "gate_10pct_median": (med_ape is not None and med_ape <= 10.0),
    }


def _per_layer_stats(records: list[dict[str, Any]], tech_rc: dict[str, Any] | None) -> dict[str, Any]:
    by_layer: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        if r["routed_len_um"] > 0.0:
            by_layer[r["dom_layer"]].append(r)
    out: dict[str, Any] = {}
    tech_layers = (tech_rc or {}).get("layers", {})
    for layer in sorted(by_layer):
        recs = by_layer[layer]
        r_vals = [r["r_total_ohm"] / r["routed_len_um"] for r in recs]
        c_cg_vals = [r["cg_ff"] / r["routed_len_um"] for r in recs]
        c_half_vals = [r["c_half_cc_ff"] / r["routed_len_um"] for r in recs]
        c_tot_vals = [r["c_total_ff"] / r["routed_len_um"] for r in recs]
        entry: dict[str, Any] = {
            "net_count": len(recs),
            "total_routed_len_um": sum(r["routed_len_um"] for r in recs),
            "median_r_ohm_per_um": _percentile(r_vals, 50.0),
            "median_cg_ff_per_um": _percentile(c_cg_vals, 50.0),
            "median_c_half_cc_ff_per_um": _percentile(c_half_vals, 50.0),
            "median_c_total_ff_per_um": _percentile(c_tot_vals, 50.0),
        }
        if layer in tech_layers:
            tl = tech_layers[layer]
            entry["tech_lef_r_ohm_per_um"] = tl.get("r_ohm_per_um")
            entry["tech_lef_c_ff_per_um"] = tl.get("c_ff_per_um")
            if tl.get("r_ohm_per_um") and tl["r_ohm_per_um"] > 0:
                entry["spef_to_tech_r_ratio"] = entry["median_r_ohm_per_um"] / tl["r_ohm_per_um"]
            if tl.get("c_ff_per_um") and tl["c_ff_per_um"] > 0:
                entry["spef_to_tech_c_total_ratio"] = entry["median_c_total_ff_per_um"] / tl["c_ff_per_um"]
                entry["spef_to_tech_cg_ratio"] = entry["median_cg_ff_per_um"] / tl["c_ff_per_um"]
        out[layer] = entry
    return out


def analyze_spef_vs_odb(
    spef_path: Path | str,
    odb_csv_path: Path | str,
    *,
    tech_rc_path: Path | str | None = None,
    holdout_frac: float = 0.2,
    seed: int = 20261229,
) -> dict[str, Any]:
    spef = parse_spef(spef_path)
    odb = load_odb_wirelengths(odb_csv_path)
    tech_rc = json.loads(Path(tech_rc_path).read_text(encoding="utf-8")) if tech_rc_path and Path(tech_rc_path).is_file() else None

    joined: list[dict[str, Any]] = []
    spef_only = 0
    for key, sn in spef["nets"].items():
        on = odb.get(key)
        if on is None:
            spef_only += 1
            continue
        joined.append({"key": key, **sn, **on})
    odb_only = len(set(odb) - set(spef["nets"]))

    sig_nets = [r for r in joined if not r["is_clock"] and r["routed_len_um"] > 0.0]
    clk_nets = [r for r in joined if r["is_clock"] and r["routed_len_um"] > 0.0]

    # Separate wire RC fits: C_total (C_g + C_c), C_half_cc (C_g + 0.5*C_c), and C_g only.
    # For signal nets we report all three so coupling-cap impact is explicit and transparent.
    result = {
        "spef_path": str(spef_path),
        "odb_csv_path": str(odb_csv_path),
        "spef_raw_units": spef["raw_units"],
        "split_policy": {
            "method": "stratified (layer_group x length_quartile x fanout_bucket)",
            "holdout_frac": holdout_frac,
            "seed": seed,
        },
        "join_stats": {
            "spef_nets": spef["net_count"],
            "odb_nets": len(odb),
            "joined_nets": len(joined),
            "spef_only_nets": spef_only,
            "odb_only_nets": odb_only,
            "signal_nets_nonzero_len": len(sig_nets),
            "clock_nets_nonzero_len": len(clk_nets),
            "zero_len_joined_nets": sum(1 for r in joined if r["routed_len_um"] <= 0.0),
        },
        "coupling_cap_summary": {
            "signal_total_cg_ff": sum(r["cg_ff"] for r in sig_nets),
            "signal_total_cc_ff": sum(r["cc_ff"] for r in sig_nets),
            "signal_cc_fraction_of_total": (
                sum(r["cc_ff"] for r in sig_nets) / max(1e-12, sum(r["c_total_ff"] for r in sig_nets))
            ),
            "clock_total_cg_ff": sum(r["cg_ff"] for r in clk_nets),
            "clock_total_cc_ff": sum(r["cc_ff"] for r in clk_nets),
        },
        "signal_fits": {
            "c_total_ff": _fit_and_eval_group(sig_nets, cap_field="c_total_ff", holdout_frac=holdout_frac, seed=seed),
            "c_half_cc_ff": _fit_and_eval_group(sig_nets, cap_field="c_half_cc_ff", holdout_frac=holdout_frac, seed=seed),
            "cg_ff": _fit_and_eval_group(sig_nets, cap_field="cg_ff", holdout_frac=holdout_frac, seed=seed),
        },
        "clock_fits": {
            "c_total_ff": _fit_and_eval_group(clk_nets, cap_field="c_total_ff", holdout_frac=holdout_frac, seed=seed),
            "c_half_cc_ff": _fit_and_eval_group(clk_nets, cap_field="c_half_cc_ff", holdout_frac=holdout_frac, seed=seed),
            "cg_ff": _fit_and_eval_group(clk_nets, cap_field="cg_ff", holdout_frac=holdout_frac, seed=seed),
        },
        "signal_r_length_via_fit": _fit_r_length_via(sig_nets, holdout_frac=holdout_frac, seed=seed),
        "per_layer_signal": _per_layer_stats(sig_nets, tech_rc),
        "per_layer_clock": _per_layer_stats(clk_nets, tech_rc),
        "openrcx_uncertainty_note": (
            "OpenRCX default extraction carries ~20% total-capacitance uncertainty vs. "
            "field-solver reference (CapBench, arXiv:2604.11202, preprint)."
        ),
    }
    return result


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--spef", required=True)
    p.add_argument("--odb-csv", required=True)
    p.add_argument("--tech-rc", default=None)
    p.add_argument("--out", required=True)
    p.add_argument("--holdout-frac", type=float, default=0.2)
    p.add_argument("--seed", type=int, default=20261229)
    args = p.parse_args()
    res = analyze_spef_vs_odb(
        args.spef,
        args.odb_csv,
        tech_rc_path=args.tech_rc,
        holdout_frac=args.holdout_frac,
        seed=args.seed,
    )
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
