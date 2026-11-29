"""Evidence-backed placement, routed geometry and extracted RC analysis.

This reader covers the DEF 5.x records emitted by OpenROAD and detailed SPEF.
It is not a DRC/LVS engine or an STA replacement. Unsupported route constructs
are reported instead of silently turning a partial length into an exact one.
No EDA executable, PDK installation, network access or third-party package is
required to analyze already exported artifacts.
"""
from collections import Counter, defaultdict
import bisect
import csv
import gzip
import heapq
import json
import math
from pathlib import Path
import re

from .evidence import digest, sha


NUMBER = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
ORIENTATIONS = {"N", "S", "E", "W", "FN", "FS", "FE", "FW"}
PIN_CAP_WARNING = (
    "Wire RC only; library pin capacitance, driver resistance, input slew and "
    "aggressor switching are not reconstructed. This is not STA delay."
)


def _number(text, nonnegative=False):
    value = float(text)
    if not math.isfinite(value) or (nonnegative and value < 0):
        raise ValueError("Invalid physical observation: " + text)
    return value


def _name(text):
    """DEF/SPEF escaped characters, not a heuristic hierarchy rewrite."""
    return re.sub(r"\\(.)", r"\1", text)


def _evidence(path, line, checksum):
    return {"path": str(Path(path).resolve()), "line": line, "sha256": checksum}


def _bbox(points):
    if not points:
        return None
    return [min(p[0] for p in points), min(p[1] for p in points),
            max(p[0] for p in points), max(p[1] for p in points)]


def _union_length(intervals):
    if not intervals:
        return 0
    intervals.sort()
    low, high = intervals[0]
    length = 0
    for start, end in intervals[1:]:
        if start <= high:
            high = max(high, end)
        else:
            length += high - low
            low, high = start, end
    return length + high - low


def _route_geometry(statement, scale):
    """Union of Manhattan centerline segments, not a pin-distance proxy."""
    declarations = list(re.finditer(r"(?:\+\s+(?:ROUTED|FIXED|COVER)|\bNEW)\s+(\S+)", statement))
    horizontal, vertical = defaultdict(list), defaultdict(list)
    vias, points, unsupported, excluded = set(), [], set(), set()
    widths = []
    for index, declaration in enumerate(declarations):
        layer = declaration[1]
        end = declarations[index + 1].start() if index + 1 < len(declarations) else len(statement)
        segment = statement[declaration.end():end]
        # A non-route net property terminates the final route declaration.
        property_start = re.search(r"\+\s+(?:USE|SOURCE|PROPERTY|WEIGHT|ESTCAP|NONDEFAULTRULE)\b", segment)
        if property_start:
            segment = segment[:property_start.start()]
        width = re.match(r"\s*(\d+)\s+(?:\+|\()", segment)
        if width:
            widths.append(int(width[1]) / scale)
        if re.search(r"\b(?:POLYGON|VIRTUAL|TAPERRULE|MASK)\b", segment):
            unsupported.add("non-centerline or masked route construct")
        previous = None
        coordinate_matches = list(re.finditer(r"\(\s*([^()]*)\)", segment))
        for point_index, match in enumerate(coordinate_matches):
            tokens = match[1].split()
            if re.search(r"\bRECT\s*$", segment[:match.start()]):
                if previous is None or len(tokens) != 4 or not all(re.fullmatch(r"[-+]?\d+", t) for t in tokens):
                    unsupported.add("malformed route patch rectangle")
                else:
                    x1, y1, x2, y2 = (int(t) for t in tokens)
                    if x1 > x2 or y1 > y2:
                        raise ValueError("DEF patch rectangle has inverted coordinates")
                    points.extend([(previous[0] + x1, previous[1] + y1),
                                   (previous[0] + x2, previous[1] + y2)])
                    unsupported.add("route patch metal rectangle has no unique centerline")
                continue
            if len(tokens) not in (2, 3) or any(t != "*" and not re.fullmatch(r"[-+]?\d+", t) for t in tokens):
                unsupported.add("non-integer or non-point route geometry")
                previous = None
                continue
            if previous is None and "*" in tokens[:2]:
                raise ValueError("DEF route wildcard lacks an earlier coordinate in the same path")
            point = tuple(previous[i] if t == "*" else int(t) for i, t in enumerate(tokens[:2]))
            points.append(point)
            if len(tokens) == 3:
                # The extension affects metal extent, not centerline distance.
                if int(tokens[2]) != 0:
                    excluded.add("route endpoint metal extension excluded from centerline length")
            if previous is not None:
                if point[0] == previous[0]:
                    vertical[(layer, point[0])].append(tuple(sorted((point[1], previous[1]))))
                elif point[1] == previous[1]:
                    horizontal[(layer, point[1])].append(tuple(sorted((point[0], previous[0]))))
                else:
                    unsupported.add("diagonal route segment")
            previous = point
            next_start = coordinate_matches[point_index + 1].start() if point_index + 1 < len(coordinate_matches) else len(segment)
            following = segment[match.end():next_start].strip().split()
            # OpenROAD DEF emits via names after a route point. Reserved route
            # attributes and orientation tokens are not via instances.
            if following and re.fullmatch(r"[A-Za-z_][\w.$/\[\]-]*", following[0]):
                via = following[0]
                if via not in ORIENTATIONS | {"NEW", "RECT", "VIRTUAL", "STYLE", "MASK", "TAPER", "TAPERRULE"}:
                    vias.add((via, point[0], point[1]))
        if segment.count("(") != len(coordinate_matches):
            unsupported.add("unbalanced route geometry")
    by_layer = defaultdict(float)
    for (layer, _), intervals in horizontal.items():
        by_layer[layer] += _union_length(intervals) / scale
    for (layer, _), intervals in vertical.items():
        by_layer[layer] += _union_length(intervals) / scale
    bbox = _bbox(points)
    return {
        "routed": bool(declarations),
        "planar_centerline_length_um": sum(by_layer.values()) if not unsupported else None,
        "known_axis_aligned_length_um": sum(by_layer.values()),
        "centerline_length_um_by_layer": dict(by_layer),
        "route_bbox_um": [v / scale for v in bbox] if bbox else None,
        "via_count": len(vias),
        "vias_by_name": dict(Counter(v[0] for v in vias)),
        "special_width_range_um": [min(widths), max(widths)] if widths else None,
        "unsupported_features": sorted(unsupported),
        "excluded_from_centerline_metric": sorted(excluded),
        "length_scope": "Union of reported planar centerlines; excludes via height, wire width and pin geometry",
        "bbox_scope": "Reported centerline points and patch rectangles; excludes wire-width/via enclosures without LEF",
    }


