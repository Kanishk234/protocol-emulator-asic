#!/usr/bin/env python3
"""Exact IEEE DEF ROUTED wirelength, per-layer um, and via-count parser.

Avoids OpenDB dbWireDecoder branch-jump artifacts on multi-branch nets while
joining cleanly with OpenDB-extracted HPWL, fanout, and sig_type metadata.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def _unescape_def(name: str) -> str:
    return (
        name.replace(r"\[", "[")
        .replace(r"\]", "]")
        .replace(r"\/", "/")
        .replace(r"\$", "$")
    )


def _parse_route_line(line: str, layers: dict[str, float]) -> int:
    vias = 0
    tokens = line.split()
    if not tokens:
        return 0
    i = 0
    if tokens[i] in ("+", "NEW"):
        i += 1
    if i < len(tokens) and tokens[i] == "ROUTED":
        i += 1
    if i >= len(tokens):
        return 0
    layer = tokens[i]
    i += 1
    prev: tuple[int, int] | None = None
    while i < len(tokens):
        t = tokens[i]
        if t == "(":
            j = i + 1
            coords: list[str] = []
            while j < len(tokens) and tokens[j] != ")":
                coords.append(tokens[j])
                j += 1
            if len(coords) >= 2:
                xs, ys = coords[0], coords[1]
                x = prev[0] if xs == "*" and prev is not None else int(xs)
                y = prev[1] if ys == "*" and prev is not None else int(ys)
                if prev is not None:
                    seg = abs(x - prev[0]) + abs(y - prev[1])
                    if seg > 0 and layer.startswith(("Metal", "TopMetal")):
                        layers[layer] = layers.get(layer, 0.0) + float(seg)
                prev = (x, y)
            i = j + 1
        elif t in ("RECT", "VIRTUAL"):
            break
        elif t.startswith(("via", "Via")) or "VIA" in t.upper():
            vias += 1
            i += 1
        else:
            i += 1
    return vias


def def_to_wirelength_csv(
    def_path: Path | str,
    odb_csv_path: Path | str | None,
    out_csv_path: Path | str,
) -> dict[str, Any]:
    """Parse routed wire lengths and via counts from IEEE DEF into CSV."""
    odb_meta: dict[str, dict[str, Any]] = {}
    if odb_csv_path and Path(odb_csv_path).is_file():
        with Path(odb_csv_path).open("r", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                odb_meta[r["net_name"].strip()] = {
                    "hpwl_um": float(r["hpwl_um"]),
                    "fanout": int(r["fanout"]),
                    "is_clock": r["is_clock"].strip().lower() in ("1", "true", "yes"),
                }

    dbu_per_um = 1000.0
    in_nets = False
    cur_net: str | None = None
    cur_use = "SIGNAL"
    cur_pins = 0
    cur_layers: dict[str, float] = {}
    cur_vias = 0
    cur_routed = False

    rows: list[list[Any]] = []
    total_len_um = 0.0
    total_layer_um: dict[str, float] = {}

    def _flush() -> None:
        nonlocal total_len_um
        if cur_net is None:
            return
        rlen = sum(cur_layers.values()) / dbu_per_um
        lum = {k: round(v / dbu_per_um, 4) for k, v in sorted(cur_layers.items())}
        dom = max(lum.items(), key=lambda kv: kv[1])[0] if lum else "none"
        meta = odb_meta.get(cur_net, {})
        is_clk = (
            1
            if cur_use == "CLOCK"
            or meta.get("is_clock", False)
            or cur_net in ("clk", "clk_regs")
            or cur_net.startswith(("clknet_", "clkbuf_"))
            else 0
        )
        rows.append([
            cur_net,
            cur_use,
            is_clk,
            meta.get("fanout", max(0, cur_pins - 1)),
            f"{meta.get('hpwl_um', 0.0):.4f}",
            f"{rlen:.4f}",
            dom,
            cur_vias,
            json.dumps(lum),
        ])
        total_len_um += rlen
        for ln, lv in lum.items():
            total_layer_um[ln] = total_layer_um.get(ln, 0.0) + lv

    with Path(def_path).open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            line = raw.strip()
            if not in_nets:
                if line.startswith("UNITS DISTANCE MICRONS"):
                    dbu_per_um = float(line.split()[3])
                elif line.startswith("NETS "):
                    in_nets = True
                continue
            if line.startswith("END NETS"):
                _flush()
                break
            if line.startswith("- "):
                _flush()
                cur_net = _unescape_def(line.split()[1])
                cur_use = "SIGNAL"
                cur_pins = 0
                cur_layers = {}
                cur_vias = 0
                cur_routed = False
            elif cur_net is not None:
                if line.startswith("+ USE "):
                    cur_use = line.split()[2].rstrip(";")
                elif line.startswith("+ ROUTED ") or (cur_routed and line.startswith("NEW ")):
                    cur_routed = True
                    cur_vias += _parse_route_line(line, cur_layers)
                elif line.startswith("( "):
                    cur_pins += line.count("(")

    out_p = Path(out_csv_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with out_p.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow([
            "net_name", "sig_type", "is_clock", "fanout",
            "hpwl_um", "routed_len_um", "dom_layer", "via_count", "layers_json",
        ])
        w.writerows(rows)

    return {
        "def_path": str(def_path),
        "dbu_per_um": dbu_per_um,
        "net_count": len(rows),
        "total_routed_len_um": round(total_len_um, 2),
        "total_layer_um": {k: round(v, 2) for k, v in sorted(total_layer_um.items())},
    }
