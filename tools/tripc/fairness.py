"""Static lane scheduling & fairness lint analyzer (Issue #11, candidate S1).

Read-only analysis of compiled TRIPWIRE lane slot images. Distinguishes:
  - Intentional same-input if/else catch-all priority (EXEMPT — NOT flagged as
    a fairness defect, because class-based RR preserves intra-class order).
  - Cross-class competing non-urgent traffic (I0 vs I1 vs OTHER) — notes where
    stock fixed priority can starve lower-index classes without class RR.
  - Intra-class non-mutually-exclusive overlapping slots — flags starvation
    risk that even class-based RR (S3/S4/S7_toggle) does NOT eliminate.
  - Multi-step urgent state chains (>4 steps) — flags sensitivity to K=4
    urgent-streak yielding (S4/S7_toggle).
  - Always-eligible / unbounded urgent slots — flags P=1 starvation hazard
    for waiting routines and non-urgent slots on stock scheduling.

Does not modify compiler output, firmware images, or hardware behavior.
"""
from __future__ import annotations

from tripsim import isa


def slot_class(slot) -> str:
    """Partition slots into the three Issue #11 non-urgent RR classes."""
    if slot.ASRC == isa.A_I0:
        return "I0"
    if slot.ASRC == isa.A_I1:
        return "I1"
    return "OTHER"


def _guards_can_overlap(a, b) -> bool:
    if a.SE and b.SE and a.SV != b.SV:
        return False
    # Implicit CALL rule: OP == CALL requires rb == 0 (FM bit 3, FV bit 3 == 0).
    a_call = isa.OPS[a.OP] == "CALL"
    b_call = isa.OPS[b.OP] == "CALL"
    a_fm = a.FM | (8 if a_call else 0)
    b_fm = b.FM | (8 if b_call else 0)
    a_fv = a.FV & ~(8 if a_call else 0)
    b_fv = b.FV & ~(8 if b_call else 0)
    common_fm = a_fm & b_fm
    if common_fm and ((a_fv ^ b_fv) & common_fm):
        return False
    if a.ASRC == b.ASRC and a.ASRC in (isa.A_I0, isa.A_I1):
        if a.TE and b.TE and a.TAG != b.TAG:
            return False
        if a.HE and b.HE and a.HS == b.HS and a.HV != b.HV:
            return False
    return True


def _is_same_input_catchall(hi, lo) -> bool:
    """True when `hi` (lower index) is a strictly more specific tag/head-bit test on the same input."""
    if hi.ASRC != lo.ASRC or hi.ASRC not in (isa.A_I0, isa.A_I1):
        return False
    if not _guards_can_overlap(hi, lo):
        return False
    if (lo.TE and not hi.TE) or (lo.HE and not hi.HE):
        return False
    return bool((hi.TE and not lo.TE) or (hi.HE and not lo.HE))


def _max_urgent_chain(slots) -> int:
    """Longest cycle-free state transition chain across urgent slots (bounded at 12)."""
    all_states = {s.SV for s in slots if s.V and s.SE} | {s.NS for s in slots if s.V and s.NSE}
    edges: dict[int, set[int]] = {}
    for s in slots:
        if not (s.V and s.U and s.NSE):
            continue
        if s.SE:
            edges.setdefault(s.SV, set()).add(s.NS)
        else:
            for st in (all_states or {-1}):
                edges.setdefault(st, set()).add(s.NS)
    # Count max simple path length via DFS from every urgent start state
    best = 0
    for start in edges:
        stack = [(start, frozenset([start]), 0)]
        while stack:
            node, seen, depth = stack.pop()
            if depth > best:
                best = depth
            if depth >= 12:
                continue
            for nxt in edges.get(node, ()):
                if nxt not in seen:
                    stack.append((nxt, seen | {nxt}, depth + 1))
    return best


def analyze_lane_fairness(slot_words: list[int], *, urgent_yield_k: int = 4) -> dict:
    """Return structured Issue #11 fairness & starvation findings for one lane."""
    slots = [isa.decode_slot(w) for w in slot_words]
    n = len(slots)
    catchalls = []
    cross_class = []
    intra_class_overlap = []
    urgent_overlap = []
    always_ready_urgent = []

    for i in range(n):
        si = slots[i]
        if not si.V:
            continue
        if si.U and not si.SE and not si.FM and si.ASRC not in (isa.A_I0, isa.A_I1):
            always_ready_urgent.append(i)
        for j in range(i + 1, n):
            sj = slots[j]
            if not sj.V:
                continue
            if not _guards_can_overlap(si, sj):
                continue
            if si.U and sj.U:
                urgent_overlap.append({"hi": i, "lo": j, "classes": [slot_class(si), slot_class(sj)]})
                continue
            if si.U or sj.U:
                continue
            # Both non-urgent
            ci, cj = slot_class(si), slot_class(sj)
            if ci == cj:
                if _is_same_input_catchall(si, sj):
                    catchalls.append({"hi": i, "lo": j, "class": ci})
                else:
                    intra_class_overlap.append({"hi": i, "lo": j, "class": ci})
            else:
                cross_class.append({"hi": i, "lo": j, "classes": [ci, cj]})

    max_u_chain = _max_urgent_chain(slots)
    return {
        "schema": "tripwire.lane_fairness.v1",
        "valid_slots": sum(1 for s in slots if s.V),
        "urgent_slots": sum(1 for s in slots if s.V and s.U),
        "intentional_catchalls": catchalls,
        "cross_class_contention": cross_class,
        "intra_class_overlap": intra_class_overlap,
        "urgent_overlap": urgent_overlap,
        "always_ready_urgent": always_ready_urgent,
        "max_urgent_chain": max_u_chain,
        "exceeds_urgent_yield_k": max_u_chain > urgent_yield_k,
        "class_rr_safe": True,  # I0/I1/OTHER partition never reorders same-input catch-alls
        "catchall_order_preserved_under_class_rr": True,
        "no_intra_class_overlap": len(intra_class_overlap) == 0,
        "slot_rr_safe": len(catchalls) == 0,
    }


def analyze_image_fairness(image: dict, *, urgent_yield_k: int = 4) -> dict:
    """Analyze every lane in a compiled tripc image."""
    lanes = {}
    for lname, linfo in image.get("lanes", {}).items():
        words = [int(w, 16) for w in linfo["slots"]]
        lanes[lname] = analyze_lane_fairness(words, urgent_yield_k=urgent_yield_k)
    return {"program": image.get("name"), "lanes": lanes}