def parse_def(path, stage, selected_nets=None, selected_instances=None, include_special=False,
              max_records=500000):
    """Read placement and routing without inventing geometry from cell counts.

    Selection limits retained records, not validation of section inventories.
    DEF coordinates are lower-left locations of oriented instance bounding boxes;
    exact pin locations and standard-cell dimensions need LEF/OpenDB information.
    """
    if not stage:
        raise ValueError("Explicit DEF stage required")
    path = Path(path)
    checksum = sha(path)
    selected_nets = None if selected_nets is None else set(selected_nets)
    selected_instances = None if selected_instances is None else set(selected_instances)
    components, nets, power_nets = {}, {}, {}
    counts, declared, placements = Counter(), {}, Counter()
    scale, design, die, section = None, None, None, None
    record, first_line = [], None
    total_records = 0

    def consume(text, line):
        nonlocal total_records
        total_records += 1
        if total_records > max_records:
            raise ValueError("DEF record budget exhausted")
        counts[section] += 1
        evidence = _evidence(path, line, checksum)
        if section == "COMPONENTS":
            header = re.match(r"\s*-\s+(\S+)\s+(\S+)", text)
            if not header:
                raise ValueError("Malformed DEF component")
            name, master = _name(header[1]), _name(header[2])
            placement = re.search(r"\+\s+(PLACED|FIXED|COVER)\s+\(\s*([-+]?\d+)\s+([-+]?\d+)\s*\)\s+(\S+)", text)
            status = placement[1] if placement else "UNPLACED"
            placements[status] += 1
            if selected_instances is not None and name not in selected_instances:
                return
            if name in components:
                raise ValueError("Duplicate DEF instance: " + name)
            orient = placement[4] if placement else None
            if orient and orient not in ORIENTATIONS:
                raise ValueError("Unsupported DEF orientation")
            source = re.search(r"\+\s+SOURCE\s+(\S+)", text)
            components[name] = {"master": master, "status": status,
                "source": source[1] if source else None,
                "location_um": [int(placement[2]) / scale, int(placement[3]) / scale] if placement else None,
                "orientation": orient, "evidence": evidence}
        elif section in ("NETS", "SPECIALNETS"):
            header = re.match(r"\s*-\s+(\S+)", text)
            if not header:
                raise ValueError("Malformed DEF net")
            name = _name(header[1])
            if section == "SPECIALNETS" and not include_special:
                return
            if section == "NETS" and selected_nets is not None and name not in selected_nets:
                return
            target = power_nets if section == "SPECIALNETS" else nets
            if name in target:
                raise ValueError("Duplicate DEF net: " + name)
            prefix = text.split("+", 1)[0]
            connections = [{"instance": _name(a), "pin": _name(b)}
                           for a, b in re.findall(r"\(\s*(\S+)\s+(\S+)\s*\)", prefix)]
            use = re.search(r"\+\s+USE\s+(\S+)", text)
            target[name] = {"connections": connections, "connection_count": len(connections),
                "use": use[1] if use else None, "evidence": evidence,
                **_route_geometry(text, scale)}

    with path.open() as stream:
        for line_number, line in enumerate(stream, 1):
            stripped = line.strip()
            if record:
                record.append(line)
                if ";" in line:
                    consume("".join(record), first_line)
                    record = []
                continue
            if stripped.startswith("UNITS DISTANCE MICRONS"):
                match = re.fullmatch(r"UNITS DISTANCE MICRONS\s+(\d+)\s*;", stripped)
                if not match or int(match[1]) <= 0 or scale is not None:
                    raise ValueError("Missing, repeated or invalid DEF units")
                scale = int(match[1])
            elif stripped.startswith("DESIGN "):
                design = stripped.split()[1]
            elif stripped.startswith("DIEAREA "):
                if scale is None:
                    raise ValueError("DEF units must precede die geometry")
                coordinates = re.findall(r"\(\s*([-+]?\d+)\s+([-+]?\d+)\s*\)", stripped)
                if len(coordinates) != 2:
                    raise ValueError("Only rectangular DEF die areas supported")
                die = [int(value) / scale for pair in coordinates for value in pair]
            elif match := re.fullmatch(r"(COMPONENTS|NETS|SPECIALNETS|PINS)\s+(\d+)\s*;", stripped):
                if scale is None or section is not None or match[1] in declared:
                    raise ValueError("Malformed or repeated DEF section")
                section = match[1]
                declared[section] = int(match[2])
            elif section and stripped == "END " + section:
                if counts[section] != declared[section]:
                    raise ValueError("DEF section count differs from records: " + section)
                section = None
            elif section and stripped.startswith("- "):
                first_line = line_number
                if ";" in line:
                    consume(line, line_number)
                else:
                    record = [line]
    if scale is None or not design or record or section is not None:
        raise ValueError("Incomplete DEF header or section")
    if sha(path) != checksum:
        raise ValueError("DEF changed during ingestion")
    return {"design": design, "stage": stage, "dbu_per_um": scale, "die_bbox_um": die,
        "components": components, "nets": nets, "special_nets": power_nets,
        "section_counts": dict(counts), "placement_status_counts": dict(placements),
        "missing_selected_nets": sorted((selected_nets or set()) - nets.keys()),
        "missing_selected_instances": sorted((selected_instances or set()) - components.keys()),
        "evidence": _evidence(path, 1, checksum), "physical_qualified": False,
        "unknowns": ["Unprovided LEF master dimensions and pin shapes", "Regional routing capacity and DRC legality"]}


