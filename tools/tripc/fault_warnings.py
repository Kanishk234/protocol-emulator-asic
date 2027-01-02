"""Conservative compile-time and host-load warnings for frozen v1.1.0 chip faults.

Default target is `v1.2`, where all 21 documented `v1.1.0` chip faults are fixed.
Pass `chip_version="v1.1.0"` (or `tripc --chip-version v1.1.0`) to check frozen
`v1.1.0` errata #160, #166, #172, and #173 with zero RTL mutation and zero
changes to emitted firmware images. Shared by both `tripc` and `tools/host/`
because every check operates strictly on the encoded image dictionary (`pins`,
`connect`, `lanes`, `routines`, `sram`) — never by regex-scanning raw `.trw`
hex literals (which contain CRC constants, Manchester tables, and HID data).

Soundiness / conservative limits (explicitly NOT proven safe by 0 warnings):
- Dynamic host SPI writes issued after load (e.g., runtime HOST_IN CTRL words).
- Indirect or table-loaded command words (`ld`) and ALU expressions that widen
  to UNKNOWN (>8 possible values or runtime-dependent inputs).
- Dynamic cross-lane interleaving, external pin phase, slot-emitted `SAMPLE`
  pairs across reflex firings, or variable-delay `GAP` values that may still
  align two `SAMPLE` commands on the same clock (#172).
- Runtime `SETN rx` timing relative to an active `SHIFT_RX` word (#160) — this
  checker warns whenever a `SETN rx` CTRL word can reach a `shift_rx` unit.
- Opaque register-only images missing `pins` / `connect` / `lanes` metadata
  cannot be proven safe and return an empty warning list (see `has_provenance`).
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Collection

import tripwire_spec as S

# Canonical versioned registry of checks targeted by Issue #30.
CHIP_FAULT_REGISTRY: dict[str, dict[str, Any]] = {
    "160": {
        "versions": ("v1.1.0",),
        "rtl_ref": "src/trw_pin_rx.v:189-197",
        "certainty": "conditional",
        "summary": "SETN rx sent to a unit configured with rxmode=shift_rx does not return SHIFT_RX state to S_IDLE (one wrong word can arrive first).",
        "remediation": "Send SETN rx only while the line is idle, or verify no SHIFT_RX word is in progress.",
    },
    "166": {
        "versions": ("v1.1.0",),
        "rtl_ref": "src/trw_pin_bs.v:320",
        "certainty": "conditional",
        "summary": "U0 bitsync TX has stuff_n>0 and connected U0.tx with no delim or LINE CRC/SE0 terminator; a trailing stuff bit is sent if nothing follows.",
        "remediation": "Follow stuffed TX data with a CRC (`LINE` bit [3]), `SE0` (bit [4], which appends J), or configure `delim=flag` / `delim=se0`.",
    },
    "172": {
        "versions": ("v1.1.0",),
        "rtl_ref": "src/trw_pin_tx.v:346-358",
        "certainty": "conditional",
        "summary": "Two SAMPLE commands can be emitted to the same unit without an intervening timing spacer; if due on the same clock, one bit is dropped without OVERRUN.",
        "remediation": "Insert at least one clock of spacing (e.g., `GAP >= 1`, `CLK`, `WAIT`, or `SYNC`) between consecutive SAMPLE commands to the same unit.",
    },
    "173": {
        "versions": ("v1.1.0",),
        "rtl_ref": "src/trw_pin_bs.v:184-193",
        "certainty": "definite",
        "summary": "JAM command with bit [0]=1 and bit [4]=0 (bits [2:1]=00) routed to U0 bitsync drives the line instead of being ignored (violates P28 / D-063).",
        "remediation": "Do not send JAM with bit [0] set and bit [4] clear; to disarm an armed error JAM, set bit [4] as well (0xB011).",
    },
}

SOUNDINESS_LIMITS = (
    "0 warnings does NOT prove a program is fault-free on v1.1.0 silicon. "
    "Dynamic host-injected CTRL words, table/LD-computed commands, variable-delay "
    "GAP spacing, and cross-lane timing interleavings are outside static proof."
)

_MAX_CONST_SET = 8
_CMD_GAP = S.PIN_CMD["GAP"]
_CMD_CLK = S.PIN_CMD["CLK"]
_CMD_SYNC = S.PIN_CMD["SYNC"]
_CMD_SETN = S.PIN_CMD["SETN"]
_CMD_WAIT = S.PIN_CMD["WAIT"]
_CMD_SAMPLE = S.PIN_CMD["SAMPLE"]
_CMD_LINE = S.PIN_CMD["LINE"]
_CMD_JAM = S.PIN_CMD["JAM"]
_TAG_DATA = S.TAGS["DATA"]
_TAG_CTRL = S.TAGS["CTRL"]


@dataclass(frozen=True)
class FaultWarning:
    fault_id: str
    certainty: str
    chip_version: str
    unit: str
    location: str
    construct: str
    rtl_ref: str
    message: str
    remediation: str

    def format(self) -> str:
        return (
            f"[fault #{self.fault_id} | {self.certainty} | {self.chip_version}] "
            f"{self.unit} @ {self.location} ({self.construct}): {self.message} "
            f"Fix: {self.remediation} ({self.rtl_ref})"
        )

    def to_dict(self) -> dict[str, str]:
        return {
            "fault_id": self.fault_id,
            "certainty": self.certainty,
            "chip_version": self.chip_version,
            "unit": self.unit,
            "location": self.location,
            "construct": self.construct,
            "rtl_ref": self.rtl_ref,
            "message": self.message,
            "remediation": self.remediation,
        }


def _slot_field(word: int, name: str) -> int:
    lsb, width = S.SLOT_FIELDS[name]
    return (word >> lsb) & ((1 << width) - 1)


def _rfield(word: int, bounds: tuple[int, int]) -> int:
    hi, lo = bounds
    return (word >> lo) & ((1 << (hi - lo + 1)) - 1)


def _join_sets(a: frozenset[int] | None, b: frozenset[int] | None) -> frozenset[int] | None:
    if a is None or b is None:
        return None
    u = a | b
    return None if len(u) > _MAX_CONST_SET else u


def _binop_sets(
    op_name: str,
    a: frozenset[int] | None,
    b: frozenset[int] | None,
) -> frozenset[int] | None:
    if op_name == "MOV":
        return a
    if op_name == "MOVB":
        return b
    if a is None or b is None:
        return None
    out: set[int] = set()
    for x in a:
        for y in b:
            if op_name == "ADD":
                v = (x + y) & 0xFFFF
            elif op_name == "SUB":
                v = (x - y) & 0xFFFF
            elif op_name == "AND":
                v = x & y
            elif op_name == "OR":
                v = x | y
            elif op_name == "XOR":
                v = x ^ y
            elif op_name == "SHL":
                v = (x << (y & 15)) & 0xFFFF
            elif op_name == "SHR":
                v = x >> (y & 15)
            else:
                return None
            out.add(v)
            if len(out) > _MAX_CONST_SET:
                return None
    return frozenset(out)


_OP_NAME_BY_CODE = {code: name for name, code in S.OPS.items()}
_CTRL_NAME_BY_CODE = {code: name for name, (code, _) in S.ROUTINE_CTRL.items()}
_TAG_NAME_BY_CODE = {code: name for name, code in S.TAGS.items()}


def _has_provenance(image: dict[str, Any]) -> bool:
    return isinstance(image, dict) and all(k in image for k in ("pins", "connect", "lanes"))


def _build_route_map(connections: list[Any]) -> dict[str, list[tuple[str, int]]]:
    """Map producer port (e.g. 'L0.O0') -> list of (unit 'U0', accept_mask)."""
    routes: dict[str, list[tuple[str, int]]] = {}
    for entry in connections:
        if len(entry) != 4:
            continue
        dst, src, _mode, accept = entry
        if dst.endswith(".tx") and dst.startswith("U"):
            unit = dst.split(".", 1)[0]
            routes.setdefault(src, []).append((unit, int(accept)))
    return routes


def _decode_routine_inst(word: int) -> tuple[str, dict[str, int]]:
    if not (word >> (S.ROUTINE_BITS - 1)):
        f = S.ROUTINE_ALU_FIELDS
        return "ALU", {k: _rfield(word, b) for k, b in f.items()}
    sub = _rfield(word, S.ROUTINE_CTRL_SUB)
    kind = _CTRL_NAME_BY_CODE.get(sub, "UNKNOWN")
    if kind == "UNKNOWN":
        return "UNKNOWN", {}
    _, f = S.ROUTINE_CTRL[kind]
    return kind, {k: _rfield(word, b) for k, b in f.items()}


def _is_bitsync_enabled(ucfg: dict[str, Any]) -> bool:
    """Matches src/trw_pin_unit.v:117-119 (BITSYNC active iff both txmode and rxmode are bitsync)."""
    return ucfg.get("txmode") == "bitsync" and ucfg.get("rxmode") == "bitsync"


def _analyze_routine(
    name: str,
    words: list[int],
    lane_k: list[int],
    caller_port_routes: dict[str, list[tuple[str, int]]],
    pins: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Monotone forward dataflow over one routine CFG.

    Returns:
      - ctrl_emissions: list of (pc, port_name, const_set_or_None)
      - data_ports: set of port_names receiving DATA tokens
      - sample_collisions: list of (pc, port_name, unit) where two SAMPLEs have no spacer
    """
    n = len(words)
    if n == 0:
        return {"ctrl_emissions": [], "data_ports": set(), "sample_collisions": []}

    decoded = [_decode_routine_inst(w) for w in words]
    # Abstract state at each PC: (regs: tuple of 4 frozenset|None, last_smp_units: frozenset[str])
    # Initially all registers unknown (caller arg r0 is unknown statically) and no pending SAMPLE.
    init_regs: tuple[frozenset[int] | None, ...] = (None, None, None, None)
    # Track last-was-SAMPLE conservatively across merges via set union of units whose most recent
    # emitted token on some reachable path was SAMPLE with no intervening timing spacer.
    in_regs: list[list[frozenset[int] | None] | None] = [None] * n
    in_smp: list[set[str]] = [set() for _ in range(n)]
    in_regs[0] = list(init_regs)

    work: deque[int] = deque([0])
    in_work: set[int] = {0}
    max_iters = max(64, n * 16)
    iters = 0

    ctrl_emits_by_pc: dict[tuple[int, str], frozenset[int] | None] = {}
    ctrl_seen_unknown: set[tuple[int, str]] = set()
    data_ports: set[str] = set()
    sample_collisions: set[tuple[int, str, str]] = set()

    while work and iters < max_iters:
        iters += 1
        pc = work.popleft()
        in_work.discard(pc)
        regs = list(in_regs[pc]) if in_regs[pc] is not None else [None, None, None, None]
        smp_units = set(in_smp[pc])
        kind, fields = decoded[pc]

        succs: list[int] = [pc + 1] if pc + 1 < n else []

        if kind == "LDI":
            regs[fields["rd"]] = frozenset((fields["imm"] & 0x3FF,))
        elif kind == "LDIH":
            rd = fields["rd"]
            hi = (fields["imm"] & 0x3F) << 10
            cur = regs[rd]
            if cur is not None:
                regs[rd] = frozenset(((v & 0x03FF) | hi) for v in cur)
            else:
                regs[rd] = None
        elif kind == "SYS":
            fn = fields["fn"]
            arg = fields["arg"]
            if fn == S.SYS["RET"]:
                succs = []
            elif fn == S.SYS["GETK"]:
                rd = arg & 3
                ki = (arg >> 2) & 3
                regs[rd] = frozenset((lane_k[ki] & 0xFFFF,)) if ki < len(lane_k) else None
            elif fn == S.SYS["GETT"]:
                regs[arg & 3] = None
        elif kind == "LD":
            regs[fields["rd"]] = None
        elif kind == "ALU":
            op_name = _OP_NAME_BY_CODE.get(fields["op"], "")
            ra_s = regs[fields["ra"]]
            b_s = frozenset((fields["b"] & 0x3F,)) if fields["bs"] else regs[fields["b"] & 3]
            if op_name in ("MOV", "MOVB", "ADD", "SUB", "AND", "OR", "XOR", "SHL", "SHR"):
                regs[fields["rd"]] = _binop_sets(op_name, ra_s, b_s)
            else:
                regs[fields["rd"]] = None
        elif kind == "BR":
            off = fields["off"]
            # signed offset field
            hi, lo = S.ROUTINE_CTRL["BR"][1]["off"]
            width = hi - lo + 1
            if off & (1 << (width - 1)):
                off -= 1 << width
            tgt = pc + 1 + off
            succs = []
            if fields["cond"] == S.BR_COND["always"]:
                if 0 <= tgt < n:
                    succs.append(tgt)
            else:
                if pc + 1 < n:
                    succs.append(pc + 1)
                if 0 <= tgt < n:
                    succs.append(tgt)
        elif kind == "DJNZ":
            off = fields["off"]
            hi, lo = S.ROUTINE_CTRL["DJNZ"][1]["off"]
            width = hi - lo + 1
            if off & (1 << (width - 1)):
                off -= 1 << width
            tgt = pc + 1 + off
            regs[fields["rd"]] = None  # widen loop counter conservatively
            succs = []
            if pc + 1 < n:
                succs.append(pc + 1)
            if 0 <= tgt < n:
                succs.append(tgt)
        elif kind == "OUT":
            pname = f"O{fields['port']}"
            tag = fields["tag"]
            if tag == _TAG_DATA:
                data_ports.add(pname)
                # DATA consumes time on shifting/pulse TX modes; in `level` mode DATA acts as LEVEL (0 delay).
                for u, accept in caller_port_routes.get(pname, []):
                    if accept & (1 << _TAG_DATA):
                        if pins.get(u, {}).get("txmode") in ("shift", "pulse"):
                            smp_units.discard(u)
            elif tag == _TAG_CTRL:
                vals = regs[fields["ra"]]
                key = (pc, pname)
                if vals is None:
                    ctrl_seen_unknown.add(key)
                    ctrl_emits_by_pc[key] = None
                elif key not in ctrl_seen_unknown:
                    prev = ctrl_emits_by_pc.get(key)
                    merged = vals if prev is None else _join_sets(prev, vals)
                    if merged is None:
                        ctrl_seen_unknown.add(key)
                    ctrl_emits_by_pc[key] = merged
                # Track #172 SAMPLE-to-SAMPLE spacing on each connected unit.
                for u, accept in caller_port_routes.get(pname, []):
                    if not (accept & (1 << _TAG_CTRL)):
                        continue
                    if vals is None:
                        smp_units.discard(u)
                        continue
                    ops = {v >> 12 for v in vals}
                    is_sample = _CMD_SAMPLE in ops
                    all_sample = ops == {_CMD_SAMPLE}
                    has_spacer = any(
                        (v >> 12) in (_CMD_CLK, _CMD_SYNC, _CMD_WAIT)
                        or ((v >> 12) == _CMD_GAP and (v & 0x0FFF) > 0)
                        for v in vals
                    )
                    if is_sample and u in smp_units:
                        sample_collisions.add((pc, pname, u))
                    if all_sample:
                        smp_units.add(u)
                    elif has_spacer and not is_sample:
                        smp_units.discard(u)

        for nxt in succs:
            changed = False
            if in_regs[nxt] is None:
                in_regs[nxt] = list(regs)
                changed = True
            else:
                for i in range(4):
                    m = _join_sets(in_regs[nxt][i], regs[i])
                    if m != in_regs[nxt][i]:
                        in_regs[nxt][i] = m
                        changed = True
            before = len(in_smp[nxt])
            in_smp[nxt].update(smp_units)
            if len(in_smp[nxt]) != before:
                changed = True
            if changed and nxt not in in_work:
                work.append(nxt)
                in_work.add(nxt)

    emissions = [(pc, pn, vs) for (pc, pn), vs in sorted(ctrl_emits_by_pc.items())]
    return {
        "ctrl_emissions": emissions,
        "data_ports": data_ports,
        "sample_collisions": sorted(sample_collisions),
    }


