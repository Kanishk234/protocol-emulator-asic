# TRIPWIRE latency · L1 and L5 independent contention audit

2026-12-22 UTC. Base `2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b`.
Audit of local branch `latency-local` at checkpoint `a26eb5d`, including
the saved, subsequently reviewed test-only instrumentation. All numbers
are digital simulation at the modeled 50 MHz clock (20 ns per cycle).
No modification to RTL, firmware, or production parameters was made for
the SDK candidates. The mixed-traffic images are test fixtures.

## Decisions

| Lane | Disposition | Evidence and limits |
|---|---|---|
| L1 capture-to-commit | MEASURED/NO CHANGE JUSTIFIED | Across 81 selected clean non-stress Verilator rows, the largest UART acceptance-to-commit interval was 101 clocks (2.02 µs). The worst host-delivery byte in the historical stock P1 row spent only 37 clocks reaching publication. Measured SRAM grant delays at most 3 clocks; the longest capture delay arose before requesting the store. |
| L5 competing protocol demand | MEASURED/NO CHANGE JUSTIFIED | Across all 48 directed matched mixed-traffic rows, all 208 UART payloads per row were delivered/released in exact order. All 16 active command/response rows returned every 32-byte response sequence with 35-clock response onset and minimum 28-clock setup. Multiple masters had simultaneous pending requests. Grant and read-return bounds held, and the UART host ledger was invariant to the tested SPI traffic after normalization of routine addresses. The evidence supports retaining the existing rotating SRAM service. |

These decisions are scoped to the frozen workloads, four offsets, the
stock clock, fixed48 policy, normal P1 ownership contract and the
observed competitors. They do not qualify arbitrary traffic, all phase
relationships, passive/active firmware fitting in simultaneous use with
other profiles, electrical timing or physical signoff. SDK modes
shared/IRQ/both miss the 15% p99 improvement gate on the 208-frame
streams despite the measured goodput improvement.

## Evidence selection and integrity

* `runs/V0/{uart,passive}{0..3}-stock`, `runs/V2/{uart,passive}{0..3}-{shared,irq}`,
  `runs/V1/{uart,passive}{0..3}-both` are the nonactive fixtures.
* `runs/V4/active{0..3}-{stock,shared,irq,both}` supplies the active fixtures.
  V4 reran the online MISO stability assertion. Each of its 16 ledgers
  is byte-identical to its earlier V0/V2/V1 counterpart. Only V4 is used
  for final active scores.
* The 48 selected `ledger.json` files and their sibling `results.xml`
  passed the strengthened offline `latency_score.measure(load(path))`
  independently, with exactly one executed testcase per XML, no failure
  or skip. The source seed is 4194304, ARM_ID 771 and modeled host SPI
  H=4. Verilator 5.049 development `v5.048-266-g5ab2bf1ec`; cocotb 2.0.1.
  The corresponding Icarus 14.0 development runs use cocotb 2.0.1 and
  identical seed and configuration.
* SHA-256 of the sorted 48-line evidence manifest, encoded UTF-8 as
  `<project-relative POSIX path> <file SHA-256>\n` per line,
  is `ef915a5060017d3bf4bfb2aed8fb227872d3bf58b1842b9195f62162dc9cd3bb`.
  The manifest includes the selected ledgers rather than duplicated
  simulator runs.
* Independently compared 20 matching Icarus/Verilator ledger pairs;
  all 20 are byte-identical. Icarus evidence is `runs/{p1-stock,p1-minimal,
  short-stock,sparse-stock,early-stock,late-stock,long-stock,stress22-stock,
  stress23-stock,stress70-stock}/sim_chip/ledger.json`, plus
  `runs/hostactive/sim_chip/ledger.json` and nine `runs/I1/*/sim_chip/ledger.json`.
  These pair respectively with the same workload names in V0 (active
  with V4 identical to V0) or V1. The I1 rows are p1-shared/irq/both,
  early/late/long-shared and stress22/23/70-shared. Active offset 0
  stock is the only Icarus active fixture among these retained pairs.
  Full active candidate and phase coverage exists in Verilator.