def parse_lef(path):
    """Read declared macro sizes/classes for die-clearance and placement context."""
    path = Path(path)
    checksum = sha(path)
    text = path.read_text()
    macros = {}
    for start in re.finditer(r"(?m)^[ \t]*MACRO\s+(\S+)[ \t]*$", text):
        name = start[1]
        end = re.search(r"(?m)^\s*END\s+" + re.escape(name) + r"\s*$", text[start.end():])
        if not end:
            raise ValueError("Unterminated LEF macro")
        block = text[start.end():start.end() + end.start()]
        size = re.findall(r"\bSIZE\s+(" + NUMBER + r")\s+BY\s+(" + NUMBER + r")\s*;", block)
        if len(size) != 1:
            raise ValueError("LEF macro size missing or ambiguous")
        width, height = (_number(v, True) for v in size[0])
        if width == 0 or height == 0:
            raise ValueError("Empty LEF macro size")
        klass = re.search(r"\bCLASS\s+([^;]+);", block)
        if name in macros:
            raise ValueError("Duplicate LEF macro")
        macros[name] = {"width_um": width, "height_um": height,
            "class": klass[1].strip() if klass else None,
            "evidence": _evidence(path, text.count("\n", 0, start.start()) + 1, checksum)}
    if not macros:
        raise ValueError("No LEF macros")
    if sha(path) != checksum:
        raise ValueError("LEF changed during ingestion")
    return {"macros": macros, "evidence": _evidence(path, 1, checksum)}


def macro_context(geometry, libraries):
    """Bounding boxes and raw die-edge clearances; no inferred halo/pin access."""
    masters = {}
    for library in libraries:
        for name, master in library["macros"].items():
            if name in masters and masters[name] != master:
                raise ValueError("Ambiguous LEF master")
            masters[name] = master
    result = []
    for name, component in geometry["components"].items():
        master = masters.get(component["master"])
        if not master or not component["location_um"]:
            continue
        width, height = master["width_um"], master["height_um"]
        if component["orientation"] in ("E", "W", "FE", "FW"):
            width, height = height, width
        x, y = component["location_um"]
        box = [x, y, x + width, y + height]
        die = geometry["die_bbox_um"]
        clearances = dict(left=x-die[0], bottom=y-die[1], right=die[2]-box[2], top=die[3]-box[3]) if die else None
        result.append({"instance": name, "master": component["master"], "bbox_um": box,
            "raw_die_edge_clearance_um": clearances,
            "evidence": [component["evidence"], master["evidence"]],
            "scope": "Oriented master-size box; clearance excludes halos, blockages and pin-access constraints"})
    return result


