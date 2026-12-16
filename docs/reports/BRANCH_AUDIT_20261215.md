# December 15 branch audit and verification checklist

Snapshot for `tripwire-aditya` at `0657108`; see the [development status](../BRANCH_STATUS.md) for the short roadmap.

## Push and scope

Confirmed [`0657108`](https://github.com/Kanishk234/protocol-emulator-asic/commit/0657108739ddb26fe82b0d3f43cb4f6973b1e335) on `tripwire-aditya`: exactly two commits over `51b77d3`, adding the bounded UART test, two reports and the worklog. No RTL, default configuration or Actions definition changed. The [hosted run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49726969187) passed on Icarus and Verilator. It runs the existing current-digital matrix, not the new opt-in bounded UART test. That test passed independently on both native simulators. The audit did not merge or change source. This report records a dated comparison, not a continuously updated branch list.

## What to bring over first

1. **Reproduce the BITSYNC flag/stuffing issue on our exact branch.** [`fb57d783`](https://github.com/Kanishk234/protocol-emulator-asic/commit/fb57d7835bc378d3525916524442de9ea82a9c47) changes one expression so a pending frame flag or abort resolves before ordinary bit stuffing. Our branch does not contain it. It is separate from the older pre-fix status-drop case. The same correction is already on the older [SRAM closure branch](https://github.com/Kanishk234/protocol-emulator-asic/commit/1fcedc3fef2edd32a067913853e3d69e0892e23f). Isolate the hunk with the [branch's six directed tests and scoped formal harness](https://github.com/Kanishk234/protocol-emulator-asic/commit/ae3014241bd3173385c66dbe7c604207a11c3d6f). Require the expected fail on our branch and pass with the candidate in both simulators and a reviewed proof. The [older routed result](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48824673378) binds different RTL and does not qualify this branch.
2. **Import evidence and tests, not old branch history.** [P7 cross-width checks](https://github.com/Kanishk234/protocol-emulator-asic/commit/ceee1ae332291f8c601919ffe86f0f993faac79c) complement our P7 correction, which is already the same hunk. [SRAM rotation/retry fixture](https://github.com/Kanishk234/protocol-emulator-asic/commit/f0ffc04f61d49aac32c595333e19d6f4415f1f02), [SPI rate test](https://github.com/Kanishk234/protocol-emulator-asic/blob/c1b30606f444fbf0af3c3b998c89ba01331bbdcc/test_internal/chip/test_spi_rate_boundary.py) and [BITSYNC reset/refusal cases](https://github.com/Kanishk234/protocol-emulator-asic/blob/c1b30606f444fbf0af3c3b998c89ba01331bbdcc/test_internal/pin/test_bs_status_queue.py) are useful coverage additions, not new queues or faster SRAM hardware. The older short SPI test passed at 781.25 kHz under its fixture; it is not a maximum SCK or proof that the extended 12-byte test ran. The RX branch's [finite cold two-byte I²C read through STOP](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48943045308) and [conditional controller induction](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49152664604) are useful methods to rerun with current source; neither certifies unconstrained warm traffic, general writes, or full transaction induction.
3. **Save physical work for when we pick a candidate.** The [isolated SRAM wire repair](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47979665871) is useful if the same SRAM output is slow on a fresh route; its source-bound pilot shortened the routed detour. The [combined historical trial](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47986426763) also finished its trial successfully, but is not official signoff of the published branch. The older pad and PDForge branches contain useful methods and failure history. WARP is a distinct architecture: borrow benchmark design, not its logic.

## Every remote branch

Snapshot at `0657108`: 25 heads, of which 20 have a tip commit in the previous 30 days (including our branch and the recently retained archive). GitHub showed no open PRs. Ahead/behind counts compare ancestry to `tripwire-aditya`, not maturity or number of new features; a commit can be a report, an experiment, or the same functional change in different history.

| Branch at exact tip | Tip date | Relative to our branch | Assessment |
| --- | --- | --- | --- |
| [`tripwire-aditya`](https://github.com/Kanishk234/protocol-emulator-asic/tree/0657108739ddb26fe82b0d3f43cb4f6973b1e335) | 2026-12-15 | 0 ahead / 0 behind | Current development baseline; includes published P1–P7 work and new correctness test/docs. |
| [`fix/bs-flag-current`](https://github.com/Kanishk234/protocol-emulator-asic/tree/c1b30606f444fbf0af3c3b998c89ba01331bbdcc) | 2026-12-13 | 283 ahead / 14 behind | Priority candidate: BITSYNC flag/stuffing guard and scoped tests. P7 duplicate. SRAM rotation, coverage and SPI-rate work are verification, not faster hardware. |
| [`fix/rx-phase-reset-current`](https://github.com/Kanishk234/protocol-emulator-asic/tree/1553d1f54b8b03616c102be75ff6964918f0f8b9) | 2026-12-12 | 120 ahead / 14 behind | P7 source fix already present. Reuse cross-width RX tests and source-bound I²C controller/read→STOP methods, not proof status. |
| [`main`](https://github.com/Kanishk234/protocol-emulator-asic/tree/8d2a95c3ae624690077c06562ee2ba42d78a7b0b) | 2026-12-10 | 0 ahead / 14 behind | Exact ancestor, no main-only commits to import. Do not confuse older qualified artifacts with current branch. |
| [`fix/bs-sram-closure`](https://github.com/Kanishk234/protocol-emulator-asic/tree/f4d7aba31e24595519e9a364fcf554b47f7b4309) | 2026-12-07 | 34 ahead / 35 behind | Same BITSYNC guard and P7 on an older source, plus SRAM output-wire repair experiment. Physical pilot evidence only for pinned inputs. |
| [`fix/rx-event-phase-reset`](https://github.com/Kanishk234/protocol-emulator-asic/tree/4e49ce4c1a180aed19b08ae3821b48905dabd68c) | 2026-12-07 | 27 ahead / 35 behind | Older P7 branch, correspondence/regression and SRAM detour investigation. Do not merge duplicate fix. |
| [`tripwire/d195-merged-pad-official`](https://github.com/Kanishk234/protocol-emulator-asic/tree/2d9bf032cff01ea548a439ccdefbf19e9a56c6cd) | 2026-12-03 | 14 ahead / 213 behind | Merged pad-output experiment; mechanism already instantiated on our branch, D-193 host and pin-configuration files match this tip. Keep old physical receipts. |
| [`tripwire/d193-active-gating-official`](https://github.com/Kanishk234/protocol-emulator-asic/tree/c11d369a829f7365d10e91fba1d22ef8e3ad440f) | 2026-11-29 | 7 ahead / 213 behind | Earlier BITSYNC sync-activity gating and host-guard ladder. Current top already enables activity gating; historical extracted setup issue. |
| [`autonomous-pd`](https://github.com/Kanishk234/protocol-emulator-asic/tree/9142e1f9d33789087372448c073c3aaa6fc572df) | 2026-11-29 | 16 ahead / 139 behind | PDForge native physical workflow, isolation, manifests, recovery experiments. No branch-side production RTL changes. |
| [`tripwire/d193-fractional-host-official`](https://github.com/Kanishk234/protocol-emulator-asic/tree/456ae2ff740a810143fcb773b52155071648dae2) | 2026-11-29 | 6 ahead / 213 behind | Shared-resource host write guard/test stage. Behavior is present in the newer line; retain original controls as historical reference. |
| [`tripwire/d192-fractional-rx-official`](https://github.com/Kanishk234/protocol-emulator-asic/tree/2d38880cbc8a0374e79d4b01f77f84d93a7e293f) | 2026-11-29 | 4 ahead / 213 behind | Earlier fractional RX timer-cone route experiment; compare only for a current matched timer bottleneck. |
| [`pdforge/se0-case-decoder-a255`](https://github.com/Kanishk234/protocol-emulator-asic/tree/38a255eb436ce4c8cad82c3ce724532c070e759c) | 2026-11-29 | 13 ahead / 139 behind | Paired archived route candidate/baseline plus a test input replacement. Not production SE0 RTL adoption. |
| [`efpga`](https://github.com/Kanishk234/protocol-emulator-asic/tree/bc1c33a79fd09928ed9aade52d08c728ad0fca0b) | 2026-11-28 | No common Git ancestor | WARP, a separate LUT-based programmable architecture with no Git merge base. Comparative held-out tests and timing lessons only. |
| [`tripwire/d192-a-index-official`](https://github.com/Kanishk234/protocol-emulator-asic/tree/250589c3d729973e68518b59b8dda821175acf83) | 2026-11-28 | 3 ahead / 213 behind | Historical A-pad feedback indexing step; route evidence, not a missing user-visible feature. |
| [`tripwire/d192-se0-official`](https://github.com/Kanishk234/protocol-emulator-asic/tree/bd023fc8b12024238193f3baae18bc97beb0da0d) | 2026-11-26 | 2 ahead / 213 behind | Historical SE0 qualifier step; do not adopt without matched source proof and route evidence. |
| [`tripwire/d192-period-root`](https://github.com/Kanishk234/protocol-emulator-asic/tree/9d9d1e13733dfa7b8a028985f3fe0c305c29e73b) | 2026-11-26 | 1 ahead / 213 behind | Historical fractional PERIOD clock-launch trial; archive for targeted setup/fanout work. |
| [`tripwire/d192-b-edge`](https://github.com/Kanishk234/protocol-emulator-asic/tree/ad30aadb46d7bf172f5e6ca1ee8277386b1180d3) | 2026-11-20 | 1 ahead / 235 behind | Shared B-edge trial; pre-route screen passed but older extracted setup failed. Keep as cautionary timing evidence. |
| [`tripwire/d192-status-merge`](https://github.com/Kanishk234/protocol-emulator-asic/tree/76d8c829a30bf63362fcfb870168c9113de09d7f) | 2026-11-19 | 1 ahead / 258 behind | Original status-intent prototype and extracted timing failure. Distinct from the newer pending-flag/stuffing correctness fix. |
| [`tripwire/closure-8x4`](https://github.com/Kanishk234/protocol-emulator-asic/tree/a757f73d0dd3b632375c4d4ea1de9e4b54f599da) | 2026-11-18 | 89 ahead / 454 behind | Historical floorplan/selector recovery, qualification tools and SRAM provenance package; no branch-side RTL hunk. |
| [`archive/phase2-experiments-20261118`](https://github.com/Kanishk234/protocol-emulator-asic/tree/9b440582c489b228f8306a137f3a722bdfa8ed2a) | 2026-11-18 | 0 ahead / 313 behind | Exact ancestor; archival repro, no branch-only commits. |
| [`anish_branch`](https://github.com/Kanishk234/protocol-emulator-asic/tree/319d7d33d929e377763c1df12bd637a36869b321) | 2026-10-04 | No common Git ancestor | Older WARP/FABulous investigation, no Git merge base with TRIPWIRE. |
| [`spike/r4-floorplan`](https://github.com/Kanishk234/protocol-emulator-asic/tree/3393eea9a58c5cad9077cc360a8515d0e5ec8284) | 2026-09-30 | 20 ahead / 1745 behind | Older size/floorplan experiment; use as context, not source to merge. |
| [`efpga_Anish`](https://github.com/Kanishk234/protocol-emulator-asic/tree/f478ee097f422613ad0fb8a931e6a9ae33757a18) | 2026-09-29 | No common Git ancestor | Older WARP/FABulous integration line, no Git merge base with TRIPWIRE. |
| [`spike/r2-latch`](https://github.com/Kanishk234/protocol-emulator-asic/tree/c4ef05949b7970a4290d51638496e068e6e39a96) | 2026-09-24 | 5 ahead / 1803 behind | Older 4×2 latch/register-file implementation exploration. |
| [`spike/r3-sram`](https://github.com/Kanishk234/protocol-emulator-asic/tree/09e86974e5d0a6f4e71f82250ca662e85351919a) | 2026-09-24 | 1 ahead / 1806 behind | Older SRAM macro smoke project; useful for provenance, not current integration. |

## Original verification issues and sub-issues

The numbering below is from the original December 15 digital baseline report, not the later P1–P7 data-loss labels. The original [verification-kit handoff](../../test_internal/verification_kit/README.md) and [digital gap notes](../../test_internal/verification_kit/DIGITAL_GAPS.md) describe the pinned baseline and scoped cases. None estimates a field drop rate.

### 1. Mixed UART/SPI and a stalled host

- [x] Bounded UART mitigation published: 128-word SRAM rolling capture, memory commit before publication, explicit host release and an overrun fault. The legacy held-output fixture delivered 2/6 UART words with overrun while the SPI byte arrived.
- [x] New matched baseline checks published: the existing 48-word host setting returned 208/208 and 1,024/1,024 under the declared setup in both simulators, with 121/128 peak occupancy. It still detects overload. The fixed-64 control at the matched pause rejects 15 frames; the deliberately longer pause rejects 79 before host service. No hardware change in this handoff.
- [ ] Measure general sustained throughput, host stall/jitter margin, latency tails, occupancy and drop/recovery cost under multiple phases/rates, sparse traffic, mixed active protocols and beyond a single capture arm. Passive SPI did not shift the measured loss boundary in the matched fixture; this does not establish fairness, SPI response behavior or no loss for arbitrary host stalls. New checks are opt-in, not the automatic branch roster.

### 2. Fabric admission, reader behavior, and compiler visibility

- [x] P2: selected-unit extra registered slot absorbs the tested same-edge UART collision; host-controlled input can use the ready-aware retry helper. Both are bounded. The stock one-entry release timing is deliberately not rewritten.
- [x] P3: required-reader declaration prevents accidentally using a best-effort tap; tested required delivery is unaffected by a stalled debug observer. Tap misses remain intentional and counted.
- [ ] Production choice: P2 remains off by default. Simultaneous P2/U1 and P6/U0 elaboration passed sequential protocol tests, not simultaneous traffic with the actual shipped firmware; the current rolling UART uses U0.
- [ ] The original fixture's 10/12 accepted offers, 19/20 delivered accepted obligations and 2↔8-clock latency were configuration-dependent. The compiler still does not generally certify sustained admission, per-reader loss and end-to-end service. Add rate/schedule warnings and measured fairness only with a defined contract.

### 3. UART edge-sensitive service

- [x] Original bound reproduced: 1 Mbaud at 499 clocks preserves four bytes; at 500 clocks the old word survives, incoming word is rejected, overrun set wins clear, later traffic recovers.
- [x] Bounded mitigations now exist (P1 host/SRAM path and P2 selected-unit staging). Neither is an unconditional fix for every timing, UART mode or unbounded stream.
- [ ] Validate the intended firmware map and current configuration at the actual clock/traffic rates and confirm a conservative headroom target. Keep the overload test and drop counters; do not treat them as test bugs.

### 4. SRAM contention, read lookahead and completion

- [x] Scoped external-port and reset/readback checks exist; the P5 omitted-store mutation proved a “done” pulse alone can lie, while independent SRAM readback catches it. P5 is a negative test, not a normal-operation defect.
- [ ] Under the original sweep, eligible request→grant was 0–3 clocks and request→return was 2–5. Under the measured 4- and 5-word host read bursts, SRAM performed 6 and 7 reads (two lookaheads). Neither contention nor this extra work was redesigned today.
- [ ] Sweep payload length, aborted reads, competing lanes and traffic phases. Quantify saturated bandwidth, lane fairness and useful vs speculative requests before changing SRAM arbitration or prefetch. The side branch rotation/retry work adds test coverage, not a faster implementation.

### 5. Priority and scheduling latency

- [x] Directed fixture observed urgent contention moving one visible event from clock 18 to 19 while busy cleared at 23 in both cases. It is a useful baseline, not an inherent violation of priority.
- [ ] Measure worst-case and tail service/latency by lane under realistic contention with documented traffic assumptions. No scheduler change or broad fairness result was published today.

### 6. Route, timing, area and power

- [x] Historical physical results exist for named revisions. The original diagnostic route had 0.000 ns worst setup slack at 20 ns on nominal RC across three PVT views, and positive hold of about +0.160/+0.368/+0.754 ns. That is not positive setup headroom, current Fmax or a physical pass for the modified branch.
- [ ] Measure timing margin, area/utilization and congestion on the eventual selected source, not historical 1.225 mm² as if it were a fresh result. Distinguish RC extremes, timing-checked SDF and whole-chip equivalence from functional gate replays and their assumptions. None is needed to begin the digital benchmark.
- [ ] Active-SRAM power and total energy per delivered byte remain unqualified; the report's scoped SPI/host estimate held SRAM inactive and is not a chip-wide or silicon power number. No measured hardware reliability was claimed.

### Later findings and verification gaps

- [x] **P4** reset/abort discard is intentional; recovery passes. Retention or replay across reset would be a new requirement.
- [x] **P6** stale I²C ACK/reply: tested guarded firmware and an opt-in one-unit fence exist. Production fence is off. Decide the intended firmware/unit mapping before promotion; P2 and P6 cannot both operate on the same unit. Watch unsupported custom/late-reply behavior.
- [x] **P7** concurrent reset/sample RX framing fix is published. Alternate branch adds coverage, not another missing fix.
- [ ] **Separate BITSYNC flag priority** discovered in this branch audit: reproduce and independently review the one-line candidate at the exact current source before performance work. The older pre-fix status-loss issue is not being relabeled as current.
- [ ] **SPI boundary:** one-clock select/deselect outside the complete-byte timing envelope can overrun; the timing-plan screen is not wire enforcement or a universal recovery guarantee. Expand only if that input behavior must be supported.
- [ ] **Verification depth:** full dynamic/latest-source/top-level functional and structural coverage, full current 100M lockstep, and native Windows package qualification remain distinct from the usable digital suite. Current 100M stopped before completion; historical pins and recovered branches have successful runs that are not transferable to our modified RTL. A slow Icarus monolithic timeout was a tooling verdict; segmented historical roster passed. Alternate timed Verilator pin profile was scoped 3/3, not a blanket simulator compatibility claim. Broader formal and physical source guards still need regenerated evidence before any signoff, not re-stamped hashes.
- **USB:** the original report’s subproblems are enumerated here; it did not report a USB defect. [Current project claims](https://github.com/Kanishk234/protocol-emulator-asic/blob/0657108739ddb26fe82b0d3f43cb4f6973b1e335/docs/CLAIMS.md#L10) explicitly do not claim USB/Ethernet support.

**Next engineering action:** reproduce the BITSYNC flag/stuffing issue and port only the named hunk and tests if verified. Then baseline UART host service plus SRAM traffic and scheduler tails on the same workload. No branch-wide merge or physical/default promotion.