The independent audit also compared actual `tx`, acceptance events,
batches, polls, final cursors, flags, and L0/host SRAM accesses, rather
than comparing aggregates. Within each SDK mode every one of those
UART/host records matches the UART-only offset-0 row for all 12 fixture/
offset combinations. Active fixture routine instruction addresses move
32 words earlier because its table is 32 words smaller. For comparison,
add 32 to L0 read addresses at or above 195 in the active fixture, leaving
ring/metadata, entry table and host accesses as recorded. All 2,977
relocated instruction reads per row then match the stock fixture's
address and cycle. No timing field was normalized away.
UART-only offset repeats are identical actual workloads, since there
is no companion SPI signal to shift.

## Host delivery results for 208 frames

Each table entry is identical in all 12 fixture/offset combinations.
Thus the table describes individual matched runs, with no averaging.
Both SPI fixture types use the same UART traffic and service origin as
UART-only. Every row offered, accepted, committed, delivered and released
208 UART words; no rejects, duplicate delivery or reordered data.
Every passive row captured 64 of 64 offered SPI bytes into successive
SRAM addresses 163–226 in exact order. Every active row executed 32 lookup
transactions and gave all 32 expected replies.

| Mode | p50 (µs) | p95 (µs) | p99 (µs) | Max (µs) | B/s | Peak / 128 | Free | Host SPI tx | p99 improvement | Gate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Stock | 426.13 | 529.56 | 539.16 | 541.82 | 151,143 | 121 | 7 | 56 | — | baseline |
| Shared | 386.28 | 508.08 | 532.08 | 541.68 | 161,048 | 121 | 7 | 48 | 1.31% | below 15% |
| IRQ | 410.04 | 517.68 | 532.08 | 541.68 | 154,750 | 119 | 9 | 51 | 1.31% | below 15% |
| Both | 374.25 | 503.28 | 532.08 | 541.68 | 165,150 | 119 | 9 | 43 | 1.31% | below 15% |

Goodput is measured from first UART acceptance to last SDK delivery.
The p99 is the nearest rank, p50 uses the interpolated median.
Every tested mode maintains headroom, useful throughput and worst
delivery under the matched baseline. The remaining tail is principally
waiting for host service/release.

## L1 capture and publication

| Mode, every 208-frame fixture/offset | Max accept→store demand (clocks) | Max store demand→grant | Max store→commit | Max accept→commit |
|---|---:|---:|---:|---:|
| Stock | 20 | 1 | 16 | 37 |
| Shared | 20 | 1 | 16 | 37 |
| IRQ | 20 | 1 | 16 | 37 |
| Both | 80 | 1 | 16 | 97 |

The aggregate maximum components are independent maxima. For actual slow capture
examples, the following rows preserve the same byte within each run
and all timestamps are relative to its own post-open origin.

| Run / offered index (0-based) | Accept | Store demand | Store grant | Commit | Capture latency | Nearby previous release |
|---|---:|---:|---:|---:|---:|---:|
| P1 stock / 980 | 235528 | 235612 | 235613 | 235629 | 101 | 235565 |
| Active0 both / 160 | 38728 | 38808 | 38809 | 38825 | 97 | 38761 |
| Stress +22 stock / 128 | 31048 | 31200 | 31201 | 31217 | 169 | 31153 |
| P1 fixed16 overloaded / 160 | 38728 | 39764 | 39765 | 39781 | 1053 | 39717 |

The first two are supported-load examples. Both's 97 clocks are
localized to release timing in every fixture (including UART-only),
with a single clock granted delay for the write and 16 clocks for
publication. The 20 ns modeled clock yields 1.94 µs and the full
frame interval is 240 clocks (4.8 µs). The +22 stress control leaves
no free words and is outside the normal supported headroom gate.
The overloaded fixed16 row shows upstream waiting before the store
request when the ring fills, with explicit sticky loss; this is
not evidence to alter arbitration.

For the historical 1,024-frame P1 stock run, the slowest delivery is
offered index 96, 27,091 clocks (541.82 µs). The exact non-overlapping
stages are 21 accept→store, 16 store→commit, 15,394 waiting behind
earlier delivery, 2,854 release confirmation, 0 threshold wait, 0
poll-start delay, 1,058 pre-payload transfers, 6,690 payload span and
1,058 fresh validation to delivery. Thus acceptance→commit is
37/27,091 clocks (0.14%) of this byte's delivery tail. Neither
a 240-clock accept-to-commit threshold on the supported traffic nor
the preregistered 10% dominance threshold is triggered.

## L5 actual request concurrence

The monitor collects an eligible SRAM request when a lane's access
register or eligible routine fetch is pending, or the host request
register is valid. Read return is checked on the next clock edge.
Counts include instruction fetch and data access after opening,
with the final status/cursor readback. They exclude pre-service
program loading.