def parse_spef(path, stage, corner, selected_nets=None, retain_networks=False,
               max_network_elements=2000000):
    """Read detailed SPEF, explicitly retaining capacitance/resistance units.

    Total-cap, grounded-cap and coupling-cap sums are kept separate: their
    definitions must not be silently conflated. A parasitic corner label is
    caller-supplied; the embedded producer/version is retained as evidence.
    """
    if not stage or not corner:
        raise ValueError("Explicit SPEF stage and corner required")
    path = Path(path)
    checksum = sha(path)
    selected_nets = None if selected_nets is None else set(selected_nets)
    names, nets, header, units = {}, {}, {}, {}
    mode, current, current_name, ended, net_count = None, None, None, True, 0
    elements = 0

    def decode(token):
        if token.startswith("*"):
            match = re.match(r"\*(\d+)(.*)$", token)
            if not match or match[1] not in names:
                raise ValueError("SPEF name-map reference missing: " + token)
            return names[match[1]] + match[2]
        return _name(token)

    def pin_name(node, kind):
        delimiter = header.get("DELIMITER", ":")
        if kind == "I" and delimiter in node:
            instance, pin = node.rsplit(delimiter, 1)
            return instance + "/" + pin
        return node

    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        for line_number, line in enumerate(stream, 1):
            fields = line.strip().split()
            if not fields or fields[0].startswith("//"):
                continue
            word = fields[0]
            if word in ("*C_UNIT", "*R_UNIT", "*T_UNIT"):
                if len(fields) != 3 or word in units:
                    raise ValueError("Invalid or repeated SPEF units")
                scale = _number(fields[1], True)
                choices = {"*C_UNIT": {"PF": 1., "FF": .001},
                           "*R_UNIT": {"OHM": 1., "KOHM": 1000.},
                           "*T_UNIT": {"NS": 1., "PS": .001}}
                if scale <= 0 or fields[2] not in choices[word]:
                    raise ValueError("Unsupported SPEF units")
                units[word] = {"scale": scale, "unit": fields[2], "normalized_scale": scale * choices[word][fields[2]]}
                continue
            if word in ("*DESIGN", "*VERSION", "*PROGRAM", "*VENDOR", "*DIVIDER", "*DELIMITER", "*DESIGN_FLOW"):
                header[word[1:]] = line.strip().split(None, 1)[1].strip('"')
                continue
            if word == "*NAME_MAP":
                mode = "map"
                continue
            if word in ("*PORTS", "*CONN", "*CAP", "*RES"):
                mode = word[1:]
                continue
            if word in ("*R_NET", "*D_PNET", "*R_PNET"):
                raise ValueError("Reduced/power SPEF network syntax unsupported")
            if word == "*D_NET":
                if not ended or len(fields) != 3 or "*C_UNIT" not in units or "*R_UNIT" not in units:
                    raise ValueError("SPEF network missing termination or units")
                net_count += 1
                current_name = decode(fields[1])
                ended = False
                current = None
                if selected_nets is None or current_name in selected_nets:
                    if current_name in nets:
                        raise ValueError("Duplicate SPEF net")
                    current = {"name": current_name,
                        "reported_cap_original": _number(fields[2], True),
                        "reported_cap_pf": _number(fields[2], True) * units["*C_UNIT"]["normalized_scale"],
                        "ground_cap_pf": 0., "coupling_cap_pf": 0., "resistance_sum_ohm": 0.,
                        "max_resistor_ohm": 0., "resistor_count": 0, "ground_cap_count": 0,
                        "coupling_cap_count": 0, "connections": [], "evidence": _evidence(path, line_number, checksum)}
                    if retain_networks:
                        current.update(resistors=[], ground_caps=[], coupling_caps=[])
                    nets[current_name] = current
                mode = None
                continue
            if word == "*END":
                if ended:
                    raise ValueError("Unexpected SPEF end")
                ended, current, mode = True, None, None
                continue
            if mode == "map":
                if len(fields) != 2 or not re.fullmatch(r"\*\d+", word):
                    raise ValueError("Malformed SPEF name map")
                if word[1:] in names:
                    raise ValueError("Duplicate SPEF name-map entry")
                names[word[1:]] = _name(fields[1])
                continue
            if current is None:
                continue
            elements += 1
            if elements > max_network_elements:
                raise ValueError("SPEF selected-network budget exhausted")
            if mode == "CONN":
                if word not in ("*I", "*P") or len(fields) < 3 or fields[2] not in ("I", "O", "B"):
                    raise ValueError("Malformed SPEF connection")
                node = decode(fields[1])
                kind, direction = word[1:], fields[2]
                driver = (kind == "I" and direction == "O") or (kind == "P" and direction == "I")
                current["connections"].append({"node": node, "pin": pin_name(node, kind), "kind": kind,
                    "direction": direction, "driver": driver, "line": line_number})
            elif mode == "CAP":
                if len(fields) not in (3, 4) or not fields[0].isdigit():
                    raise ValueError("Malformed detailed SPEF capacitance")
                cap = _number(fields[-1], True) * units["*C_UNIT"]["normalized_scale"]
                nodes = [decode(t) for t in fields[1:-1]]
                if len(nodes) == 1:
                    current["ground_cap_pf"] += cap
                    current["ground_cap_count"] += 1
                    if retain_networks:
                        current["ground_caps"].append({"node": nodes[0], "cap_pf": cap, "line": line_number})
                else:
                    current["coupling_cap_pf"] += cap
                    current["coupling_cap_count"] += 1
                    if retain_networks:
                        current["coupling_caps"].append({"nodes": nodes, "cap_pf": cap, "line": line_number})
            elif mode == "RES":
                if len(fields) != 4 or not fields[0].isdigit():
                    raise ValueError("Malformed detailed SPEF resistance")
                resistance = _number(fields[3], True) * units["*R_UNIT"]["normalized_scale"]
                current["resistance_sum_ohm"] += resistance
                current["max_resistor_ohm"] = max(current["max_resistor_ohm"], resistance)
                current["resistor_count"] += 1
                if retain_networks:
                    current["resistors"].append({"nodes": [decode(fields[1]), decode(fields[2])],
                        "resistance_ohm": resistance, "line": line_number})
    if not ended or not nets or not header.get("DESIGN"):
        raise ValueError("Incomplete SPEF or no selected networks found")
    if sha(path) != checksum:
        raise ValueError("SPEF changed during ingestion")
    return {"stage": stage, "corner": corner, "producer": header, "units": units,
        "nets": nets, "network_count": net_count, "name_map_count": len(names),
        "retained_networks": retain_networks,
        "missing_selected_nets": sorted((selected_nets or set()) - nets.keys()),
        "evidence": _evidence(path, 1, checksum), "physical_qualified": False,
        "unknowns": [PIN_CAP_WARNING, "Corner association requires the flow manifest; producer version is not a PDK identity"]}


