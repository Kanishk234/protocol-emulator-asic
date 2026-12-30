"""Opt-in lane scheduling & fairness evaluation harness (Issue #11).

Leaves stock `tripsim.Chip` and `tripsim.Lane` default behavior untouched.
Models intra-lane arbitration variants crossed with Issue #10 SRAM modes:
  Intra-lane variants:
    S0        : stock strict fixed-priority (slot 0 > .. > 11; urgent > rt > nu)
    S2        : NEGATIVE CONTROL — per-slot masked RR over non-urgent (breaks catch-alls!)
    S3        : 3-class (I0 / I1 / OTHER) non-urgent RR, preserves intra-class order
    S4        : S3 + K=4 urgent-streak yield (rt_ok beats nu on yield -> F10b caveat!)
    S7_toggle : S4 + 1-bit yield_to_nu toggle (bounds ALL 3 tiers under P=1+rt+I0+I1!)
  SRAM modes (comparison arms from Issue #10 / PR #21):
    C0, C2, C4_wc
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

from . import Chip, isa
from .asm import Routine, link_routines, reflex

FAIR_POLICIES = ("S0", "S2", "S3", "S4", "S7_toggle")
SRAM_MODES = ("C0", "C2", "C4_wc")


def _cls(s) -> int:
    if s.ASRC == isa.A_I0:
        return 0
    if s.ASRC == isa.A_I1:
        return 1
    return 2


def _pct(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    i = (len(s) - 1) * p / 100.0
    lo, hi = math.floor(i), math.ceil(i)
    return round(s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (i - lo), 2)


def _dist(vals):
    if not vals:
        return {"n": 0, "min": None, "p50": None, "p95": None, "p99": None, "max": None, "mean": None}
    return {
        "n": len(vals),
        "min": min(vals),
        "p50": _pct(vals, 50),
        "p95": _pct(vals, 95),
        "p99": _pct(vals, 99),
        "max": max(vals),
        "mean": round(sum(vals) / len(vals), 2),
    }


def jain(counts) -> float | None:
    if not counts:
        return None
    s = sum(counts)
    sq = sum(c * c for c in counts)
    return round((s * s) / (len(counts) * sq), 4) if sq else 0.0


def _pick_class_rr(lane, nu_ready, rr_cls):
    by_cls = {0: [], 1: [], 2: []}
    for i in nu_ready:
        by_cls[_cls(lane.slots[i])].append(i)
    for off in range(3):
        c = (rr_cls + off) % 3
        if by_cls[c]:
            return by_cls[c][0], c
    return None, None


def _lane_eval_policy(lane, now, policy, st):
    """Exact cycle-accurate model of S0/S2/S3/S4/S7_toggle EVAL logic."""
    e = lane._e = {}
    if not (lane.running or lane.stepping):
        return
    lane.stats["clocks"] += 1
    if now % lane.fire_period and not lane.stepping:
        return
    ready = [n for n, s in enumerate(lane.slots) if lane._ready(s)]
    urgent = [n for n in ready if lane.slots[n].U]
    nu = [n for n in ready if not lane.slots[n].U]
    rt_ok = lane._routine_candidate()

    pick = None
    u_win = False
    nu_win = False
    nu_win_cls = None
    u_yield = False

    if policy == "S0":
        if rt_ok and urgent:
            pick = urgent[0]
            lane.stats["preempted"] += 1
            u_win = True
        elif rt_ok:
            pick = "routine"
        elif ready:
            pick = ready[0]
            u_win = lane.slots[pick].U
            nu_win = not u_win
        else:
            pick = None
    elif policy == "S2":
        # Negative control: blind per-slot masked RR over non-urgent slots
        if rt_ok and urgent:
            pick = urgent[0]
            lane.stats["preempted"] += 1
            u_win = True
        elif rt_ok:
            pick = "routine"
        elif urgent:
            pick = urgent[0]
            u_win = True
        elif nu:
            mask = st["slot_mask"]
            hi = [i for i in nu if (mask >> i) & 1]
            pick = hi[0] if hi else nu[0]
            st["slot_mask"] = (~(((1 << pick) - 1) | (1 << pick))) & 0xFFF
            nu_win = True
    else:
        # S3, S4, S7_toggle: 3-class (I0, I1, OTHER) non-urgent RR
        nu_pick, nu_cls = _pick_class_rr(lane, nu, st["rr_cls"]) if nu else (None, None)
        u_any = bool(urgent)
        nu_any = bool(nu)
        u_yield = (policy in ("S4", "S7_toggle")) and (st["u_streak"] == 3) and (rt_ok or nu_any)
        force_nu = (policy == "S7_toggle") and u_yield and nu_any and ((not rt_ok) or st["yield_to_nu"])
        force_rt = u_yield and rt_ok and not force_nu

        if force_nu:
            pick = nu_pick
            nu_win = True
            nu_win_cls = nu_cls
        elif force_rt:
            pick = "routine"
        elif rt_ok:
            if u_any:
                pick = urgent[0]
                lane.stats["preempted"] += 1
                u_win = True
            else:
                pick = "routine"
        else:
            if u_any:
                pick = urgent[0]
                u_win = True
            elif nu_any:
                pick = nu_pick
                nu_win = True
                nu_win_cls = nu_cls

        # Commit-only state updates (iSLIP discipline)
        if nu_win and nu_win_cls is not None:
            st["rr_cls"] = (nu_win_cls + 1) % 3
        if policy in ("S4", "S7_toggle"):
            if u_win:
                st["u_streak"] = min(3, st["u_streak"] + 1)
            else:
                st["u_streak"] = 0
        if policy == "S7_toggle" and u_yield and rt_ok and nu_any:
            st["yield_to_nu"] = not st["yield_to_nu"]

    if pick is None:
        if lane.rir is not None:
            lane.stats["routine_wait"] += 1
        else:
            lane.stats["idle"] += 1
        return
    if pick == "routine":
        lane.stats["routine_steps"] += 1
        if lane.rir[0] == "ldwb":
            e["latch"] = {"kind": "ldwb", "rd": lane.rir[1], "value": lane.rir[2]}
        else:
            word = lane.rir[1]
            e["latch"] = {"kind": "routine", "word": word, "time": now & 0xFFFF}
            w = isa.decode_routine(word)
            if w["kind"] == "OUT":
                e["reserve"] = w["port"]
        e["consume_rir"] = True
        return
    s = lane.slots[pick]
    lane.stats["fired"][pick] += 1
    latch = {"kind": "reflex", "slot": s, "time": now & 0xFFFF, "n": pick}
    if s.ASRC in (isa.A_I0, isa.A_I1):
        port = lane.inp[s.ASRC - isa.A_I0]
        latch["head"] = port.head()
        if s.DQ:
            port.take()
    e["latch"] = latch
    if s.NSE:
        e["state"] = s.NS
    if s.DST in (isa.DST_O0, isa.DST_O1) and isa.OPS[s.OP] != "CALL":
        e["reserve"] = s.DST - isa.DST_O0
    if s.DFE and s.DF < 3 and isa.OPS[s.OP] != "CALL":
        e["pend"] = s.DF
    if isa.OPS[s.OP] == "CALL":
        e["call"] = s.IMM & 31


def _sram_dem(lane, allow_pre, entry_ret):
    if not lane.running:
        return False
    if lane.mem_req is not None:
        return True
    if entry_ret is not None:
        return False
    if not lane.rb or lane.rir is not None:
        return False
    if not lane.rstep_inflight:
        return True
    if not allow_pre or lane.exec_latch is None:
        return False
    if lane.exec_latch["kind"] == "ldwb":
        return True
    if lane.exec_latch["kind"] != "routine":
        return False
    w = isa.decode_routine(lane.exec_latch["word"])
    return w["kind"] in ("ALU", "LDI", "LDIH", "OUT") or (
        w["kind"] == "SYS" and isa.SYS_NAMES.get(w["fn"]) != "RET"
    )


def run_fairness(
    chip: Chip,
    clocks: int,
    *,
    policy: str = "S0",
    sram_mode: str = "C0",
    active_slots=(0, 1),
    adv_host: bool = False,
    env=None,
) -> dict:
    if policy not in FAIR_POLICIES:
        raise ValueError(f"Unknown policy {policy!r}")
    if sram_mode not in SRAM_MODES:
        raise ValueError(f"Unknown sram_mode {sram_mode!r}")

    nl = len(chip.lanes)
    lstate = [{"rr_cls": 0, "u_streak": 0, "yield_to_nu": False, "slot_mask": 0xFFF} for _ in range(nl)]
    entry_ret = [None] * nl
    slot_mod3 = 0
    h_cool = 0
    rr_last = 1
    allow_pre = sram_mode == "C4_wc"

    elig_since = {(k, s): None for k in range(nl) for s in active_slots}
    rt_elig_since = [None] * nl
    cls_elig_since = {(k, c): None for k in range(nl) for c in (0, 1, 2)}
    slot_waits = defaultdict(list)
    rt_waits = defaultdict(list)
    cls_waits = defaultdict(list)
    slot_grants = Counter()
    rt_grants = Counter()
    cls_grants = Counter()
    slot_elig_clks = Counter()
    rt_elig_clks = Counter()
    cls_elig_clks = Counter()
    max_open_wait = defaultdict(int)
    max_open_rt_wait = [0] * nl
    max_open_cls_wait = defaultdict(int)
    sram_grants = Counter()
    sram_last = {}
    sram_gaps = defaultdict(list)
    host_grants = 0

    for t in range(clocks):
        if env is not None:
            env(chip, t)
        now = chip.cycle

        pre_ready = {}
        pre_rt_ok = {}
        pre_cls_ready = {}
        for k, lane in enumerate(chip.lanes):
            if not lane.running:
                continue
            pre_rt_ok[k] = lane._routine_candidate()
            if pre_rt_ok[k]:
                rt_elig_clks[k] += 1
                if rt_elig_since[k] is None:
                    rt_elig_since[k] = now
            else:
                rt_elig_since[k] = None
            cls_hit = {0: False, 1: False, 2: False}
            for s in active_slots:
                if s < lane.nslots and lane._ready(lane.slots[s]):
                    pre_ready[(k, s)] = True
                    slot_elig_clks[(k, s)] += 1
                    if elig_since[(k, s)] is None:
                        elig_since[(k, s)] = now
                    if not lane.slots[s].U:
                        cls_hit[_cls(lane.slots[s])] = True
                else:
                    pre_ready[(k, s)] = False
                    elig_since[(k, s)] = None
            for c in (0, 1, 2):
                pre_cls_ready[(k, c)] = cls_hit[c]
                if cls_hit[c]:
                    cls_elig_clks[(k, c)] += 1
                    if cls_elig_since[(k, c)] is None:
                        cls_elig_since[(k, c)] = now
                else:
                    cls_elig_since[(k, c)] = None

        for lane in chip.lanes:
            lane.compute_exec(now)
        for k, lane in enumerate(chip.lanes):
            _lane_eval_policy(lane, now, policy, lstate[k])

        dems = [_sram_dem(chip.lanes[k], allow_pre, entry_ret[k]) for k in range(nl)]
        pre_entry_ret = list(entry_ret)
        entry_ret = [None] * nl
        owner = None
        if sram_mode == "C0":
            rot = now % 4
            if rot == 3 and adv_host:
                owner = "H"
            elif rot < nl and dems[rot]:
                owner = rot
        elif sram_mode == "C2":
            rot = slot_mod3
            slot_mod3 = 0 if slot_mod3 == 2 else slot_mod3 + 1
            if rot == 2 and adv_host:
                owner = "H"
            elif rot < nl and dems[rot]:
                owner = rot
        else:
            if adv_host and h_cool == 0:
                owner = "H"
                h_cool = 3
            elif dems[0] and (nl > 1 and dems[1]):
                owner = 0 if rr_last == 1 else 1
                rr_last = owner
            elif dems[0]:
                owner = 0
                rr_last = 0
            elif nl > 1 and dems[1]:
                owner = 1
                rr_last = 1
            if owner != "H" and h_cool > 0:
                h_cool -= 1

        if owner == "H":
            host_grants += 1
        elif owner is not None:
            l = chip.lanes[owner]
            if l.mem_req is not None and l.mem_req[0] == "ENTRY":
                entry_ret[owner] = chip.sram.read(l.mem_req[1])
                l._m = {"mem_done": True}
            else:
                orig_inf = l.rstep_inflight
                if allow_pre and orig_inf and l.mem_req is None:
                    l.rstep_inflight = False
                l.mem_access(chip.sram)
                l.rstep_inflight = orig_inf
            sram_grants[owner] += 1
            if owner in sram_last:
                sram_gaps[owner].append(now - sram_last[owner])
            sram_last[owner] = now

        if chip.live:
            for u in chip.pins:
                sense = u.cfg.pin_a if u.cfg.pin_s is None else u.cfg.pin_s
                a = u.cfg.idle if sense is None else chip.synced(sense)
                b = 0 if u.cfg.pin_b is None else chip.synced(u.cfg.pin_b)
                u.compute_rx(now, a, b, chip.synced(u.cfg.pin_c))
                u.compute_tx(now, b, a)
        hin = chip.fabric.producers["HOST_IN"]
        if chip.host_in and hin.free() and hin._load is None:
            hin.load(*chip.host_in.popleft())
        hout = chip.fabric.ports["HOST_OUT"]
        if hout.avail() and len(chip.host_out) < chip.host_fifo_depth:
            chip.host_out.append(hout.head())
            hout.take()
        chip.fabric.commit()
        for k, lane in enumerate(chip.lanes):
            lane.commit()
            if pre_entry_ret[k] is not None:
                lane.rpc = pre_entry_ret[k] & 511
        if chip.live:
            for u in chip.pins:
                u.commit()
        chip._sync = [(chip.ui_in, chip.uio_in), chip._sync[0]]
        chip.cycle += 1

        for k, lane in enumerate(chip.lanes):
            latch = lane.exec_latch
            picked_slot = latch["n"] if (latch and latch["kind"] == "reflex") else None
            picked_rt = bool(latch and latch["kind"] in ("routine", "ldwb"))
            picked_cls = _cls(latch["slot"]) if (latch and latch["kind"] == "reflex" and not latch["slot"].U) else None
            if picked_rt:
                rt_grants[k] += 1
                if rt_elig_since[k] is not None:
                    rt_waits[k].append(now - rt_elig_since[k])
                rt_elig_since[k] = None
            elif pre_rt_ok.get(k) and rt_elig_since[k] is not None:
                max_open_rt_wait[k] = max(max_open_rt_wait[k], now - rt_elig_since[k] + 1)
            for s in active_slots:
                if picked_slot == s:
                    slot_grants[(k, s)] += 1
                    if elig_since[(k, s)] is not None:
                        slot_waits[(k, s)].append(now - elig_since[(k, s)])
                    elig_since[(k, s)] = None
                elif pre_ready.get((k, s)) and elig_since[(k, s)] is not None:
                    max_open_wait[(k, s)] = max(max_open_wait[(k, s)], now - elig_since[(k, s)] + 1)
            for c in (0, 1, 2):
                if picked_cls == c:
                    cls_grants[(k, c)] += 1
                    if cls_elig_since[(k, c)] is not None:
                        cls_waits[(k, c)].append(now - cls_elig_since[(k, c)])
                    cls_elig_since[(k, c)] = None
                elif pre_cls_ready.get((k, c)) and cls_elig_since[(k, c)] is not None:
                    max_open_cls_wait[(k, c)] = max(max_open_cls_wait[(k, c)], now - cls_elig_since[(k, c)] + 1)

    return {
        "policy": policy,
        "sram_mode": sram_mode,
        "clocks": clocks,
        "slot_grants": {f"L{k}.s{s}": slot_grants[(k, s)] for k, s in sorted(slot_elig_clks)},
        "slot_wait": {f"L{k}.s{s}": _dist(slot_waits[(k, s)]) for k, s in sorted(slot_elig_clks)},
        "slot_max_open_wait": {f"L{k}.s{s}": max_open_wait[(k, s)] for k, s in sorted(slot_elig_clks)},
        "slot_starved": [
            f"L{k}.s{s}" for (k, s), ec in sorted(slot_elig_clks.items())
            if ec >= 20 and slot_grants[(k, s)] == 0
        ],
        "cls_grants": {f"L{k}.c{c}": cls_grants[(k, c)] for k, c in sorted(cls_elig_clks)},
        "cls_wait": {f"L{k}.c{c}": _dist(cls_waits[(k, c)]) for k, c in sorted(cls_elig_clks)},
        "cls_max_open_wait": {f"L{k}.c{c}": max_open_cls_wait[(k, c)] for k, c in sorted(cls_elig_clks)},
        "cls_starved": [
            f"L{k}.c{c}" for (k, c), ec in sorted(cls_elig_clks.items())
            if ec >= 20 and cls_grants[(k, c)] == 0
        ],
        "rt_grants": {f"L{k}": rt_grants[k] for k in range(nl) if rt_elig_clks[k]},
        "rt_wait": {f"L{k}": _dist(rt_waits[k]) for k in range(nl) if rt_elig_clks[k]},
        "rt_max_open_wait": {f"L{k}": max_open_rt_wait[k] for k in range(nl) if rt_elig_clks[k]},
        "rt_starved": [f"L{k}" for k in range(nl) if rt_elig_clks[k] >= 20 and rt_grants[k] == 0],
        "sram_grants": {f"L{k}": sram_grants[k] for k in range(nl) if sram_grants[k]},
        "sram_gaps": {f"L{k}": _dist(sram_gaps[k]) for k in range(nl) if sram_gaps[k]},
        "sram_jain": jain([sram_grants[k] for k in range(nl) if sram_grants[k]]),
        "host_grants": host_grants,
    }


def make_loop_routine(iters=200):
    return Routine().ldi("r0", iters).label("lp").alu("ADD", "r1", "r1", 1).djnz("r0", "lp").ret()