| Requester and operation | Stock and IRQ | Shared and Both | Demand→grant p99 / max | Read demand→return p99 / max |
|---|---:|---:|---:|---:|
| L0 (all fixtures), reads | 3190 | 3190 | 3 / 3 | 4 / 4 |
| L0 (all fixtures), writes | 421 | 421 | max 3 | — |
| L1 (UART-only), none | 0 | 0 | — | — |
| L1 (passive), reads | 256 | 256 | 3 / 3 | 4 / 4 |
| L1 (passive), writes | 64 | 64 | max 3 | — |
| L1 (active), reads | 128 | 128 | 3 / 3 | 4 / 4 |
| L1 (active), writes | 0 | 0 | — | — |
| Host, reads including audit readback | 325 | 305 | 3 / 3 | 4 / 4 |

The p99/max columns for populated requesters refer to the measured
whole requester interval distributions, including both access types
where applicable. Actual grant→read return remains exactly one clock.
The 421 L0 writes comprise 208 stored payloads, 208 publishes and
5 cumulative releases. Host reads include 5 physical lookahead/
cursor snapshot words associated with final audit readback in every
208-frame row. Those five reads do not belong to host service goodput.
The active workload performs 4 actual L1 SRAM reads for each response:
entry-table word, instruction, reply data at `163 + command`, return
instruction. Rechecked the complete address sequence
`[2, 223, 163+command, 224]` in every active run and confirmed all
four accesses within that command's last received-bit to first
response-bit window.

The following per-row table counts cycles during which multiple
requesters were eligible (inclusive demand→grant intervals).
Each tuple is L0∩L1, L0∩host, L1∩host, all three. Pair counts include
triple overlaps. This records actual observed pending concurrence.
It avoids inferring contention from SPI traffic presence alone.

| Fixture + offset | Stock | Shared | IRQ | Both |
|---|---|---|---|---|
| UART-only 0–3 (identical individually) | 0/75/0/0 | 0/79/0/0 | 0/78/0/0 | 0/67/0/0 |
| Passive 0 | 168/75/5/1 | 168/79/6/1 | 168/78/10/1 | 168/67/8/2 |
| Passive 1 | 144/75/5/1 | 144/79/6/1 | 144/78/10/1 | 144/67/8/2 |
| Passive 2 | 160/75/12/2 | 160/79/20/3 | 160/78/26/3 | 160/67/12/3 |
| Passive 3 | 144/75/12/2 | 144/79/20/3 | 144/78/26/3 | 144/67/12/3 |
| Active 0 | 82/75/2/2 | 76/79/0/0 | 76/78/0/0 | 76/67/1/0 |
| Active 1 | 78/75/1/1 | 72/79/0/0 | 72/78/0/0 | 72/67/1/0 |
| Active 2 | 67/75/0/0 | 62/79/0/0 | 62/78/0/0 | 62/67/0/0 |
| Active 3 | 56/75/0/0 | 52/79/0/0 | 52/78/0/0 | 52/67/0/0 |

For clarity, although passive rows have more accesses, their SRAM
writes preserve a capture result while the active test actually reads
SRAM to prepare a prompt SPI reply. Both preserve real concurrent
requests. The rotating-slot RTL gives each requester its documented
service opportunity independently; the traces show no wait exceeding
three clocks. L5's contention gate therefore passes for the measured
schedule. This is a reason not to introduce arbitration, banking,
reserved service, isolation or more SRAM ports for L1/L5 now.

## Direct active pin latency

Active SPI mode 0 sends 32 command/response exchanges with 64 clocks
per bit, 1,208-clock select-to-select spacing and an 8-clock slip
relative to five UART frame periods, using offsets 0–3. The expected
response to command `c` is `(73*c+19) & 127`. All sixteen V4 rows
passed all 32 round trips, exact in-order command selection,
expected reply bytes, chip select gating, sampled output enable,
stable first response bit from first low to sample, and setup.

| Every active mode/offset | Samples per row | Min response (clocks) | p50/p99/max (clocks) | Min setup (clocks) | Response (modeled µs) |
|---|---:|---:|---:|---:|---:|
| V4 active 0, 1, 2, 3 | 32 | 35 | 35 / 35 / 35 | 28 | 0.70 |