def rc_path(net, load_pin, driver_pin=None, coupling_factor=0.):
    """Physical RC topology and a grounded-cap tree first moment when justified.

    The minimum-resistance graph path is not the effective resistance of a mesh.
    Elmore wire-RC is returned only for a connected resistor tree. Coupling is
    ignored by default; a nonzero factor is an explicit scenario assumption.
    """
    if not 0 <= coupling_factor <= 2 or not math.isfinite(coupling_factor):
        raise ValueError("Coupling factor must be an explicit finite scenario in [0, 2]")
    if "resistors" not in net:
        raise ValueError("Reparse selected SPEF networks with retain_networks=True")
    connections = net["connections"]
    drivers = [c for c in connections if c["pin"] == driver_pin] if driver_pin else [c for c in connections if c["driver"]]
    loads = [c for c in connections if c["pin"] == load_pin]
    base = {"net": net["name"], "load_pin": load_pin, "driver_pin": driver_pin,
            "evidence": net["evidence"], "coupling_factor": coupling_factor,
            "minimum_series_path_ohm": None, "tree_wire_first_moment_ns": None,
            "scope": PIN_CAP_WARNING}
    if len(drivers) != 1 or len(loads) != 1:
        return {**base, "status": "ambiguous_or_missing_connection"}
    root, sink = drivers[0]["node"], loads[0]["node"]
    base["driver_pin"] = drivers[0]["pin"]
    graph = defaultdict(list)
    for index, element in enumerate(net["resistors"]):
        a, b = element["nodes"]
        graph[a].append((b, element["resistance_ohm"], index))
        graph[b].append((a, element["resistance_ohm"], index))
    distances, prior, queue = {root: 0.}, {}, [(0., root)]
    while queue:
        distance, node = heapq.heappop(queue)
        if distance != distances[node]:
            continue
        for other, resistance, edge in graph[node]:
            candidate = distance + resistance
            if candidate < distances.get(other, math.inf):
                distances[other], prior[other] = candidate, (node, edge)
                heapq.heappush(queue, (candidate, other))
    if sink not in distances:
        return {**base, "status": "disconnected_resistor_graph"}
    edge_path, node = [], sink
    while node != root:
        parent, edge = prior[node]
        edge_path.append(edge)
        node = parent
    base.update(minimum_series_path_ohm=distances[sink], resistor_path_lines=[net["resistors"][i]["line"] for i in reversed(edge_path)],
                connected_resistor_nodes=len(distances), resistor_graph_nodes=len(graph))
    connected_edges = sum(1 for r in net["resistors"] if all(n in distances for n in r["nodes"]))
    if len(distances) != len(graph) or connected_edges != len(distances) - 1:
        return {**base, "status": "mesh_or_disconnected_branches_no_tree_delay"}
    capacities = defaultdict(float)
    for cap in net["ground_caps"]:
        capacities[cap["node"]] += cap["cap_pf"]
    for cap in net["coupling_caps"]:
        for node in cap["nodes"]:
            if node in distances:
                capacities[node] += coupling_factor * cap["cap_pf"]
    if any(node not in distances and cap > 0 for node, cap in capacities.items()):
        return {**base, "status": "capacitor_node_disconnected_no_tree_delay"}
    parent, order, stack = {root: None}, [], [root]
    while stack:
        node = stack.pop()
        order.append(node)
        for other, _, _ in graph[node]:
            if other not in parent:
                parent[other] = node
                stack.append(other)
    downstream = dict(capacities)
    for node in reversed(order):
        if parent[node] is not None:
            downstream[parent[node]] = downstream.get(parent[node], 0.) + downstream.get(node, 0.)
    moment_pf_ohm, node = 0., sink
    while node != root:
        ancestor, edge = prior[node]
        moment_pf_ohm += net["resistors"][edge]["resistance_ohm"] * downstream.get(node, 0.)
        node = ancestor
    return {**base, "status": "tree_wire_rc_only", "tree_wire_first_moment_ns": moment_pf_ohm / 1000.,
            "included_ground_cap_pf": sum(capacities.values())}


