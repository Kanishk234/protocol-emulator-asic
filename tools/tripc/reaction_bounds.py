"""Segmented per-rule worst-case reaction-time bounds for TRIPWIRE programs (Issue #58).

Implements the C3 contract on top of the existing single-EVAL predicate analysis
(`reaction.py`) and conditional SRAM service envelope (`service.py`), with zero
RTL changes and zero third-party dependencies.

Separates:
  - internal `trigger_to_exec_clks` (conditioned on eligibility/no-abort/single-routine),
  - `pin_to_pin_clks` (`7 + extra` conditional on RX/TX/consumer ready & no abort),
  - `unconditional_limit` (numeric ONLY when zero unbounded conditions remain; else `"no limit"`).
"""
from __future__ import annotations

import json
import pathlib
import sys

import tripwire_spec as S

from .reaction import _fields, always_pending, overlap_witness, readiness
from .service import routine_service

REASON_CODES = (
    "abort_preempts",
    "consumer_busy_unbounded",
    "delaying_interference",
    "eval_phase_wait",
    "ext_arrival_unbounded",
    "host_in_wait",
    "hp_unbounded_refire",
    "output_busy_shared",
    "pend_hazard",
    "pend_reassert_starvation",
    "routine_loop_unbounded",
    "routine_out_blocking",
    "routine_preempt_wait",
    "tx_busy_wait",
)

PIN_TO_PIN_BASE_CLKS = 7
EVAL_TO_EXEC_BASE_CLKS = 2  # 1 clock EVAL + 1 clock EXEC completion
_UNBOUNDED_REASONS = frozenset({
    "abort_preempts",
    "consumer_busy_unbounded",
    "delaying_interference",
    "ext_arrival_unbounded",
    "host_in_wait",
    "hp_unbounded_refire",
    "output_busy_shared",
    "pend_reassert_starvation",
    "routine_loop_unbounded",
    "routine_out_blocking",
    "routine_preempt_wait",
    "tx_busy_wait",
})


def _slot_int(word) -> int:
    return int(word, 0) if isinstance(word, str) else int(word)


def _field_bits(word: int, bounds: tuple[int, int]) -> int:
    hi, lo = bounds
    return (word >> lo) & ((1 << (hi - lo + 1)) - 1)


def _classify_unsupported_routine(image: dict, name: str) -> list[str]:
    info = image.get("routines", {}).get(name)
    sram = image.get("sram", [])
    if not info:
        return ["routine_preempt_wait"]
    idx, count = info["index"], info["words"]
    if not (isinstance(idx, int) and 0 <= idx < 32 and idx < len(sram)):
        return ["routine_preempt_wait"]
    start = sram[idx]
    if not (isinstance(start, int) and start >= 32 and start + count <= len(sram)):
        return ["routine_preempt_wait"]
    has_loop = False
    has_out = False
    for word in sram[start:start + count]:
        if word >> (S.ROUTINE_BITS - 1):
            sub = _field_bits(word, S.ROUTINE_CTRL_SUB)
            if sub == S.ROUTINE_CTRL["DJNZ"][0]:
                has_loop = True
            elif sub == S.ROUTINE_CTRL["OUT"][0]:
                has_out = True
    reasons = []
    if has_loop:
        reasons.append("routine_loop_unbounded")
    if has_out:
        reasons.append("routine_out_blocking")
    if not reasons:
        reasons.append("routine_preempt_wait")
    return reasons


def _lane_call_routines(fields: list[dict], image: dict) -> list[str]:
    by_idx = {info["index"]: name for name, info in image.get("routines", {}).items()}
    names = []
    seen = set()
    for f in fields:
        if f["V"] and f["OP"] == S.OPS["CALL"]:
            rname = by_idx.get(f["IMM"] & 31)
            if rname is not None and rname not in seen:
                seen.add(rname)
                names.append(rname)
    return names


