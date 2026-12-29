#!/usr/bin/env python3
"""Read-only OpenROAD Python OpenDB geometry & tech-LEF RC extractor for Issue #32.

Runs via `openroad -python -exit scripts/issue32/dump_odb_geometry.py` inside the
pinned LibreLane Docker image. Uses Python `csv.writer` (no double-escaping!) and
OpenDB `dbWireDecoder` (with `getLength` sanity check and zero silent zeros).
"""
from __future__ import annotations

import csv
import json
import os
from pathlib import Path

import odb
import openroad as ord_mod


def _req(name: str) -> str:
    val = os.environ.get(name, "")
    if not val:
        raise RuntimeError(f"Missing required env var {name}")
    return val


def _extract_wire(wire, dbu_per_um: float) -> tuple[float, int, dict[str, float], str]:
    """Return (routed_len_um, via_count, layers_um, method_used)."""
    if wire is None:
        return 0.0, 0, {}, "none"
    layers_dbu: dict[str, float] = {}
    vias = 0
    try:
        dec = odb.dbWireDecoder()
        dec.begin(wire)
        prev_pt = None
        cur_layer = None
        end_op = getattr(odb.dbWireDecoder, "END_DECODE", 12)
        path_ops = {
            getattr(odb.dbWireDecoder, name, -1)
            for name in ("PATH", "JUNCTION", "SHORT", "VWIRE")
        }
        pt_ops = {
            getattr(odb.dbWireDecoder, name, -1)
            for name in ("POINT", "POINT_EXT")
        }
        via_ops = {
            getattr(odb.dbWireDecoder, name, -1)
            for name in ("VIA", "TECH_VIA")
        }
        while True:
            op = dec.next()
            if op == end_op:
                break
            if op in path_ops:
                cur_layer = dec.getLayer()
                pt = dec.getPoint()
                prev_pt = (pt[0], pt[1]) if isinstance(pt, (tuple, list)) else (pt.x(), pt.y())
            elif op in pt_ops:
                pt = dec.getPoint()
                cx, cy = (pt[0], pt[1]) if isinstance(pt, (tuple, list)) else (pt.x(), pt.y())
                if prev_pt is not None and cur_layer is not None and cur_layer.getType() == "ROUTING":
                    seg = abs(cx - prev_pt[0]) + abs(cy - prev_pt[1])
                    if seg > 0:
                        ln = cur_layer.getName()
                        layers_dbu[ln] = layers_dbu.get(ln, 0.0) + float(seg)
                prev_pt = (cx, cy)
            elif op in via_ops:
                vias += 1
                try:
                    cur_layer = dec.getLayer()
                except Exception:
                    pass
                try:
                    pt = dec.getPoint()
                    prev_pt = (pt[0], pt[1]) if isinstance(pt, (tuple, list)) else (pt.x(), pt.y())
                except Exception:
                    pass
            elif op == getattr(odb.dbWireDecoder, "RECT", -2):
                pass
        total_um = sum(layers_dbu.values()) / dbu_per_um
        layers_um = {k: round(v / dbu_per_um, 4) for k, v in sorted(layers_dbu.items())}
        return total_um, vias, layers_um, "decoder"
    except Exception as exc:
        # Fallback: OpenDB wire.getLength() (integer DBU)
        try:
            total_um = float(wire.getLength()) / dbu_per_um
            return total_um, vias, {}, f"getLength_fallback:{type(exc).__name__}"
        except Exception as exc2:
            return 0.0, 0, {}, f"err:{type(exc).__name__}:{exc2}"