def parse_congestion(path, stage):
    """Retain each OpenROAD congestion table; last measurement is not the only one."""
    path = Path(path)
    checksum = sha(path)
    tables, rows, start = [], [], None
    regex = re.compile(r"^\s*(\S+)\s+(\d+)\s+(\d+)\s+(" + NUMBER + r")%\s+(\d+)\s*/\s*(\d+)\s*/\s*(\d+)\s*$")
    def finish():
        nonlocal rows, start
        if rows:
            tables.append({"layers": rows, "evidence": _evidence(path, start, checksum)})
        rows, start = [], None
    with path.open() as stream:
        for line_number, line in enumerate(stream, 1):
            if "Resource" in line and "Demand" in line and "Overflow" in line:
                finish()
                start = line_number
            elif start is not None and (match := regex.match(line)):
                resource, demand = int(match[2]), int(match[3])
                rows.append({"layer": match[1], "resource": resource, "demand": demand,
                    "reported_usage_percent": _number(match[4], True), "max_horizontal_overflow": int(match[5]),
                    "max_vertical_overflow": int(match[6]), "total_overflow": int(match[7]),
                    "evidence": _evidence(path, line_number, checksum)})
            elif rows and line.strip() and not set(line.strip()) <= {"-"}:
                finish()
    finish()
    if not tables:
        raise ValueError("No explicit per-layer congestion report")
    wirelengths = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        match = re.search(r"Total wirelength:\s*(" + NUMBER + r")\s+um\b", line)
        if match:
            wirelengths.append({"value_um": _number(match[1], True), "evidence": _evidence(path, number, checksum)})
    if sha(path) != checksum:
        raise ValueError("Congestion report changed during ingestion")
    return {"stage": stage, "tables": tables, "final_table": tables[-1], "wirelength_measurements": wirelengths,
        "scope": "Layer aggregates; local congestion/pin access requires grid/guide or OpenDB evidence", "physical_qualified": False}


def analyze_paths(sta_report, geometry, parasitics=None, bin_um=100., max_paths=1000):
    """Join timing to physical records, exposing unknown matches instead of guesses."""
    if not math.isfinite(bin_um) or bin_um <= 0:
        raise ValueError("Positive physical clustering scale required")
    paths = [p for p in sta_report["paths"] if p["slack_ns"] < 0]
    if len(paths) > max_paths:
        raise ValueError("Physical path analysis budget exhausted")
    if parasitics and parasitics["stage"] != geometry["stage"]:
        raise ValueError("Geometry/parasitic stage mismatch")
    if any(p["stage"] != geometry["stage"] for p in sta_report["paths"]):
        raise ValueError("Timing/geometry stage mismatch")
    if parasitics and any(p["corner"] != parasitics["corner"] for p in paths):
        raise ValueError("Timing/parasitic corner association mismatch")
    if parasitics and parasitics["producer"]["DESIGN"] != geometry["design"]:
        raise ValueError("Geometry/parasitic design identity mismatch")
    clusters, cells, nets, results = defaultdict(set), Counter(), Counter(), []
    unknown_instances, unknown_nets = set(), set()
    rc_cache = {}
    for index, path in enumerate(paths):
        instances = {t["pin"].rsplit("/", 1)[0] for t in path["transitions"] if t.get("phase") == "data" and "/" in t["pin"]}
        points = []
        for instance in sorted(instances):
            component = geometry["components"].get(instance)
            if not component or component["location_um"] is None:
                unknown_instances.add(instance)
                continue
            point = component["location_um"]
            points.append(point)
            cells[instance] += 1
            clusters[(math.floor(point[0] / bin_um), math.floor(point[1] / bin_um))].add(instance)
        net_rows = [n for n in path["nets"] if n.get("phase") == "data"]
        for name in {n["name"] for n in net_rows}:
            nets[name] += 1
            if name not in geometry["nets"]:
                unknown_nets.add(name)
        joins = []
        for transition in path["transitions"]:
            if transition.get("phase") != "data" or transition.get("arc_kind") != "net_or_port":
                continue
            preceding = [n for n in net_rows if n["line"] < transition["line"]]
            if not preceding:
                continue
            net_name = max(preceding, key=lambda n: n["line"])["name"]
            route = geometry["nets"].get(net_name)
            spef = parasitics["nets"].get(net_name) if parasitics else None
            row = {"net": net_name, "load_pin": transition["pin"], "reported_net_increment_ns": transition["delay_ns"],
                "timing_evidence": {**path["evidence"], "line": transition["line"]},
                "route_length_um": route["planar_centerline_length_um"] if route else None,
                "known_axis_aligned_route_length_um": route["known_axis_aligned_length_um"] if route else None,
                "route_geometry_limits": route["unsupported_features"] if route else None,
                "route_evidence": route["evidence"] if route else None,
                "spef_reported_cap_pf": spef["reported_cap_pf"] if spef else None,
                "spef_coupling_cap_pf": spef["coupling_cap_pf"] if spef else None,
                "spef_evidence": spef["evidence"] if spef else None}
            if spef and "resistors" in spef:
                key = (net_name, transition["pin"])
                if key not in rc_cache:
                    rc_cache[key] = rc_path(spef, transition["pin"])
                row["wire_rc_analysis"] = rc_cache[key]
            joins.append(row)
        results.append({"path_index": index, "start": path["start"], "end": path["end"],
            "corner": path["corner"], "slack_ns": path["slack_ns"], "placed_instance_count": len(points),
            "instance_location_bbox_um": _bbox(points), "physical_nets": joins,
            "scope": "Locations are DEF instance lower-lefts, not pin positions"})
    shared_nets = []
    for name, coverage in nets.most_common():
        route = geometry["nets"].get(name)
        spef = parasitics["nets"].get(name) if parasitics else None
        shared_nets.append({"name": name, "failing_path_coverage": coverage,
            "route_length_um": route["planar_centerline_length_um"] if route else None,
            "known_axis_aligned_route_length_um": route["known_axis_aligned_length_um"] if route else None,
            "route_layers": route["centerline_length_um_by_layer"] if route else None,
            "reported_cap_pf": spef["reported_cap_pf"] if spef else None,
            "resistance_sum_ohm": spef["resistance_sum_ohm"] if spef else None,
            "evidence": [r["evidence"] for r in (route, spef) if r]})
    return {"paths": results, "shared_placed_instances": cells.most_common(), "shared_physical_nets": shared_nets,
        "location_clusters": [{"grid_index": list(cell), "bin_um": bin_um, "distinct_instances": len(names),
                              "instances": sorted(names)} for cell, names in sorted(clusters.items())],
        "missing_instances": sorted(unknown_instances), "missing_nets": sorted(unknown_nets),
        "evidence": {"timing": sta_report["evidence_id"], "geometry": geometry["evidence"],
                     "parasitics": parasitics["evidence"] if parasitics else None},
        "physical_qualified": False,
        "unknowns": [PIN_CAP_WARNING, "Input equivalence across stages must be independently established",
                     "Cell area/density and pin access need master/pin geometry, not instance counts",
                     "Regional congestion needs routing-grid demand/capacity; layer aggregates are insufficient"]}