def _routine_envelope(
    image: dict,
    lane_routines: list[str],
    priority_class: str,
    *,
    is_call: bool = False,
    has_abort: bool = False,
) -> tuple[dict | None, list[str]]:
    # Urgent non-CALL slots preempt st_v in RTL (src/trw_lane.v).
    # Non-urgent slots wait behind st_v, and any CALL slot implicitly requires rb == 0 (ISA L10).
    if not lane_routines or (priority_class == "urgent" and not is_call):
        return None, []
    services = {}
    all_bounded = True
    fail_reasons: set[str] = set()
    for rname in lane_routines:
        svc = routine_service(image, rname)
        services[rname] = svc
        if svc["status"] != "conditional_bound":
            all_bounded = False
            fail_reasons.update(_classify_unsupported_routine(image, rname))
    if all_bounded:
        worst = max(svc["bound_clocks"] for svc in services.values())
        assumes = [
            "single_invocation",
            "acyclic",
            "no_out",
            "no_refire",
            "mod4_sram_rotation",
        ]
        if has_abort:
            assumes.append("no_abort")
        if any(not svc.get("data_write_nonalias_proven", True) for svc in services.values()):
            assumes.append("no_self_modifying_store")
        return (
            {
                "kind": "conditional_after_routine",
                "bound_clks": worst + EVAL_TO_EXEC_BASE_CLKS,
                "max_routine_service_clks": worst,
                "routines": sorted(lane_routines),
                "assumes": assumes,
            },
            ["routine_preempt_wait"],
        )
    reasons = sorted(fail_reasons | {"routine_preempt_wait"})
    primary = (
        "routine_loop_unbounded" if "routine_loop_unbounded" in fail_reasons
        else "routine_out_blocking" if "routine_out_blocking" in fail_reasons
        else "routine_preempt_wait"
    )
    return (
        {
            "kind": "no_limit",
            "reason": primary,
            "routines": sorted(lane_routines),
            "details": reasons,
        },
        reasons,
    )