def _mk_warning(
    fault_id: str,
    chip_version: str,
    unit: str,
    location: str,
    construct: str,
    detail: str | None = None,
) -> FaultWarning:
    meta = CHIP_FAULT_REGISTRY[fault_id]
    msg = meta["summary"] if not detail else f"{meta['summary']} ({detail})"
    return FaultWarning(
        fault_id=fault_id,
        certainty=meta["certainty"],
        chip_version=chip_version,
        unit=unit,
        location=location,
        construct=construct,
        rtl_ref=meta["rtl_ref"],
        message=msg,
        remediation=meta["remediation"],
    )


def check_image_faults(
    image: dict[str, Any],
    *,
    chip_version: str = "v1.2",
    disabled: Collection[str] = (),
) -> list[FaultWarning]:
    """Run all applicable silicon-errata checks on a compiled TRIPWIRE image.

    Returns a deterministic, deduplicated list of `FaultWarning` objects.
    Never mutates `image`.
    """
    if not _has_provenance(image):
        return []
    disabled_set = {str(x).lstrip("#") for x in disabled}
    active_ids = {
        fid for fid, meta in CHIP_FAULT_REGISTRY.items()
        if chip_version in meta["versions"] and fid not in disabled_set
    }
    if not active_ids:
        return []

    pins: dict[str, dict[str, Any]] = image.get("pins", {})
    routes = _build_route_map(image.get("connect", []))
    lanes: dict[str, dict[str, Any]] = image.get("lanes", {})
    routines: dict[str, dict[str, Any]] = image.get("routines", {})
    sram: list[int] = image.get("sram", [])

    idx_to_routine = {info["index"]: (rname, info) for rname, info in routines.items()}

    # Collect per-unit emitted CTRL words, DATA capability, and #172 collisions.
    unit_ctrl_words: dict[str, list[tuple[int, str, str]]] = {}  # unit -> [(word, loc, construct)]
    unit_has_data: set[str] = set()
    unit_has_line_term: set[str] = set()
    warnings_out: list[FaultWarning] = []
    seen_keys: set[tuple[str, str, str, str]] = set()

    def _add(w: FaultWarning) -> None:
        key = (w.fault_id, w.unit, w.location, w.construct)
        if key not in seen_keys:
            seen_keys.add(key)
            warnings_out.append(w)

    def _record_ctrl_word(unit: str, word: int, loc: str, construct: str) -> None:
        unit_ctrl_words.setdefault(unit, []).append((word, loc, construct))
        op = word >> 12
        if op == _CMD_LINE and (word & 0x0018):
            # LINE [3]=CRC, [4]=SE0 (which auto-appends J); bit [5] is unused in src/trw_pin_bs.v:435-445.
            unit_has_line_term.add(unit)

    # Walk lanes: inspect reflex slots and map CALL targets to routines.
    routine_callers: dict[str, list[tuple[str, list[int]]]] = {}
    for lname, ldata in sorted(lanes.items()):
        lane_k = [int(x) for x in ldata.get("k", [0, 0, 0, 0])]
        slot_hexes = ldata.get("slots", [])
        for sidx, shex in enumerate(slot_hexes):
            sw = int(shex, 16) if isinstance(shex, str) else int(shex)
            if not _slot_field(sw, "V"):
                continue
            op_name = _OP_NAME_BY_CODE.get(_slot_field(sw, "OP"), "")
            loc = f"{lname} slot {sidx}"
            if op_name == "CALL":
                ridx = _slot_field(sw, "IMM") & 0x1F
                rpair = idx_to_routine.get(ridx)
                if rpair is not None:
                    rname = rpair[0]
                    routine_callers.setdefault(rname, []).append((lname, lane_k))
                continue

            dst_code = _slot_field(sw, "DST")
            if dst_code not in (S.DST["O0"], S.DST["O1"]):
                continue
            pname = "O0" if dst_code == S.DST["O0"] else "O1"
            port_key = f"{lname}.{pname}"
            dst_units = routes.get(port_key, [])
            if not dst_units:
                continue

            ot = _slot_field(sw, "OT")
            kt = _slot_field(sw, "KT")
            asrc = _slot_field(sw, "ASRC")
            bsel = _slot_field(sw, "BSEL")
            imm = _slot_field(sw, "IMM")

            if op_name == "MKCTL":
                # MKCTL always emits CTRL with opcode = (f >> 4) & 0xF, arg = A & 0xFFF
                cmd_op = (imm >> 4) & 0xF
                a_known = 0 if asrc == S.ASRC["zero"] else None
                for u, accept in dst_units:
                    if not (accept & (1 << _TAG_CTRL)):
                        continue
                    if a_known is not None:
                        _record_ctrl_word(u, (cmd_op << 12) | a_known, loc, f"MKCTL 0x{(cmd_op << 12) | a_known:04x}")
                    elif cmd_op == _CMD_JAM and "173" in active_ids and u == "U0" and _is_bitsync_enabled(pins.get("U0", {})):
                        # Unknown arg with JAM opcode: do not claim definite fault (soundiness limit).
                        continue
                continue

            # Regular slot output: DATA or CTRL (unless KT copies input tag)
            if kt:
                # Could pass DATA through if connected to U0.tx
                for u, accept in dst_units:
                    if accept & (1 << _TAG_DATA):
                        unit_has_data.add(u)
            elif ot == _TAG_DATA:
                for u, accept in dst_units:
                    if accept & (1 << _TAG_DATA):
                        unit_has_data.add(u)
            elif ot == _TAG_CTRL:
                val: int | None = None
                if op_name == "MOV" and asrc == S.ASRC["zero"]:
                    val = 0
                elif op_name == "MOVB":
                    if bsel == S.BSEL["k"] and (imm & 3) < len(lane_k):
                        val = lane_k[imm & 3] & 0xFFFF
                    elif bsel == S.BSEL["imm"]:
                        val = imm & 0xFF
                if val is not None:
                    for u, accept in dst_units:
                        if accept & (1 << _TAG_CTRL):
                            _record_ctrl_word(u, val, loc, f"{op_name} {pname} tag CTRL = 0x{val:04x}")

    # Analyze each called routine using every caller lane's K constants and port routes.
    for rname, callers in sorted(routine_callers.items()):
        rinfo = routines[rname]
        ridx, rlen = rinfo["index"], rinfo["words"]
        if not (0 <= ridx < len(sram)):
            continue
        start = sram[ridx]
        if not (isinstance(start, int) and 32 <= start and start + rlen <= len(sram)):
            continue
        rwords = sram[start:start + rlen]
        for lname, lane_k in callers:
            p_routes = {
                pn: routes.get(f"{lname}.{pn}", [])
                for pn in ("O0", "O1")
            }
            res = _analyze_routine(rname, rwords, lane_k, p_routes, pins)
            for pname in res["data_ports"]:
                for u, accept in p_routes.get(pname, []):
                    if accept & (1 << _TAG_DATA):
                        unit_has_data.add(u)
            for pc, pname, vals in res["ctrl_emissions"]:
                if vals is None:
                    continue
                for u, accept in p_routes.get(pname, []):
                    if not (accept & (1 << _TAG_CTRL)):
                        continue
                    for v in sorted(vals):
                        _record_ctrl_word(
                            u, v, f"routine {rname} pc {pc} ({lname}.{pname})", f"0x{v:04x}"
                        )
            if "172" in active_ids:
                for pc, pname, u in res["sample_collisions"]:
                    _add(_mk_warning(
                        "172", chip_version, u,
                        f"routine {rname} pc {pc} ({lname}.{pname})",
                        "consecutive SAMPLE",
                    ))

    # Evaluate per-unit CTRL checks (#173, #160) and #166 framing check.
    for u, items in sorted(unit_ctrl_words.items()):
        ucfg = pins.get(u, {})
        for word, loc, construct in items:
            op = word >> 12
            # #173: U0 bitsync (both txmode & rxmode), JAM (0xB) with [2:1]=00, [4]=0, [0]=1
            if (
                "173" in active_ids
                and u == "U0"
                and _is_bitsync_enabled(ucfg)
                and op == _CMD_JAM
                and (word & 0x0017) == 0x0001
            ):
                _add(_mk_warning("173", chip_version, u, loc, construct))
            # #160: SETN rx (0x6, bit [5]=1) to a unit configured with rxmode=shift_rx
            if (
                "160" in active_ids
                and ucfg.get("rxmode") == "shift_rx"
                and op == _CMD_SETN
                and (word & 0x0020) != 0
            ):
                _add(_mk_warning("160", chip_version, u, loc, construct))

    # #166: U0 bitsync TX (both txmode & rxmode), stuff_n>0, connected U0.tx, emits DATA, no delim & no LINE CRC/SE0
    if "166" in active_ids:
        u0_cfg = pins.get("U0", {})
        u0_tx_connected = any(
            dst == "U0.tx" for dst, _src, _mode, _accept in image.get("connect", [])
        )
        stuff_n = u0_cfg.get("stuff_n", 0)
        delim = u0_cfg.get("delim")
        if (
            _is_bitsync_enabled(u0_cfg)
            and isinstance(stuff_n, int)
            and stuff_n > 0
            and u0_tx_connected
            and "U0" in unit_has_data
            and delim not in ("flag", "se0")
            and "U0" not in unit_has_line_term
        ):
            _add(_mk_warning(
                "166", chip_version, "U0", "pin U0 / U0.tx",
                f"stuff_n={stuff_n}, delim={delim}",
            ))

    return warnings_out


def format_fault_warnings(warnings_list: list[FaultWarning]) -> list[str]:
    return [w.format() for w in warnings_list]