def _json_key_lines(text, requested):
    """Locate selected JSON object keys without guessing from duplicate strings."""
    lines = [match.start() for match in re.finditer("\n", text)]
    stack, result = [], {}
    token_pattern = re.compile(r'"(?:\\.|[^"\\])*"|[{}\[\],:]')
    for match in token_pattern.finditer(text):
        token = match[0]
        if token in ("{", "["):
            path = ()
            if stack:
                parent = stack[-1]
                path = parent["path"] + ((parent["key"] if parent["kind"] == "{" else parent["index"]),)
            stack.append({"kind": token, "path": path, "key": None, "index": 0, "expect_key": token == "{"})
        elif token in ("}", "]"):
            stack.pop()
        elif token == ",":
            if stack[-1]["kind"] == "{":
                stack[-1].update(expect_key=True, key=None)
            else:
                stack[-1]["index"] += 1
        elif token.startswith('"') and stack and stack[-1]["kind"] == "{" and stack[-1]["expect_key"]:
            frame = stack[-1]
            frame["key"] = json.loads(token)
            frame["expect_key"] = False
            path = frame["path"] + (frame["key"],)
            if path in requested:
                result[path] = bisect.bisect_left(lines, match.start()) + 1
    return result


def map_yosys_origins(path, selected_nets, module=None):
    """Exact semantic-net attribution from native Yosys metadata, never RTL guessing.

    Post-repair nets commonly have no synthesis counterpart. Physical cell IDs
    may differ from the pre-Verilog-renaming Yosys JSON; this function deliberately
    does not invent a cell-ID correspondence or trace through logic by name.
    """
    path = Path(path)
    checksum = sha(path)
    text = path.read_text()
    document = json.loads(text)
    modules = document.get("modules", {})
    if module is None:
        candidates = [name for name, value in modules.items() if value.get("cells")]
        if len(candidates) != 1:
            raise ValueError("Select the exact top module for Yosys source attribution")
        module = candidates[0]
    if module not in modules:
        raise ValueError("Yosys module not present")
    names = set(selected_nets)
    requested = {("modules", module, "netnames", name) for name in names}
    locations = _json_key_lines(text, requested)
    records = {}
    for name in sorted(names):
        net = modules[module].get("netnames", {}).get(name)
        if net is None:
            records[name] = {"status": "no_exact_synthesis_net", "references": [],
                "evidence": _evidence(path, 1, checksum),
                "unknowns": ["May be repair-created, renamed or absent; no fuzzy name mapping was made"]}
            continue
        attributes = net.get("attributes", {})
        source = attributes.get("src")
        references = []
        for item in source.split("|") if isinstance(source, str) else []:
            match = re.fullmatch(r"(.+):(\d+)\.(\d+)-(\d+)\.(\d+)", item)
            if match:
                references.append({"path": match[1], "start_line": int(match[2]), "start_column": int(match[3]),
                                   "end_line": int(match[4]), "end_column": int(match[5])})
            else:
                references.append({"unparsed_source_attribute": item})
        key = ("modules", module, "netnames", name)
        if key not in locations:
            raise ValueError("Yosys JSON source-key location unavailable")
        records[name] = {"status": "exact_name_attributed" if references else "exact_name_without_source_attribute",
            "references": references, "bits": net.get("bits"), "hdlname": attributes.get("hdlname"),
            "evidence": {**_evidence(path, locations[key], checksum),
                         "json_pointer": "/modules/" + module.replace("~", "~0").replace("/", "~1") + "/netnames/" + name.replace("~", "~0").replace("/", "~1")},
            "unknowns": ["Metadata attribution only; original source bytes and full post-repair cell equivalence are not independently proven"]}
    if sha(path) != checksum:
        raise ValueError("Yosys metadata changed during ingestion")
    return {"module": module, "producer": document.get("creator"), "nets": records,
            "evidence": _evidence(path, 1, checksum), "physical_qualified": False}