Time is the last command-bit rising edge to first stable low of the
next response byte (every response begins with a low bit by design);
the return is sampled at the next relevant rising SCK edge. It
includes command decode and SRAM lookup under this particular bit
schedule. Pad sample indices are relative to Wire recording and
correspond to rising-cycle timestamps plus a one-sample offset when
aligning with the SRAM ledger. Delta values are unchanged. Direct
response and UART→SDK delivery measure different endpoints.

## Review of related loss/age controls

The frozen +23 expectation remains a failed check for IRQ and both.
All four +22 arms delivered 208. Stock/shared +23 had 177
admissions, 176 commits (one accepted word remains uncommitted),
48 delivered/released, 31 explicit rejects, first rejection at
index 129, sticky loss bit and halted reader. IRQ/both +23
delivered and released all 208 with zero loss; their retained
XMLs fail the required-loss assertion. Their first release at
30,993 precedes the control's first rejected acceptance at
31,288, while stock/shared first release at 31,393 follows it.
The predeclared +25 follow-up gave all four modes 177 accepted,
176 committed, 48 delivered/released, 31 rejected, sticky
loss and the same first-reject clock 31,288. +70 gave all
modes 129 accepted, 128 committed, 0 delivered/released, 79
explicit rejects. No performance scores are assigned to these
loss arms. Remaining queued or uncommitted data cannot be counted
as delivered. The failed +23 XMLs still stand as the original
preregistered veto.

The corrected age policy's authoritative paths are `runs/V3/{p1,
short,sparse}-age/ledger.json`, superseding V1's age rows.
Independent replay of the completed metadata snapshots confirms
the full minimum/age choice in every delivered V3 batch. Example:
short-age batch at offered index 24 sees backlog in the release probe
at cycle 17,052, chooses minimum 1 at 19,906 and delivers at 23,831.
Older V1 omitted the release observation. V3's short and sparse
p99 are 177.74/162.06 µs and pass their respective row gates.
P1-age p99 534.36 µs remains at stock and fails the sustained
15% gate. Fixed16 under sustained P1 rejects 847. Age evidence
validates the external test policy in these workloads only, with
the known finite tail and synchronous callbacks. Qualification of
a production age API would additionally need a real monotonic
clock source, integration with ambiguous transport returns and
caller pause/reset semantics; no such API was integrated here.

## Scorer sensitivity and caveats

Replayed in-memory negative mutations of the active0-stock ledger on
the final score implementation. The following all triggered
assertions (8 of 8): an incorrect accepted payload, duplicate delivered
payload, publication before storage, a four-clock late grant, one-clock
late read return, zeroed SPI payload reply, wrong snapshot epoch and
wrong active command response. These are independent offline
mutations, separate from online simulator failure controls.

A synthetic mutation that forges a plausible first-low timestamp
and a matching duration still passes the offline summary validation;
that validation lacks the full MISO sample array. Arbitrarily replacing
the pad digest with another valid hex digest or deleting the very
last final audit readback grant also passes the offline summary alone.
These are reproducibility / integrity limitations, not observed chip
behavior. Actual response stability was checked online on V4; retained
matched digests, cross-simulator byte equality and the manifest above
bind audited evidence. The raw full MISO and pad waveform samples
were not persisted per run, so independent reconstruction of all
recorded pin edges from the summary is unavailable. Full candidate
active phase sweeps under Icarus and broader protocol traffic are
outside the completed receipt coverage. No arbitrary-phase statistical
tail or p99.9 claim.

## Reproduce the audit from saved evidence

From the latency checkout, activate its venv (the simulation drivers
and portable Windows build are documented separately). The following
offline read-only Python script selects the exact 48 ledgers, validates
the sibling XML and scored counters, asserts the normalized matched
UART/host traces and active data addresses, and emits the overlap
counts and the bundle hash.

```python
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path
from latency_score import load, measure
from test_uart_ring_service import SPI_BYTES

