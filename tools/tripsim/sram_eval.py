"""SRAM bandwidth and read-efficiency characterization harness (Issue #10).

Leaves stock `tripsim.Chip` and `tripsim.Lane` default behavior untouched.
Adds:
  - Cycle-accurate host-slot SRAM modeling (matching src/trw_spi.v + src/trw_host.v,
    including trailing (N+1) speculative reads and run-gated write drops).
  - Pluggable arbitration/fetch policies for clean ablation:
      C0       : stock mod-4 [L0, L1, idle, HOST], !ex_rt
      C2       : fixed mod-3 [L0, L1, HOST], !ex_rt
      C2b      : negative-control trap mod-2 [L0, L1] + host steal, !ex_rt
      C3       : work-conserving HOST(cooldown) > RR(L0, L1), !ex_rt
      C4_mod2  : mod-2 [L0, L1] + host steal(cooldown) + non-spec 1-ahead fetch
      C4_wc    : work-conserving HOST(cooldown) > RR(L0, L1) + non-spec 1-ahead fetch
  - Exact 6-category access classification, grant/completion latency percentiles,
    slot utilization, dead-slot accounting, and saturation sweeps.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import tripwire_spec as S
from . import Chip, isa
from .asm import Routine, link_routines, reflex

CLK_HZ = 50_000_000
SRAM_SIZE = S.HOST_MAP["sram"][1]
POLICIES = ("C0", "C2", "C2b", "C3", "C4_mod2", "C4_wc")


def _pct(vals, p):
    if not vals:
        return None
    s = sorted(vals)
    idx = (len(s) - 1) * p / 100.0
    lo, hi = math.floor(idx), math.ceil(idx)
    return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (idx - lo)


def _stats(vals):
    if not vals:
        return {"n": 0, "min": None, "p50": None, "p95": None, "p99": None, "max": None, "mean": None}
    return {
        "n": len(vals),
        "min": min(vals),
        "p50": round(_pct(vals, 50), 2),
        "p95": round(_pct(vals, 95), 2),
        "p99": round(_pct(vals, 99), 2),
        "max": max(vals),
        "mean": round(sum(vals) / len(vals), 2),
    }


def _rt_fet_ok(lane, allow_prefetch: bool) -> bool:
    """Non-speculative fetch eligibility during EXEC (mirrors src/trw_lane.v patch)."""
    if not lane.rstep_inflight:
        return True
    if not allow_prefetch:
        return False
    latch = lane.exec_latch
    if latch is None:
        return True
    if latch["kind"] == "ldwb":
        return True
    if latch["kind"] != "routine":
        return False
    w = isa.decode_routine(latch["word"])
    k = w["kind"]
    if k in ("ALU", "LDI", "LDIH", "OUT"):
        return True
    if k == "SYS":
        return isa.SYS_NAMES.get(w["fn"]) != "RET"
    return False


class SRAMHarness:
    """Executes a `Chip` clock-by-clock under a chosen SRAM arbitration/fetch policy."""

    def __init__(
        self,
        chip: Chip,
        policy: str = "C0",
        *,
        host_cooldown: int = 4,
        host_spi_reads=None,
        host_sck_div: int = 8,
        host_raw_reads=None,
        host_write_attempt_cycles=None,
    ):
        if policy not in POLICIES:
            raise ValueError(f"Unknown policy {policy!r}; expected one of {POLICIES}")
        self.chip = chip
        self.policy = policy
        self.nl = len(chip.lanes)
        self.host_cooldown = host_cooldown
        self.h_cool = 0
        self.rr_last = 1  # start granting L0 on simultaneous tie
        self.slot_mod3 = 0

        self.allow_prefetch = policy in ("C4_mod2", "C4_wc")
        self.is_wc = policy in ("C3", "C4_wc")
        self.is_mod2 = policy in ("C2b", "C4_mod2")

        # Telemetry
        self.total_cycles = 0
        self.slot_used_by = Counter()       # "L0", "L1", "HOST", "IDLE"
        self.dead_slot2_cycles = 0
        self.reads_by_req = Counter()
        self.writes_by_req = Counter()
        self.kind_counts = Counter()
        self.cls_counts = Counter()
        self.loop_refetch_count = 0
        self.data_reread_count = 0
        self.last_written_gen = {}
        self.last_seen_read = {}

        self.grant_lat = defaultdict(list)
        self.comp_lat = defaultdict(list)
        self.access_gaps = defaultdict(list)
        self.last_access_cyc = {}
        self.demand_cycles = Counter()
        self.blocked_cycles = Counter()
        self.outstanding_hist = Counter()
        self.req_since = [None] * self.nl
        self.lane_in_rir = [None] * self.nl
        self.entry_ret = [None] * self.nl  # 1-clock ret==2 ENTRY return delay (matches trw_lane.v)

        self.useful_instr_exec = 0
        self.useful_ld_exec = 0
        self.useful_st_exec = 0
        self.useful_entry_exec = 0
        self.useful_host_words = 0
        self.delayed_buffered_instr = 0
        self.spec_discarded_host = 0
        self.aborted_host_writes = 0
        self.aborted_lane_pending = 0
        self.host_reads_issued = 0
        self.host_reads_delivered = 0
        self.host_read_values = []

        # Host SPI read bursts: (start_cycle, addr, n_words) -> n_words + 1 reads (trailing spec)
        self.host_req_events = {}
        for start, addr, nwords in (host_spi_reads or []):
            t = start
            self.host_req_events[t] = (addr % SRAM_SIZE, False)
            t += 8 * host_sck_div
            for i in range(1, nwords + 1):
                self.host_req_events[t] = ((addr + i) % SRAM_SIZE, i == nwords)
                t += 16 * host_sck_div
        # Optional raw host read events (for adversarial rate testing): (cycle, addr, is_spec)
        for cyc, addr, is_spec in (host_raw_reads or []):
            self.host_req_events[cyc] = (addr % SRAM_SIZE, is_spec)

        self.host_pending = None
        self.host_write_attempt_cycles = set(host_write_attempt_cycles or [])

    def _lane_demand(self, k):
        lane = self.chip.lanes[k]
        if not (lane.running or lane.stepping):
            return None
        if lane.mem_req is not None:
            return lane.mem_req[0]
        if self.entry_ret[k] is not None:
            return None  # ret == 2'd2: ENTRY return in flight; rpc not updated yet!
        if lane.rb and lane.rir is None and _rt_fet_ok(lane, self.allow_prefetch):
            return "FETCH"
        return None

    def _lane_mem_access(self, k, lane):
        """Same as Lane.mem_access(), with optional non-speculative 1-ahead fetch & ret==2 delay."""
        m = lane._m = {}
        req = lane.mem_req
        if req is not None:
            if req[0] == "ENTRY":
                # Registered SRAM read completes next clock (ret == 2'd2 -> rpc <= mem_rdata)
                self.entry_ret[k] = self.chip.sram.read(req[1])
            elif req[0] == "LD":
                m["rir"] = ("ldwb", req[2], self.chip.sram.read(req[1]))
            else:
                self.chip.sram.write(req[1], req[2])
            m["mem_done"] = True
        elif lane.rb and lane.rir is None and self.entry_ret[k] is None and _rt_fet_ok(lane, self.allow_prefetch):
            m["rir"] = ("instr", self.chip.sram.read(lane.rpc))
            m["rpc"] = (lane.rpc + 1) & (SRAM_SIZE - 1)

    def _select_owner(self, now, lane_dems, host_dem):
        """Returns ('L0'|'L1'|'HOST'|None)."""
        if self.policy == "C0":
            rot = now % 4
            if rot == 2:
                self.dead_slot2_cycles += 1
                return None
            if rot == 3:
                return "HOST" if host_dem else None
            return f"L{rot}" if (rot < self.nl and lane_dems[rot] is not None) else None

        if self.policy == "C2":
            rot = self.slot_mod3
            if rot == 2:
                return "HOST" if host_dem else None
            return f"L{rot}" if (rot < self.nl and lane_dems[rot] is not None) else None

        if self.is_mod2:
            if self.h_cool == 0 and host_dem:
                return "HOST"
            k = now & 1
            return f"L{k}" if (k < self.nl and lane_dems[k] is not None) else None

        # Work-conserving: HOST (with cooldown) > RR(L0, L1)
        if self.h_cool == 0 and host_dem:
            return "HOST"
        want0 = lane_dems[0] is not None
        want1 = self.nl > 1 and lane_dems[1] is not None
        if want0 and want1:
            g = 0 if self.rr_last == 1 else 1
            self.rr_last = g
            return f"L{g}"
        if want0:
            self.rr_last = 0
            return "L0"
        if want1:
            self.rr_last = 1
            return "L1"
        return None

    def step(self):
        chip = self.chip
        now = chip.cycle

        if now in self.host_req_events:
            addr, is_spec = self.host_req_events[now]
            self.host_pending = {"addr": addr, "is_spec": is_spec, "req_cyc": now}
        if now in self.host_write_attempt_cycles:
            if any(l.running for l in chip.lanes):
                self.aborted_host_writes += 1
                self.cls_counts["aborted_invalidated"] += 1

        # Pre-step snapshot & demand tracking
        pre_rir = [l.rir for l in chip.lanes]
        pre_mem_req = [l.mem_req for l in chip.lanes]
        pre_rpc = [l.rpc for l in chip.lanes]

        # Execute compute_exec and compute_eval exactly like Chip.step()
        for lane in chip.lanes:
            lane.compute_exec(now)
        for lane in chip.lanes:
            lane.compute_eval(now)

        lane_dems = [self._lane_demand(k) for k in range(self.nl)]
        host_dem = self.host_pending is not None

        for k in range(self.nl):
            if lane_dems[k] is not None:
                self.demand_cycles[f"L{k}"] += 1
                if self.req_since[k] is None:
                    self.req_since[k] = now
            else:
                self.req_since[k] = None
        if host_dem:
            self.demand_cycles["HOST"] += 1
        self.outstanding_hist[
            sum(1 for d in lane_dems if d is not None) + int(host_dem)
        ] += 1

        # Apply pending ret == 2'd2 ENTRY return on this clock edge (matches trw_lane.v:378)
        pre_entry_ret = list(self.entry_ret)
        for k in range(self.nl):
            self.entry_ret[k] = None

        owner = self._select_owner(now, lane_dems, host_dem)
        for k in range(self.nl):
            if lane_dems[k] is not None and owner != f"L{k}":
                self.blocked_cycles[f"L{k}"] += 1
        if host_dem and owner != "HOST":
            self.blocked_cycles["HOST"] += 1

        # Execute SRAM access for chosen owner
        if owner is None:
            self.slot_used_by["IDLE"] += 1
        elif owner == "HOST":
            hp = self.host_pending
            self.host_pending = None
            if self.host_cooldown > 0:
                self.h_cool = self.host_cooldown - 1
            self.slot_used_by["HOST"] += 1
            self.reads_by_req["HOST"] += 1
            self.kind_counts["HOST_RD"] += 1
            self.host_reads_issued += 1
            gl = now - hp["req_cyc"]
            self.grant_lat["HOST"].append(gl)
            self.comp_lat["HOST"].append(gl + 1)
            if "HOST" in self.last_access_cyc:
                self.access_gaps["HOST"].append(now - self.last_access_cyc["HOST"])
            self.last_access_cyc["HOST"] = now
            addr = hp["addr"]
            if hp["is_spec"]:
                self.spec_discarded_host += 1
                self.cls_counts["speculative_discarded"] += 1
            else:
                self.useful_host_words += 1
                self.host_reads_delivered += 1
                self.host_read_values.append(chip.sram.mem[addr])
                self.cls_counts["useful_consumed"] += 1
                wg = self.last_written_gen.get(addr, 0)
                if self.last_seen_read.get(("HOST", addr, "HOST_RD")) == wg:
                    self.data_reread_count += 1
                self.last_seen_read[("HOST", addr, "HOST_RD")] = wg
        else:
            k = int(owner[1])
            kind = lane_dems[k]
            self.slot_used_by[owner] += 1
            gl = now - (self.req_since[k] if self.req_since[k] is not None else now)
            self.grant_lat[owner].append(gl)
            self.grant_lat[kind].append(gl)
            if owner in self.last_access_cyc:
                self.access_gaps[owner].append(now - self.last_access_cyc[owner])
            self.last_access_cyc[owner] = now
            self.req_since[k] = None
            self._lane_mem_access(k, chip.lanes[k])
            if kind == "ST":
                addr = pre_mem_req[k][1] % SRAM_SIZE
                self.writes_by_req[owner] += 1
                self.kind_counts["ST"] += 1
                self.last_written_gen[addr] = self.last_written_gen.get(addr, 0) + 1
                self.useful_st_exec += 1
                self.cls_counts["useful_consumed"] += 1
                self.comp_lat["ST"].append(gl + 1)
            else:
                if kind == "ENTRY":
                    addr = pre_mem_req[k][1] % SRAM_SIZE
                    self.useful_entry_exec += 1
                    self.comp_lat["ENTRY"].append(gl + 1)
                    self.cls_counts["useful_consumed"] += 1
                elif kind == "LD":
                    addr = pre_mem_req[k][1] % SRAM_SIZE
                    self.useful_ld_exec += 1
                    self.comp_lat["LD"].append(gl + 1)
                    self.cls_counts["useful_consumed"] += 1
                    self.lane_in_rir[k] = {"kind": "LD", "addr": addr, "fet_cyc": now, "wait_cyc": 0}
                else:
                    addr = pre_rpc[k] % SRAM_SIZE
                    self.lane_in_rir[k] = {"kind": "FETCH", "addr": addr, "fet_cyc": now, "wait_cyc": 0}
                    self.cls_counts["useful_consumed"] += 1
                self.reads_by_req[owner] += 1
                self.kind_counts[kind] += 1
                wg = self.last_written_gen.get(addr, 0)
                if self.last_seen_read.get((owner, addr, kind)) == wg:
                    if kind == "FETCH":
                        self.loop_refetch_count += 1
                    elif kind == "LD":
                        self.data_reread_count += 1
                self.last_seen_read[(owner, addr, kind)] = wg

        if owner != "HOST" and self.h_cool > 0:
            self.h_cool -= 1
        if self.policy == "C2":
            self.slot_mod3 = 0 if self.slot_mod3 == 2 else self.slot_mod3 + 1

        # Pin units & host FIFOs (exact match to Chip.step())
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

        # Clock edge commit
        chip.fabric.commit()
        for k, lane in enumerate(chip.lanes):
            lane.commit()
            if pre_entry_ret[k] is not None:
                lane.rpc = pre_entry_ret[k] & (SRAM_SIZE - 1)
        if chip.live:
            for u in chip.pins:
                u.commit()
        chip._sync = [(chip.ui_in, chip.uio_in), chip._sync[0]]
        chip.cycle += 1
        for obs in chip.observers:
            obs(chip)

        # Track RIR consume
        for k in range(self.nl):
            meta = self.lane_in_rir[k]
            if meta is not None:
                if chip.lanes[k].rir is None and pre_rir[k] is not None:
                    if meta["kind"] == "FETCH":
                        self.useful_instr_exec += 1
                        if meta["wait_cyc"] > 1:
                            self.delayed_buffered_instr += 1
                        self.comp_lat["FETCH_TO_EVAL"].append(now - meta["fet_cyc"])
                    elif meta["kind"] == "LD":
                        self.comp_lat["LD_TO_EVAL"].append(now - meta["fet_cyc"])
                    self.lane_in_rir[k] = None
                elif chip.lanes[k].rir is not None:
                    meta["wait_cyc"] += 1

        self.total_cycles += 1

    def run_for(self, n, env=None):
        for _ in range(n):
            if env is not None:
                env(self.chip)
            self.step()

    def finalize(self):
        for lane in self.chip.lanes:
            if lane.rir is not None:
                self.aborted_lane_pending += 1
            if lane.mem_req is not None:
                self.aborted_lane_pending += 1

    def summary(self, name):
        tc = self.total_cycles
        tot_reads = sum(self.reads_by_req.values())
        tot_writes = sum(self.writes_by_req.values())
        tot_access = tot_reads + tot_writes
        useful_accesses = tot_access - self.spec_discarded_host
        useful_words = (
            self.useful_instr_exec
            + self.useful_ld_exec
            + self.useful_st_exec
            + self.useful_entry_exec
            + self.useful_host_words
        )
        return {
            "policy": self.policy,
            "workload": name,
            "cycles": tc,
            "sram_util_pct": round(100.0 * tot_access / tc, 2) if tc else 0.0,
            "dead_slot2_pct": round(100.0 * self.dead_slot2_cycles / tc, 2) if tc else 0.0,
            "slot_used_by": dict(self.slot_used_by),
            "reads_total": tot_reads,
            "writes_total": tot_writes,
            "useful_access_ratio": round(useful_accesses / tot_access, 4) if tot_access else 0.0,
            "useful_words_per_clk": round(useful_words / tc, 4) if tc else 0.0,
            "useful_mb_per_s_50mhz": round((useful_words * 2) * CLK_HZ / tc / 1e6, 2) if tc else 0.0,
            "classification": {
                "useful_consumed": self.cls_counts["useful_consumed"],
                "delayed_buffered_instr": self.delayed_buffered_instr,
                "speculative_discarded": self.cls_counts["speculative_discarded"],
                "aborted_invalidated": self.cls_counts["aborted_invalidated"],
                "in_flight_at_end": self.aborted_lane_pending,
                "loop_instr_refetches": self.loop_refetch_count,
                "data_rereads_unchanged": self.data_reread_count,
            },
            "grant_lat": {k: _stats(v) for k, v in self.grant_lat.items()},
            "access_gaps": {k: _stats(v) for k, v in self.access_gaps.items()},
            "demand_cycles": dict(self.demand_cycles),
            "blocked_cycles": dict(self.blocked_cycles),
        }


def make_routine_chip(routines_per_lane):
    chip = Chip(lanes=2)
    all_r, idx_map = [], {}
    for k, r in enumerate(routines_per_lane):
        if r is not None:
            idx_map[k] = len(all_r)
            all_r.append(r)
    chip.load_sram(link_routines(all_r))
    for k, ridx in idx_map.items():
        chip.lanes[k].load_slot(0, reflex(op="CALL", f=ridx, state=0, ns=1))
    return chip