def compare_native_inventory(geometry, instances_path, nets_path, receipt_path):
    """Compare DEF interpretation with a hash-bound native OpenDB export.

    A remote result must already have been authenticated by its execution
    backend. This verifies exported file/source agreement, not a GitHub signature.
    Power-net wildcard connectivity is deliberately not counted as literal pins.
    """
    receipt_path = Path(receipt_path)
    receipt = json.loads(receipt_path.read_text())
    files = receipt.get("files", {})
    for path in (Path(instances_path), Path(nets_path)):
        if files.get(path.name) != sha(path):
            raise ValueError("Native inventory differs from result manifest")
    if receipt.get("execution_status") != "completed" or receipt.get("source", {}).get("source_stage") != geometry["stage"]:
        raise ValueError("Native receipt is incomplete or from a different physical stage")
    if files.get("clean.def") != geometry["evidence"]["sha256"]:
        raise ValueError("Native export and analyzed DEF differ")
    scale = receipt.get("geometry", {}).get("dbu")
    if type(scale) is not int or scale <= 0 or scale != geometry["dbu_per_um"]:
        raise ValueError("Native database unit mismatch")
    orientation = {"R0": "N", "R90": "W", "R180": "S", "R270": "E",
                   "MY": "FN", "MX": "FS", "MYR90": "FE", "MXR90": "FW"}
    status = {"PLACED": "PLACED", "FIRM": "FIXED", "LOCKED": "FIXED",
              "COVER": "COVER", "NONE": "UNPLACED", "UNPLACED": "UNPLACED"}
    mismatches, matched_instances, matched_nets = [], 0, 0
    native_instances, native_nets = set(), set()
    instance_hash, net_hash = sha(instances_path), sha(nets_path)
    with Path(instances_path).open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if set(reader.fieldnames or []) != {"instance", "master", "x_dbu", "y_dbu", "orientation", "status"}:
            raise ValueError("Unsupported native instance inventory columns")
        for line, row in enumerate(reader, 2):
            name = _name(row["instance"])
            if name in native_instances:
                raise ValueError("Duplicate native instance")
            native_instances.add(name)
            if name not in geometry["components"]:
                continue
            component = geometry["components"][name]
            try:
                xy = [int(row["x_dbu"]) / scale, int(row["y_dbu"]) / scale]
            except (ValueError, TypeError):
                xy = None
            expected = {"master": component["master"], "location_um": component["location_um"],
                        "orientation": component["orientation"], "status": component["status"]}
            actual_status = status.get(row["status"])
            actual = {"master": _name(row["master"]), "location_um": None if actual_status == "UNPLACED" else xy,
                      "orientation": None if actual_status == "UNPLACED" else orientation.get(row["orientation"]), "status": actual_status}
            if expected != actual:
                mismatches.append({"instance": name, "expected_def": expected, "actual_native": actual,
                                   "evidence": _evidence(instances_path, line, instance_hash)})
            else:
                matched_instances += 1
    with Path(nets_path).open(newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if set(reader.fieldnames or []) != {"net", "instance_pins", "boundary_pins", "signal_type"}:
            raise ValueError("Unsupported native net inventory columns")
        for line, row in enumerate(reader, 2):
            name = _name(row["net"])
            if name in native_nets:
                raise ValueError("Duplicate native net")
            native_nets.add(name)
            net = geometry["nets"].get(name)
            if net is None:
                continue
            instance_pins = sum(c["instance"] != "PIN" for c in net["connections"])
            boundary_pins = sum(c["instance"] == "PIN" for c in net["connections"])
            if instance_pins != int(row["instance_pins"]) or boundary_pins != int(row["boundary_pins"]) or (net["use"] and net["use"] != row["signal_type"]):
                mismatches.append({"net": name, "def_instance_pins": instance_pins, "def_boundary_pins": boundary_pins,
                    "actual_native": row, "evidence": _evidence(nets_path, line, net_hash)})
            else:
                matched_nets += 1
    missing_instances = sorted(geometry["components"].keys() - native_instances)
    missing_nets = sorted(geometry["nets"].keys() - native_nets)
    inventory_matches = (len(native_instances) == geometry["section_counts"].get("COMPONENTS")
                         and len(native_nets) == geometry["section_counts"].get("NETS", 0) + geometry["section_counts"].get("SPECIALNETS", 0))
    return {"agreement": not mismatches and not missing_instances and not missing_nets and inventory_matches,
        "selected_instances_matched": matched_instances, "selected_nets_matched": matched_nets,
        "native_instance_count": len(native_instances), "native_net_count": len(native_nets),
        "mismatches": mismatches, "missing_instances": missing_instances, "missing_nets": missing_nets,
        "inventory_counts_match": inventory_matches, "native_openroad_version": receipt.get("actual_openroad_version"),
        "source_run": receipt.get("run_id"), "evidence": {"def": geometry["evidence"],
            "native_result": _evidence(receipt_path, 1, sha(receipt_path)),
            "instances": _evidence(instances_path, 1, instance_hash), "nets": _evidence(nets_path, 1, net_hash)},
        "scope": "DEF placement/master/orientation/status and signal-net degree agree with native inventory; no timing or DRC signoff", "physical_qualified": False}