def _port_sources(image: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for entry in image.get("connect", []):
        if len(entry) >= 2:
            dst, src = entry[0], entry[1]
            out.setdefault(dst, []).append(src)
    return out


def _port_sinks(image: dict) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for entry in image.get("connect", []):
        if len(entry) >= 2:
            dst, src = entry[0], entry[1]
            out.setdefault(src, []).append(dst)
    return out


def _state_name_map(lane_cfg: dict) -> dict[int, str]:
    return {v: k for k, v in lane_cfg.get("states", {}).items()}


def _pend_predecessors(target_idx: int, tf: dict, fields: list[dict]) -> list[dict]:
    if not (tf["FM"] & 7):
        return []
    preds = []
    for p_idx, pf in enumerate(fields):
        if not pf["V"] or pf["OP"] == S.OPS["CALL"] or not pf["DFE"] or pf["DF"] >= 3:
            continue
        bit_mask = 1 << pf["DF"]
        if not (tf["FM"] & bit_mask):
            continue
        if tf["SE"]:
            if pf["NSE"]:
                can_enter = pf["NS"] == tf["SV"]
            else:
                can_enter = (not pf["SE"]) or (pf["SV"] == tf["SV"])
        else:
            can_enter = True
        if can_enter:
            preds.append({"slot": p_idx, "flag": f"f{pf['DF']}", "flag_bit": pf["DF"]})
    return preds


def _pend_reassertors(
    target_idx: int,
    tf: dict,
    fields: list[dict],
    always_pend_pairs: set[tuple[int, int, int]],
) -> list[dict]:
    """Find slots that can re-assert PEND on a flag bit `target_idx` waits on (ISA §14 L9)."""
    tested = tf["FM"] & 7
    if not tested:
        return []
    reassertors = []
    for t_i, w_j, bit in sorted(always_pend_pairs):
        if t_i == target_idx and (tested & (1 << bit)):
            reassertors.append({"slot": w_j, "flag": f"f{bit}", "flag_bit": bit, "kind": "always_pending"})
    for q_idx, qf in enumerate(fields):
        if q_idx == target_idx or not qf["V"] or qf["OP"] == S.OPS["CALL"] or not qf["DFE"] or qf["DF"] >= 3:
            continue
        bit = qf["DF"]
        mask = 1 << bit
        if not (tested & mask):
            continue
        # If `q` does not test `bit` in its own FM, it can fire WHILE pend[bit] == 1
        # and override the clearing EXEC writeback with pend[bit] <= 1.
        if qf["FM"] & mask:
            continue
        if tf["SE"]:
            state_ok = (not qf["SE"] or qf["SV"] == tf["SV"]) and (not qf["NSE"] or qf["NS"] == tf["SV"])
        else:
            state_ok = True
        if state_ok:
            reassertors.append({"slot": q_idx, "flag": f"f{bit}", "flag_bit": bit, "kind": "reassert_while_pending"})
    return reassertors


def _overlap_disposition(comp_idx: int, cf: dict, sf: dict) -> dict:
    # Sound strong-abort proof: `cf` provably transitions STATE away from `sf.SV`.
    # Do NOT claim abort if `cf` can re-enter `sf.SV` (e.g., uart_spi_i2c slot 0 -> ADDR
    # for slot 1 when ADDR is slot 1's own state!).
    if sf["SE"] and cf["NSE"] and cf["NS"] != sf["SV"]:
        return {
            "slot": comp_idx,
            "kind": "abort_preempts",
            "proof": {
                "kind": "state_exit",
                "from_state": sf["SV"],
                "to_state": cf["NS"],
            },
        }
    return {
        "slot": comp_idx,
        "kind": "hp_unbounded_refire",
        "proof": {
            "kind": "no_falsifying_state_exit",
            "comp_nse": cf["NSE"],
            "comp_ns": cf["NS"] if cf["NSE"] else None,
            "target_se": sf["SE"],
            "target_sv": sf["SV"] if sf["SE"] else None,
        },
    }


def analyze_lane_bounds(image: dict, lane_name: str) -> list[dict]:
    """Return segmented reaction-time entries for every valid slot in `lane_name`."""
    lane_cfg = image["lanes"][lane_name]
    words = [_slot_int(w) for w in lane_cfg["slots"]]
    fields = [_fields(w) for w in words]
    state_names = _state_name_map(lane_cfg)
    sources = _port_sources(image)
    sinks = _port_sinks(image)
    lane_routines = _lane_call_routines(fields, image)
    always_pend_pairs = set(always_pending(words))
    out_writers = {
        S.DST["O0"]: [i for i, f in enumerate(fields) if f["V"] and f["OP"] != S.OPS["CALL"] and f["DST"] == S.DST["O0"]],
        S.DST["O1"]: [i for i, f in enumerate(fields) if f["V"] and f["OP"] != S.OPS["CALL"] and f["DST"] == S.DST["O1"]],
    }
    dst_names = {S.DST["O0"]: "O0", S.DST["O1"]: "O1"}
    asrc_names = {S.ASRC["I0"]: "I0", S.ASRC["I1"]: "I1"}

    entries = []
    for idx, (word, f) in enumerate(zip(words, fields)):
        if not f["V"]:
            continue
        priority_class = "urgent" if f["U"] else "non_urgent"
        possible = readiness(word) is not None
        comp_slots = [j for j in range(idx) if overlap_witness(words[j], word) is not None]
        dispositions = [_overlap_disposition(j, fields[j], f) for j in comp_slots]
        has_abort = any(d["kind"] == "abort_preempts" for d in dispositions)
        has_refire = any(d["kind"] == "hp_unbounded_refire" for d in dispositions)

        reasons: set[str] = set()
        if not possible:
            selection_clks = None
        elif not comp_slots:
            selection_clks = 0
        elif has_refire:
            selection_clks = "no limit"
            reasons.add("hp_unbounded_refire")
        else:
            # All earlier overlapping slots are provably `abort_preempts` (state exit).
            # Conditioned on no abort arriving in the reaction window, selection delay is 0.
            selection_clks = 0
            reasons.add("abort_preempts")

        if has_abort:
            reasons.add("abort_preempts")

        pend_preds = _pend_predecessors(idx, f, fields)
        pend_reassert = _pend_reassertors(idx, f, fields, always_pend_pairs)
        pend_hazard_clks = 1 if pend_preds else 0
        if pend_hazard_clks:
            reasons.add("pend_hazard")
        if pend_reassert:
            reasons.add("pend_reassert_starvation")

        # Input-side external arrival / host dependency.
        input_port = asrc_names.get(f["ASRC"])
        has_pin_input = False
        if input_port is not None:
            reasons.add("ext_arrival_unbounded")
            reasons.add("eval_phase_wait")
            srcs = sources.get(f"{lane_name}.{input_port}", [])
            if any(s == "HOST_IN" for s in srcs):
                reasons.add("host_in_wait")
            if any(s.startswith("U") and s.endswith(".rx") for s in srcs):
                has_pin_input = True

        # Output-side shared writer / downstream consumer dependency.
        output_port = dst_names.get(f["DST"]) if f["OP"] != S.OPS["CALL"] else None
        has_pin_output = False
        if output_port is not None:
            reasons.add("consumer_busy_unbounded")
            if len(out_writers[f["DST"]]) > 1:
                reasons.add("output_busy_shared")
            snks = sinks.get(f"{lane_name}.{output_port}", [])
            if any(s.startswith("U") and s.endswith(".tx") for s in snks):
                reasons.add("tx_busy_wait")
                has_pin_output = True

        # Routine envelope for non-urgent slots (and CALL slots, which implicitly need rb == 0).
        routine_env, rt_reasons = _routine_envelope(
            image, lane_routines, priority_class, is_call=(f["OP"] == S.OPS["CALL"]), has_abort=has_abort
        )
        reasons.update(rt_reasons)

        # Compute internal trigger_to_exec_clks (ready -> EXEC completion) and condition label.
        if not possible:
            trigger_to_exec = None
            trigger_cond = "predicate_impossible"
        elif selection_clks == "no limit" or pend_reassert:
            trigger_to_exec = "no limit"
            trigger_cond = "no_limit"
        elif routine_env is not None and routine_env["kind"] == "no_limit":
            trigger_to_exec = "no limit"
            trigger_cond = "no_limit"
        elif routine_env is not None and routine_env["kind"] == "conditional_after_routine":
            trigger_to_exec = routine_env["bound_clks"] + pend_hazard_clks
            trigger_cond = "conditional_after_routine"
        elif has_abort:
            trigger_to_exec = EVAL_TO_EXEC_BASE_CLKS + pend_hazard_clks
            trigger_cond = "conditional_no_abort"
        else:
            trigger_to_exec = EVAL_TO_EXEC_BASE_CLKS + pend_hazard_clks
            trigger_cond = "unconditional_at_eval"

        # Pin-to-pin conditional bound (7-clock ARCHITECTURE §5.5 baseline + extra internal wait).
        # Emitted ONLY when the slot consumes a U*.rx pin and drives a U*.tx pin (not HOST_IN/HOST_OUT/peer lane).
        if isinstance(trigger_to_exec, int) and has_pin_input and has_pin_output:
            pin_to_pin = PIN_TO_PIN_BASE_CLKS + (trigger_to_exec - EVAL_TO_EXEC_BASE_CLKS)
            pin_to_pin_cond = True
        else:
            pin_to_pin = "no limit"
            pin_to_pin_cond = False

        # Strict soundness gate: numeric unconditional_limit ONLY if zero unbounded reasons.
        has_unbounded = any(r in _UNBOUNDED_REASONS for r in reasons)
        if not possible:
            unconditional_limit = None
        elif (not has_unbounded) and isinstance(trigger_to_exec, int):
            unconditional_limit = trigger_to_exec
        else:
            unconditional_limit = "no limit"

        entries.append({
            "slot_id": f"{lane_name}.s{idx}",
            "lane": lane_name,
            "slot": idx,
            "priority_class": priority_class,
            "state": state_names.get(f["SV"], f"state_{f['SV']}") if f["SE"] else "any",
            "state_val": f["SV"] if f["SE"] else None,
            "predicate_possible": possible,
            "comp_slots": comp_slots,
            "selection_clks": selection_clks,
            "overlap_disposition": dispositions,
            "pend_hazard_clks": pend_hazard_clks,
            "pend_predecessors": pend_preds,
            "pend_reassertors": pend_reassert,
            "input_port": input_port,
            "output_port": output_port,
            "routine_envelope": routine_env,
            "trigger_to_exec_clks": trigger_to_exec,
            "trigger_condition": trigger_cond,
            "pin_to_pin_clks": pin_to_pin,
            "pin_to_pin_conditional": pin_to_pin_cond,
            "unconditional_limit": unconditional_limit,
            "reason_codes": sorted(reasons),
        })
    return entries


def analyze_program_bounds(image: dict) -> dict:
    """Analyze every valid slot across all lanes in a compiled program image."""
    lanes = {}
    all_slots = []
    for lane_name in sorted(image.get("lanes", {})):
        entries = analyze_lane_bounds(image, lane_name)
        lanes[lane_name] = entries
        all_slots.extend(entries)

    def _rollup(items: list[dict]) -> dict:
        by_cond: dict[str, int] = {}
        for it in items:
            by_cond[it["trigger_condition"]] = by_cond.get(it["trigger_condition"], 0) + 1
        return {
            "total": len(items),
            "unconditional_numeric": sum(1 for it in items if isinstance(it["unconditional_limit"], int)),
            "unconditional_no_limit": sum(1 for it in items if it["unconditional_limit"] == "no limit"),
            "predicate_impossible": sum(1 for it in items if not it["predicate_possible"]),
            "by_trigger_condition": dict(sorted(by_cond.items())),
        }

    urgent = [s for s in all_slots if s["priority_class"] == "urgent"]
    non_urgent = [s for s in all_slots if s["priority_class"] == "non_urgent"]
    return {
        "schema": "tripwire.reaction_bounds.v1",
        "program": image.get("program", "unknown"),
        "lanes": lanes,
        "summary": {
            "total_slots": len(all_slots),
            "has_urgent": bool(urgent),
            "has_routines": bool(image.get("routines")),
            "urgent": _rollup(urgent),
            "non_urgent": _rollup(non_urgent),
        },
    }


def _fmt_limit(val) -> str:
    return "—" if val is None else str(val) if isinstance(val, str) else f"≤ {val}"


def report_reaction_bounds(image: dict) -> list[str]:
    """Markdown section appended to `tripc` reports (additive; keeps `## Reaction` intact)."""
    data = analyze_program_bounds(image)
    us = data["summary"]["urgent"]
    ns = data["summary"]["non_urgent"]
    lines = [
        "## Worst-Case Reaction Bounds",
        "",
        "Segmented per-slot clock limits separating internal `trigger_to_exec` (ready → EXEC",
        "completion: 2 clocks base + `PEND` + routine where noted; conditioned on eligibility,",
        "no abort, and single routine invocation), conditional `pin_to_pin` (`7 + extra` clocks",
        "when the slot maps `U*.rx → U*.tx` and RX/TX/consumer are ready with no abort; note D-200",
        "proves the exact 7-clock base for `EVENT` RX + immediate `LEVEL` TX), and `unconditional`",
        "limits (`no limit` whenever external arrival, shared output/consumer backpressure,",
        "unbounded higher-priority re-fire, or unbounded routine waits apply).",
        "",
        f"Urgent slots: {us['total']} "
        f"(unconditional numeric: {us['unconditional_numeric']}, no limit: {us['unconditional_no_limit']}). "
        f"Non-urgent slots: {ns['total']} "
        f"(unconditional numeric: {ns['unconditional_numeric']}, no limit: {ns['unconditional_no_limit']}).",
    ]
    for section, title in (("urgent", "Urgent"), ("non_urgent", "Non-urgent")):
        items = [s for lane in data["lanes"].values() for s in lane if s["priority_class"] == section]
        if not items:
            continue
        lines += [
            "",
            f"### {title} slots",
            "",
            "| Slot | State | Sel | PEND | Routine | Trigger→EXEC | Pin→Pin (cond) | Unconditional | Reasons |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for s in items:
            rt = s["routine_envelope"]
            rt_txt = "—" if rt is None else (f"≤ {rt['bound_clks']} (cond)" if rt["kind"] == "conditional_after_routine" else rt["reason"])
            t2e = _fmt_limit(s["trigger_to_exec_clks"])
            if isinstance(s["trigger_to_exec_clks"], int) and s["trigger_condition"] != "unconditional_at_eval":
                t2e += f" ({s['trigger_condition']})"
            reasons = ", ".join(s["reason_codes"]) or "—"
            lines.append(
                f"| {s['slot_id']} | {s['state']} | {_fmt_limit(s['selection_clks'])} | "
                f"+{s['pend_hazard_clks']} | {rt_txt} | {t2e} | "
                f"{_fmt_limit(s['pin_to_pin_clks'])} | {_fmt_limit(s['unconditional_limit'])} | {reasons} |"
            )
    return lines


def _cli() -> int:
    import argparse
    from .compiler import compile_file
    from .reaction_bounds_verify import verify_program_bounds

    ap = argparse.ArgumentParser(description="Emit & verify Issue #58 reaction bounds across .trw programs.")
    ap.add_argument("paths", nargs="+", type=pathlib.Path)
    ap.add_argument("--out", type=pathlib.Path, required=True)
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()

    files = []
    for p in args.paths:
        if p.is_dir():
            files.extend(sorted(p.glob("*.trw")))
        else:
            files.append(p)

    programs = []
    urgent_total = non_urgent_total = urgent_unc_num = non_urgent_unc_num = 0
    urgent_by_cond: dict[str, int] = {}
    non_urgent_by_cond: dict[str, int] = {}
    verify_failures = []
    for f in files:
        res = compile_file(f)
        img = res[0] if isinstance(res, tuple) else res
        bounds = analyze_program_bounds(img)
        if args.verify:
            errs = verify_program_bounds(img, bounds)
            if errs:
                verify_failures.append({"program": bounds["program"], "errors": errs})
        us = bounds["summary"]["urgent"]
        ns = bounds["summary"]["non_urgent"]
        urgent_total += us["total"]
        urgent_unc_num += us["unconditional_numeric"]
        non_urgent_total += ns["total"]
        non_urgent_unc_num += ns["unconditional_numeric"]
        for k, v in us["by_trigger_condition"].items():
            urgent_by_cond[k] = urgent_by_cond.get(k, 0) + v
        for k, v in ns["by_trigger_condition"].items():
            non_urgent_by_cond[k] = non_urgent_by_cond.get(k, 0) + v
        programs.append(bounds)

    payload = {
        "schema": "tripwire.reaction_bounds_sweep.v1",
        "fleet": {
            "programs_total": len(programs),
            "programs_with_urgent": sum(1 for p in programs if p["summary"]["has_urgent"]),
            "programs_without_urgent": sum(1 for p in programs if not p["summary"]["has_urgent"]),
            "programs_with_routines": sum(1 for p in programs if p["summary"]["has_routines"]),
            "programs_without_routines": sum(1 for p in programs if not p["summary"]["has_routines"]),
            "urgent_slots_total": urgent_total,
            "urgent_unconditional_numeric": urgent_unc_num,
            "urgent_by_trigger_condition": dict(sorted(urgent_by_cond.items())),
            "non_urgent_slots_total": non_urgent_total,
            "non_urgent_unconditional_numeric": non_urgent_unc_num,
            "non_urgent_by_trigger_condition": dict(sorted(non_urgent_by_cond.items())),
            "verify_failures": verify_failures,
        },
        "programs": programs,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(payload["fleet"], indent=2))
    return 1 if verify_failures else 0


if __name__ == "__main__":
    raise SystemExit(_cli())