manifest = []
for mode in ("stock", "shared", "irq", "both"):
    folder = {"stock": "V0", "shared": "V2", "irq": "V2", "both": "V1"}[mode]
    ref = load(Path(f"runs/{folder}/uart0-{mode}/ledger.json"))
    for kind in ("uart", "passive", "active"):
        for phase in range(4):
            runfolder = "V4" if kind == "active" else folder
            p = Path(f"runs/{runfolder}/{kind}{phase}-{mode}/ledger.json")
            row = load(p)
            metrics = measure(row)
            assert metrics["returned"] == metrics["offered"] == 208
            assert metrics["accepted"] == metrics["released"] == 208
            assert not metrics["rejects"]
            for k in ("epoch", "starts", "events", "batches", "polls",
                      "service", "windows", "cursors", "flags", "fault",
                      "dropped", "tx"):
                assert row[k] == ref[k]
            assert [w for w in row["writes"] if 32 <= w[1] <= 161] == ref["writes"]
            actual = [a[:] for a in row["memory"] if a[0] != 1]
            if kind == "active":
                for access in actual:
                    if access[0] == 0 and not access[4] and access[3] >= 195:
                        access[3] += 32
                lane1 = [a for a in row["memory"] if a[0] == 1]
                assert len(lane1) == 128 and all(not a[4] for a in lane1)
                for i, f in enumerate(row["spi"]["frames"]):
                    assert f["last_rise"] == 8009 + 1208*i + phase
                    assert f["first_low"] == f["last_rise"] + 35
                    assert f["response_clocks"] == 35
                    block = lane1[4*i:4*i+4]
                    assert [a[3] for a in block] == [2, 223, 163+f["command"], 224]
                    assert f["last_rise"]+1 <= block[0][1] <= block[3][5] <= f["first_low"]+1
            if kind == "passive":
                assert [(a,w) for _,a,w in row["writes"] if 163 <= a <= 226] == [
                    (163+i, b) for i,b in enumerate(SPI_BYTES)]
            assert actual == ref["memory"]
            pending = {}
            counts = Counter()
            for owner, req, grant, *_ in row["memory"]:
                for t in range(req, grant+1):
                    pending.setdefault(t, set()).add(owner)
            for owners in pending.values():
                counts.update(combinations(sorted(owners), 2))
                if len(owners) == 3:
                    counts[0,1,3] += 1
            print(row["name"], counts, metrics["lanes"])
            manifest.append((p.as_posix(), sha256(p.read_bytes()).hexdigest()))
print(sha256("".join(f"{p} {h}\n" for p,h in sorted(manifest)).encode()).hexdigest())
```

For offline execution set the process-only `PYTHONPATH=tools;test_internal/chip`
in PowerShell and invoke `.venv/Scripts/python.exe` on the above
script. Logs, XMLs, ledger JSON and formal verification receipts
remain under `runs/` in the isolated worktree.

Source/evidence fingerprint at audit time:

| File | SHA-256 |
|---|---|
| test_internal/chip/latency_active.py | ef344bc51e00ddfe3fe5a873a3e728bd258c00c74618cf9b75b5b3cf4deb416e |
| test_internal/chip/latency_score.py | 4840643a7e7db62972bdc243f0e39e1cefc05ae5447ed43e563896893008af6f |
| test_internal/chip/test_latency_matrix.py | 14557cfdfdfa6538f1d4357b878d1bc775726c03655122777fc931f6f8c5f27a |
| programs/uart_rolling_capture.trw | 7a3baa415da61dbea899466099906943a58dcd4eda5cf020029cc7218398fbb5 |
| tools/host/rolling_core.py | 522c963fb9d55060983882e800c0084508238e76838381fe73908a47de31a47d |
| src/trw_chip.v | 414cac315616c595a4be38bb394db29b114bfaa1c15e49bb2dc8afd360be04f4 |
| src/trw_lane.v | 763d231dfc4b864c3d4d782d5c8854f776407a842a13fbe7fde23e7cec2a1eff |
| src/trw_host.v | 261074b56d70fb073ff4e3d9f289eeae7dde8c0e4f2190c4d17d37c8653f84eb |
| runs/hostactive/sim_chip/ledger.json (identical V4/active0-stock) | 827ef9ad8320dcc80f2b9faa8143fab17f886e8c4f457a8f83f8d44b01e77b65 |

The current-source formal receipts (`runs/proof/verified.json`) supply
separate rotation safety and reachability checks. Those proofs support
the rotating-slot service mechanism and its documented properties.
The independently recorded physical input and formal manifest mismatch
remains a qualification blocker outside the measured latency result.

### Continuation addendum

The subsequent I2 batch ran corrected active fixtures in Icarus for all
four phase offsets, stock and combined. All eight ledgers exactly match
the corresponding selected V4 Verilator ledgers. The aggregate manifest
contains 39 cross-simulator pairs (38 distinct cases). This independently
extends the phase-0 stock comparison documented above, while shared-only
and IRQ-only active phase comparisons remain Verilator-only.