def main() -> None:
    odb_path = _req("I32_ODB")
    out_dir = Path(_req("I32_OUT_DIR"))
    out_dir.mkdir(parents=True, exist_ok=True)

    tech_obj = ord_mod.Tech()
    design = ord_mod.Design(tech_obj)
    design.readDb(odb_path)
    db = ord_mod.get_db()
    tech = db.getTech()
    block = db.getChip().getBlock()
    dbu_per_um = float(tech.getDbUnitsPerMicron())

    # 1. Tech-LEF routing layer RC parameters (IHP-Open-PDK #1282 check)
    layers_out: dict[str, dict] = {}
    for layer in tech.getLayers():
        if layer.getType() != "ROUTING":
            continue
        lname = layer.getName()
        w_um = float(layer.getWidth()) / dbu_per_um
        r_sq = float(layer.getResistance())
        c_sq = float(layer.getCapacitance())
        c_edge = float(layer.getEdgeCapacitance())
        layers_out[lname] = {
            "width_um": w_um,
            "direction": str(layer.getDirection()),
            "r_per_sq_ohm": r_sq,
            "c_area_pf_per_um2": c_sq,
            "c_edge_pf_per_um": c_edge,
            "r_ohm_per_um": (r_sq / w_um) if w_um > 0.0 else 0.0,
            "c_ff_per_um": (c_sq * w_um + 2.0 * c_edge) * 1000.0,
        }
    (out_dir / "issue32_tech_layer_rc.json").write_text(
        json.dumps({"dbu_per_um": dbu_per_um, "layers": layers_out}, indent=2) + "\n",
        encoding="utf-8",
    )

    # 2. Per-net wirelength CSV (proper csv.writer quoting, zero double-escaping!)
    method_counts: dict[str, int] = {}
    total_routed_um = 0.0
    nonzero_nets = 0
    total_layer_um: dict[str, float] = {}
    sample_err = ""

    csv_path = out_dir / "issue32_odb_wirelengths.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "net_name", "sig_type", "is_clock", "fanout",
            "hpwl_um", "routed_len_um", "dom_layer", "via_count", "layers_json",
        ])
        for net in block.getNets():
            stype = str(net.getSigType())
            if stype in ("POWER", "GROUND", "TIEOFF"):
                continue
            nname = net.getName()
            is_clk = (
                1
                if stype == "CLOCK"
                or nname in ("clk", "clk_regs")
                or nname.startswith(("clknet_", "clkbuf_"))
                else 0
            )

            minx, miny = 1e30, 1e30
            maxx, maxy = -1e30, -1e30
            pin_count = 0
            sink_count = 0
            for it in net.getITerms():
                pin_count += 1
                if str(it.getIoType()) in ("INPUT", "INOUT"):
                    sink_count += 1
                bb = it.getBBox()
                if bb is not None:
                    cx = 0.5 * (bb.xMin() + bb.xMax())
                    cy = 0.5 * (bb.yMin() + bb.yMax())
                    minx, maxx = min(minx, cx), max(maxx, cx)
                    miny, maxy = min(miny, cy), max(maxy, cy)
            for bt in net.getBTerms():
                pin_count += 1
                if str(bt.getIoType()) in ("OUTPUT", "INOUT"):
                    sink_count += 1
                bb = bt.getBBox()
                if bb is not None:
                    cx = 0.5 * (bb.xMin() + bb.xMax())
                    cy = 0.5 * (bb.yMin() + bb.yMax())
                    minx, maxx = min(minx, cx), max(maxx, cx)
                    miny, maxy = min(miny, cy), max(maxy, cy)
            hpwl_um = ((maxx - minx) + (maxy - miny)) / dbu_per_um if pin_count >= 2 and maxx >= minx else 0.0

            wire = net.getWire()
            rlen_um, vias, layers_um, method = _extract_wire(wire, dbu_per_um)
            method_counts[method] = method_counts.get(method, 0) + 1
            if method.startswith("err:") and not sample_err:
                sample_err = f"{method} | wire_attrs={dir(wire)[:20]}"

            # Cross-check zero decoder lengths on routed nets via wire.getLength()
            if rlen_um == 0.0 and wire is not None:
                try:
                    gl = float(wire.getLength()) / dbu_per_um
                    if gl > 0.0:
                        rlen_um = gl
                        method_counts["gl_rescued"] = method_counts.get("gl_rescued", 0) + 1
                except Exception:
                    pass

            if rlen_um > 0.0:
                nonzero_nets += 1
                total_routed_um += rlen_um
            dom_layer = "none"
            if layers_um:
                dom_layer = max(layers_um.items(), key=lambda kv: kv[1])[0]
                for ln, lv in layers_um.items():
                    total_layer_um[ln] = total_layer_um.get(ln, 0.0) + lv

            w.writerow([
                nname, stype, is_clk, sink_count,
                f"{hpwl_um:.4f}", f"{rlen_um:.4f}", dom_layer, vias, json.dumps(layers_um),
            ])

    info = {
        "dbu_per_um": dbu_per_um,
        "nonzero_routed_nets": nonzero_nets,
        "total_routed_len_um": round(total_routed_um, 2),
        "total_layer_um": {k: round(v, 2) for k, v in sorted(total_layer_um.items())},
        "method_counts": method_counts,
        "sample_err": sample_err,
    }
    (out_dir / "issue32_wire_rc_info.txt").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")
    print("I32_ODB_DUMP_PY_DONE", json.dumps(info))
    if nonzero_nets == 0:
        raise RuntimeError(f"Zero nets had routed length > 0! Diagnostics: {info}")


if __name__ == "__main__":
    main()
