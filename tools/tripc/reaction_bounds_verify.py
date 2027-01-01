"""Independent raw-word certificate verifier for `reaction_bounds.py` (Issue #58).

Deliberately imports ONLY Python stdlib and `tripwire_spec` — ZERO imports from
`reaction.py`, `reaction_bounds.py`, or `service.py` — so circular bugs cannot
self-certify. Recomputes every reported field and summary rollup from raw words.
"""
from __future__ import annotations

import tripwire_spec as S

_PIN_TO_PIN_BASE = 7
_EVAL_TO_EXEC_BASE = 2
_UNBOUNDED = frozenset({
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


def _raw_fields(word) -> dict:
    w = int(word, 0) if isinstance(word, str) else int(word)
    if not (0 <= w < (1 << S.SLOT_BITS)):
        raise ValueError(f"Slot word out of range: {w}")
    return {
        name: (w >> shift) & ((1 << width) - 1)
        for name, (shift, width) in S.SLOT_FIELDS.items()
    }


def _cube_merge(left, right):
    if left is None or right is None:
        return None
    out = dict(left)
    for k, (m, v) in right.items():
        om, ov = out.get(k, (0, 0))
        if (ov ^ v) & om & m:
            return None
        out[k] = (om | m, ov | v)
    return out


def _raw_readiness(f: dict):
    if not f["V"]:
        return None
    c = {}
    if f["SE"]:
        c = _cube_merge(c, {"state": (15, f["SV"])})
    c = _cube_merge(c, {"flags": (f["FM"], f["FV"] & f["FM"]), "pending": (f["FM"] & 7, 0)})
    if f["ASRC"] in (S.ASRC["I0"], S.ASRC["I1"]):
        p = f["ASRC"] - S.ASRC["I0"]
        c = _cube_merge(c, {f"i{p}_avail": (1, 1)})
        if f["TE"]:
            c = _cube_merge(c, {f"i{p}_tag": (3, f["TAG"])})
        if f["HE"]:
            bit = 0 if f["HS"] else 15
            c = _cube_merge(c, {f"i{p}_data": (1 << bit, f["HV"] << bit)})
    if f["OP"] == S.OPS["CALL"]:
        c = _cube_merge(c, {"flags": (8, 0)})
    elif f["DST"] in (S.DST["O0"], S.DST["O1"]):
        p = f["DST"] - S.DST["O0"]
        c = _cube_merge(c, {f"o{p}_free": (1, 1)})
    return c


def _raw_bits(word: int, bounds: tuple[int, int]) -> int:
    hi, lo = bounds
    return (word >> lo) & ((1 << (hi - lo + 1)) - 1)


def _raw_always_pending(fields: list[dict], cubes: list) -> set[tuple[int, int, int]]:
    """Independent mirror of ISA §14 L9: {(target_slot, writer_slot, flag_bit)}."""
    found: set[tuple[int, int, int]] = set()
    for j, w in enumerate(fields):
        flag = w["DF"]
        stays = (
            w["V"] and w["DFE"] and flag != 3 and w["OP"] != S.OPS["CALL"]
            and not ((w["FM"] >> flag) & 1)
            and w["ASRC"] not in (S.ASRC["I0"], S.ASRC["I1"])
            and w["DST"] not in (S.DST["O0"], S.DST["O1"])
            and (not w["NSE"] or not w["SE"] or w["NS"] == w["SV"])
        )
        if not stays:
            continue
        for i, f in enumerate(fields):
            if i != j and f["V"] and ((f["FM"] >> flag) & 1) and _cube_merge(cubes[i], cubes[j]) is not None:
                found.add((i, j, flag))
    return found


def _raw_routine_bound(image: dict, name: str) -> tuple[str, int | None, bool, set[str]]:
    info = image.get("routines", {}).get(name)
    sram = image.get("sram", [])
    if not info:
        return "unsupported", None, True, {"routine_preempt_wait"}
    idx, count = info["index"], info["words"]
    if not (isinstance(idx, int) and 0 <= idx < 32 and idx < len(sram) and count >= 1):
        return "unsupported", None, True, {"routine_preempt_wait"}
    start = sram[idx]
    if not (isinstance(start, int) and start >= 32 and start + count <= len(sram)):
        return "unsupported", None, True, {"routine_preempt_wait"}
    words = sram[start:start + count]
    succs = []
    costs = []
    has_loop = has_out = has_st = other_unsupported = False
    for n, w in enumerate(words):
        if not (isinstance(w, int) and 0 <= w < (1 << S.ROUTINE_BITS)):
            return "unsupported", None, True, {"routine_preempt_wait"}
        nxt = [n + 1]
        if not (w >> (S.ROUTINE_BITS - 1)):
            if _raw_bits(w, S.ROUTINE_ALU_FIELDS["op"]) == S.OPS["CALL"]:
                other_unsupported = True
            kind = "ALU"
        else:
            sub = _raw_bits(w, S.ROUTINE_CTRL_SUB)
            kind, fields = next((k, f) for k, (v, f) in S.ROUTINE_CTRL.items() if v == sub)
            if kind == "DJNZ":
                has_loop = True
            elif kind == "OUT":
                has_out = True
            elif kind == "ST":
                has_st = True
            elif kind == "BR":
                hi, lo = fields["off"]
                off = _raw_bits(w, (hi, lo))
                sign = 1 << (hi - lo)
                if off & sign:
                    off -= sign << 1
                tgt = n + 1 + off
                if not (n < tgt < count):
                    other_unsupported = True
                elif _raw_bits(w, fields["cond"]) == S.BR_COND["always"]:
                    nxt = [tgt]
                else:
                    nxt.append(tgt)
            elif kind == "SYS":
                if _raw_bits(w, fields["fn"]) != S.SYS["RET"]:
                    other_unsupported = True
                nxt = []
        if not has_loop and not has_out and not other_unsupported and kind != "SYS" and n == count - 1:
            other_unsupported = True
        succs.append(nxt)
        costs.append((1, int(kind == "LD"), int(kind == "ST")))
    if has_loop or has_out or other_unsupported:
        r = set()
        if has_loop:
            r.add("routine_loop_unbounded")
        if has_out:
            r.add("routine_out_blocking")
        if not r:
            r.add("routine_preempt_wait")
        return "unsupported", None, not has_st, r
    dp = [(0, 0, 0)] * count
    for n in reversed(range(count)):
        tail = max((dp[i] for i in succs[n]), key=sum, default=(0, 0, 0))
        dp[n] = tuple(a + b for a, b in zip(costs[n], tail))
    accesses = 1 + sum(dp[0])
    return "conditional_bound", 4 * accesses + 3, not has_st, set()


def _raw_rollup(items: list[dict]) -> dict:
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


def verify_program_bounds(image: dict, bounds: dict) -> list[str]:
    """Independently recompute and verify every field and rollup in `bounds`."""
    errors: list[str] = []
    if bounds.get("schema") != "tripwire.reaction_bounds.v1":
        return [f"Unexpected schema: {bounds.get('schema')}"]

    img_lanes = sorted(image.get("lanes", {}))
    got_lanes = sorted(bounds.get("lanes", {}))
    if got_lanes != img_lanes:
        errors.append(f"lanes keys {got_lanes} != {img_lanes}")

    sources: dict[str, list[str]] = {}
    sinks: dict[str, list[str]] = {}
    for entry in image.get("connect", []):
        if len(entry) >= 2:
            dst, src = entry[0], entry[1]
            sources.setdefault(dst, []).append(src)
            sinks.setdefault(src, []).append(dst)

    by_idx = {info["index"]: name for name, info in image.get("routines", {}).items()}
    asrc_names = {S.ASRC["I0"]: "I0", S.ASRC["I1"]: "I1"}
    dst_names = {S.DST["O0"]: "O0", S.DST["O1"]: "O1"}
    all_slots: list[dict] = []

    for lane_name in img_lanes:
        lane_cfg = image["lanes"][lane_name]
        fields = [_raw_fields(w) for w in lane_cfg["slots"]]
        cubes = [_raw_readiness(f) for f in fields]
        always_pend = _raw_always_pending(fields, cubes)
        state_names = {v: k for k, v in lane_cfg.get("states", {}).items()}
        reported = {e["slot"]: e for e in bounds.get("lanes", {}).get(lane_name, [])}
        valid_idxs = [i for i, f in enumerate(fields) if f["V"]]
        if sorted(reported) != valid_idxs:
            errors.append(f"{lane_name}: reported slots {sorted(reported)} != valid {valid_idxs}")
            continue

        out_writers = {
            S.DST["O0"]: [i for i in valid_idxs if fields[i]["OP"] != S.OPS["CALL"] and fields[i]["DST"] == S.DST["O0"]],
            S.DST["O1"]: [i for i in valid_idxs if fields[i]["OP"] != S.OPS["CALL"] and fields[i]["DST"] == S.DST["O1"]],
        }
        lane_routines = []
        for i in valid_idxs:
            if fields[i]["OP"] == S.OPS["CALL"]:
                rname = by_idx.get(fields[i]["IMM"] & 31)
                if rname is not None and rname not in lane_routines:
                    lane_routines.append(rname)

        for idx in valid_idxs:
            f = fields[idx]
            e = reported[idx]
            all_slots.append(e)
            sid = f"{lane_name}.s{idx}"
            if e.get("slot_id") != sid:
                errors.append(f"{sid}: slot_id {e.get('slot_id')} != {sid}")
            exp_state = state_names.get(f["SV"], f"state_{f['SV']}") if f["SE"] else "any"
            if e.get("state") != exp_state:
                errors.append(f"{sid}: state {e.get('state')} != {exp_state}")
            exp_cls = "urgent" if f["U"] else "non_urgent"
            if e["priority_class"] != exp_cls:
                errors.append(f"{sid}: priority_class {e['priority_class']} != {exp_cls}")

            exp_possible = cubes[idx] is not None
            if e["predicate_possible"] != exp_possible:
                errors.append(f"{sid}: predicate_possible {e['predicate_possible']} != {exp_possible}")

            exp_comp = [j for j in range(idx) if _cube_merge(cubes[j], cubes[idx]) is not None]
            if e["comp_slots"] != exp_comp:
                errors.append(f"{sid}: comp_slots {e['comp_slots']} != {exp_comp}")

            exp_disp = []
            for j in exp_comp:
                cf = fields[j]
                if f["SE"] and cf["NSE"] and cf["NS"] != f["SV"]:
                    exp_disp.append({
                        "slot": j,
                        "kind": "abort_preempts",
                        "proof": {"kind": "state_exit", "from_state": f["SV"], "to_state": cf["NS"]},
                    })
                else:
                    exp_disp.append({
                        "slot": j,
                        "kind": "hp_unbounded_refire",
                        "proof": {
                            "kind": "no_falsifying_state_exit",
                            "comp_nse": cf["NSE"],
                            "comp_ns": cf["NS"] if cf["NSE"] else None,
                            "target_se": f["SE"],
                            "target_sv": f["SV"] if f["SE"] else None,
                        },
                    })
            if e["overlap_disposition"] != exp_disp:
                # Emit explicit diagnostic keywords expected by negative tests.
                disp_map = {d["slot"]: d for d in e["overlap_disposition"]}
                for ed in exp_disp:
                    gd = disp_map.get(ed["slot"])
                    if gd and gd["kind"] != ed["kind"]:
                        if gd["kind"] == "abort_preempts":
                            errors.append(f"{sid}: FALSE abort_preempts claimed for slot {ed['slot']}")
                        else:
                            errors.append(f"{sid}: missed abort_preempts for slot {ed['slot']}")
                errors.append(f"{sid}: overlap_disposition mismatch")

            has_abort = any(d["kind"] == "abort_preempts" for d in exp_disp)
            has_refire = any(d["kind"] == "hp_unbounded_refire" for d in exp_disp)
            exp_reasons: set[str] = set()

            if not exp_possible:
                exp_sel = None
            elif not exp_comp:
                exp_sel = 0
            elif has_refire:
                exp_sel = "no limit"
                exp_reasons.add("hp_unbounded_refire")
            else:
                exp_sel = 0
                exp_reasons.add("abort_preempts")
            if has_abort:
                exp_reasons.add("abort_preempts")
            if e["selection_clks"] != exp_sel:
                errors.append(f"{sid}: selection_clks {e['selection_clks']} != {exp_sel}")

            # Verify PEND predecessors.
            exp_preds = set()
            if f["FM"] & 7:
                for p in valid_idxs:
                    pf = fields[p]
                    if pf["OP"] == S.OPS["CALL"] or not pf["DFE"] or pf["DF"] >= 3:
                        continue
                    if not (f["FM"] & (1 << pf["DF"])):
                        continue
                    if f["SE"]:
                        ok = (pf["NS"] == f["SV"]) if pf["NSE"] else ((not pf["SE"]) or (pf["SV"] == f["SV"]))
                    else:
                        ok = True
                    if ok:
                        exp_preds.add((p, pf["DF"]))
            got_preds = {(p["slot"], p["flag_bit"]) for p in e["pend_predecessors"]}
            if got_preds != exp_preds:
                errors.append(f"{sid}: pend_predecessors {sorted(got_preds)} != {sorted(exp_preds)}")
            exp_pend_clk = 1 if exp_preds else 0
            if e["pend_hazard_clks"] != exp_pend_clk:
                errors.append(f"{sid}: pend_hazard_clks {e['pend_hazard_clks']} != {exp_pend_clk}")
            if exp_pend_clk:
                exp_reasons.add("pend_hazard")

            # Verify PEND re-assertion starvation (ISA §14 L9).
            exp_reassert = []
            tested = f["FM"] & 7
            for t_i, w_j, bit in sorted(always_pend):
                if t_i == idx and (tested & (1 << bit)):
                    exp_reassert.append((w_j, bit, "always_pending"))
            for q in valid_idxs:
                if q == idx:
                    continue
                qf = fields[q]
                if qf["OP"] == S.OPS["CALL"] or not qf["DFE"] or qf["DF"] >= 3:
                    continue
                bit = qf["DF"]
                if not (tested & (1 << bit)) or (qf["FM"] & (1 << bit)):
                    continue
                if f["SE"]:
                    st_ok = (not qf["SE"] or qf["SV"] == f["SV"]) and (not qf["NSE"] or qf["NS"] == f["SV"])
                else:
                    st_ok = True
                if st_ok:
                    exp_reassert.append((q, bit, "reassert_while_pending"))
            got_reassert = [(r["slot"], r["flag_bit"], r["kind"]) for r in e.get("pend_reassertors", [])]
            if got_reassert != exp_reassert:
                errors.append(f"{sid}: pend_reassertors {got_reassert} != {exp_reassert}")
            if exp_reassert:
                exp_reasons.add("pend_reassert_starvation")

            # Input / output reasons.
            input_port = asrc_names.get(f["ASRC"])
            if e.get("input_port") != input_port:
                errors.append(f"{sid}: input_port {e.get('input_port')} != {input_port}")
            has_pin_in = False
            if input_port is not None:
                exp_reasons.add("ext_arrival_unbounded")
                exp_reasons.add("eval_phase_wait")
                srcs = sources.get(f"{lane_name}.{input_port}", [])
                if any(s == "HOST_IN" for s in srcs):
                    exp_reasons.add("host_in_wait")
                if any(s.startswith("U") and s.endswith(".rx") for s in srcs):
                    has_pin_in = True

            output_port = dst_names.get(f["DST"]) if f["OP"] != S.OPS["CALL"] else None
            if e.get("output_port") != output_port:
                errors.append(f"{sid}: output_port {e.get('output_port')} != {output_port}")
            has_pin_out = False
            if output_port is not None:
                exp_reasons.add("consumer_busy_unbounded")
                if len(out_writers[f["DST"]]) > 1:
                    exp_reasons.add("output_busy_shared")
                snks = sinks.get(f"{lane_name}.{output_port}", [])
                if any(s.startswith("U") and s.endswith(".tx") for s in snks):
                    exp_reasons.add("tx_busy_wait")
                    has_pin_out = True

            # Routine envelope.
            needs_rt = bool(lane_routines) and (exp_cls == "non_urgent" or f["OP"] == S.OPS["CALL"])
            rt = e["routine_envelope"]
            exp_rt_kind = None
            exp_rt_bound = None
            if needs_rt:
                raw_svcs = [_raw_routine_bound(image, rn) for rn in lane_routines]
                exp_reasons.add("routine_preempt_wait")
                if all(st == "conditional_bound" for st, _, _, _ in raw_svcs):
                    exp_rt_kind = "conditional_after_routine"
                    exp_rt_bound = max(b for _, b, _, _ in raw_svcs) + _EVAL_TO_EXEC_BASE
                    exp_assumes = ["single_invocation", "acyclic", "no_out", "no_refire", "mod4_sram_rotation"]
                    if has_abort:
                        exp_assumes.append("no_abort")
                    if any(not nonalias for _, _, nonalias, _ in raw_svcs):
                        exp_assumes.append("no_self_modifying_store")
                    if rt is None or rt.get("kind") != exp_rt_kind or rt.get("bound_clks") != exp_rt_bound:
                        errors.append(f"{sid}: routine_envelope {rt} != {exp_rt_kind}({exp_rt_bound})")
                    elif rt.get("assumes") != exp_assumes:
                        errors.append(f"{sid}: routine_envelope assumes {rt.get('assumes')} != {exp_assumes}")
                else:
                    exp_rt_kind = "no_limit"
                    for _, _, _, rs in raw_svcs:
                        exp_reasons.update(rs)
                    if rt is None or rt.get("kind") != "no_limit":
                        errors.append(f"{sid}: routine_envelope {rt} must be no_limit")
            elif rt is not None:
                errors.append(f"{sid}: unexpected routine_envelope {rt}")

            # Exact reason_codes check.
            exp_reasons_sorted = sorted(exp_reasons)
            if e["reason_codes"] != exp_reasons_sorted:
                missing = sorted(exp_reasons - set(e["reason_codes"]))
                extra = sorted(set(e["reason_codes"]) - exp_reasons)
                if "output_busy_shared" in missing:
                    errors.append(f"{sid}: missing output_busy_shared")
                errors.append(f"{sid}: reason_codes mismatch missing={missing} extra={extra}")

            # Exact trigger_to_exec_clks and trigger_condition.
            if not exp_possible:
                exp_t2e, exp_cond = None, "predicate_impossible"
            elif exp_sel == "no limit" or exp_reassert:
                exp_t2e, exp_cond = "no limit", "no_limit"
            elif exp_rt_kind == "no_limit":
                exp_t2e, exp_cond = "no limit", "no_limit"
            elif exp_rt_kind == "conditional_after_routine":
                exp_t2e, exp_cond = exp_rt_bound + exp_pend_clk, "conditional_after_routine"
            elif has_abort:
                exp_t2e, exp_cond = _EVAL_TO_EXEC_BASE + exp_pend_clk, "conditional_no_abort"
            else:
                exp_t2e, exp_cond = _EVAL_TO_EXEC_BASE + exp_pend_clk, "unconditional_at_eval"
            if e["trigger_to_exec_clks"] != exp_t2e:
                errors.append(f"{sid}: trigger_to_exec_clks {e['trigger_to_exec_clks']} != {exp_t2e}")
            if e["trigger_condition"] != exp_cond:
                errors.append(f"{sid}: trigger_condition {e['trigger_condition']} != {exp_cond}")

            # Exact pin_to_pin_clks and conditional flag.
            if isinstance(exp_t2e, int) and has_pin_in and has_pin_out:
                exp_p2p, exp_p2p_cond = _PIN_TO_PIN_BASE + (exp_t2e - _EVAL_TO_EXEC_BASE), True
            else:
                exp_p2p, exp_p2p_cond = "no limit", False
            if e["pin_to_pin_clks"] != exp_p2p:
                errors.append(f"{sid}: pin_to_pin_clks {e['pin_to_pin_clks']} != {exp_p2p}")
            if e.get("pin_to_pin_conditional") != exp_p2p_cond:
                errors.append(f"{sid}: pin_to_pin_conditional must be marked conditional ({exp_p2p_cond})")

            # Exact unconditional_limit.
            if not exp_possible:
                exp_unc = None
            elif not (exp_reasons & _UNBOUNDED) and isinstance(exp_t2e, int):
                exp_unc = exp_t2e
            else:
                exp_unc = "no limit"
            if e["unconditional_limit"] != exp_unc:
                if isinstance(e["unconditional_limit"], int) and (exp_reasons & _UNBOUNDED):
                    errors.append(f"{sid}: FALSE numeric unconditional_limit={e['unconditional_limit']} with {sorted(exp_reasons & _UNBOUNDED)}")
                else:
                    errors.append(f"{sid}: unconditional_limit {e['unconditional_limit']} != {exp_unc}")

    # Verify summary rollups.
    urgent = [s for s in all_slots if s["priority_class"] == "urgent"]
    non_urgent = [s for s in all_slots if s["priority_class"] == "non_urgent"]
    exp_summary = {
        "total_slots": len(all_slots),
        "has_urgent": bool(urgent),
        "has_routines": bool(image.get("routines")),
        "urgent": _raw_rollup(urgent),
        "non_urgent": _raw_rollup(non_urgent),
    }
    if bounds.get("summary") != exp_summary:
        errors.append(f"summary mismatch: {bounds.get('summary')} != {exp_summary}")
    return errors
