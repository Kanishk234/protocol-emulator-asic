# TRIPWIRE Phase 2 — three-lane optimization closeout

Published stock reference `2463c6b6a2ab7105b619ea59bf9ac22ba8997d3b`; Phase 1 experimental reference `c5926b241a12a2b9f9166fe78be4027dec169d9f`; frozen Phase 2 plan `f4a57024507871125d1ab83a5ae60f23cb058032`. All timing is modeled at 50 MHz, not silicon performance. No remote publication. This is an engineering evaluation, not production qualification.

## Decision

A (age eligibility) passes its diagnostic gate. B (compound status) passes its diagnostic performance gate. C (active/idle polling) **fails** its preregistered >=10% empty-poll efficiency objective on sustained p1: 22→20 (9.09%). In these workloads each observed adaptive idle gap was 120 cycles; none exercised the configured 480-cycle path, although synthetic cadence tests cover it. Fixed 480/960 alternatives reduced empty polls more in the exploratory sweep but are not retroactively selected as the preregistered winner. Leave C experimental.

A+B and A+B+C achieve the same measured p1 p99 of 482.76 µs; C reduces transactions 171→164 in that pair while not reducing p99. Retain A and B as independently promising opt-ins; do not promote any option to the default. The combined production gate fails (9.66% vs required 15%, five frozen expected-loss vetoes, late recovery regression, unresolved decoder/source/physical qualification).

## Corrected matched performance

P1 workload, 1,024 exact delivered ordered records. Feature bits A/B/C, with Phase 1 shared-release and IRQ retained for factorial control, 000.

| Mode | p99 µs | Max µs | Goodput B/s | Free ring words | SPI transactions | Metadata transactions | Empty polls |
|---|---:|---:|---:|---:|---:|---:|---:|
| Published stock | 534.36 | 541.82 | 194322 | 7 | 247 | 176 | N/A |
| 000 | 503.28 | 541.68 | 199909 | 9 | 227 | 178 | 22 |
| 100 | 503.28 | 541.68 | 201496 | 9 | 225 | 172 | 16 |
| 010 | 482.76 | 530.76 | 200681 | 12 | 167 | 118 | 51 |
| 001 | 503.28 | 541.68 | 199703 | 9 | 223 | 174 | 20 |
| 110 | 482.76 | 530.76 | 201284 | 12 | 171 | 114 | 38 |
| 111 | 482.76 | 530.76 | 201483 | 12 | 164 | 109 | 36 |

B measured 33.71% less metadata activity compared with 000. Original frozen p1 threshold remains ≤454.206 µs. 111 is 28.554 µs above threshold, not qualified.

| Workload | Previous control 000 p99 µs | 111 p99 µs | 111 max µs | 111 goodput B/s | 111 free words | 111 transactions |
|---|---:|---:|---:|---:|---:|---:|
| Sparse | 2428.22 | 141.88 | 141.88 | 20893 | 124 | 159 |
| Short | 693.10 | 151.42 | 151.42 | 82164 | 111 | 35 |
| Trickle | 1687.62 | 145.22 | 145.22 | 30731 | 122 | 108 |
| Long (2048) | 481.04 | 458.76 | 530.76 | 205340 | 12 | 334 |
| Early pause | 409.94 | 356.54 | 363.78 | 202799 | 47 | 184 |
| Late pause | 423.38 | 354.14 | 357.24 | 203033 | 44 | 182 |
| All four active/passive/UART phases | 532.08 | 521.16 | 530.76 | see CSV | 12 | 27 |

Versus published stock, 111 improves long 13.37%, early 14.80%, late 17.32%, sparse 94.16%, short 78.15%, all tested mixed phases 3.34%. Trickle is new with no original stock comparator; 000→111 is 91.4%. Despite late p99 improving, worst recovery increased from stock 2877 clocks (000 2477) to 5261 clocks; production recovery veto. Other workloads retain adequate goodput and ring headroom on clean supported arms. A-only sparse/short/trickle p99=154.70/177.74/158.02 µs, with sustained p99/max equal to 000 and better goodput. B-only p1 p99=482.76 µs, lower max and better headroom/goodput. C-only p1 p99 unchanged and transactions 227→223; no material p99 benefit. Fixed C exploratory p1 empty counts 22/20/15/12 for 000/f120/f480/f960, same p99. These are not qualified replacement policies.

## Workload and control integrity

The initial B opening consumed 785 clocks instead of 1058 before any offered traffic; a relative rotation phase changed by one cycle. The preregistered comparison required fixed stimulus origin. The earlier B ledgers remain in original folders. Eleven affected B rows were repeated in JARVIS-aligned-v1; the harness adds 273 falling-edge periods before offering data and before timing origin; timed service transactions are not padded. Measured opening total is thus 1058 for both arms. Independent audit verified lane0 grant mod4=1 on matched arms and identical epoch, starts, events, service, windows, pads, SPI data for all clean matched workloads. Published prior stock stimuli were also cross-checked. Overload events are expected to differ by outcome; never conceal loss.

91 selected Verilator measurements, including 86 PASS XML and five FAIL XML (frozen veto). All four prioritized factorial matrices complete (32 rows), 000/111 controls on other 15 workload classes (30 rows), fixed sweeps and controls (29). 90 lower-priority factorial combinations explicitly not run per prioritization in plan. The completed results include 19 cross-simulator matches (18 byte-identical and one differing only opening-alignment bookkeeping metadata, normalized exact). All selected clean runs retain ordered data accounting; verification remains bounded.

Frozen stress23 000/010/111 unexpectedly clean (208 exact); stress25 010/111 unexpectedly clean. Their original XML failures are retained as vetoes, not renamed as passes. stress25-000 rejected 31 and returned 48; stress35 and stress70 000/010/111 rejected 79, first reject index129, no returns, sticky fault. +22 all clean, but occupancy is stress characterization and does not establish production margin.

Independent newly tightened scorer requires any clean-designated row including stress22 to reject zero offers; all five frozen overload vetoes remain failed, with exact 31 rejects/48 returns expected in any rejecting stress23 acceptance evaluation. A deliberate real stress35 ledger relabeled as clean stress22 is vetoed. No results were adjusted to fit expectations.

## Verification scope

The prior independent Phase 2 review and this continuation checked A sequence-position observations and monotonic age, B ordered metadata reads plus direct fresh status (not an instantaneous multiword latch) and protected post-payload checks, and C nonblocking single-owner cadence. B is a new register alias and therefore RTL/spec changes require current-source/physical qualification. The preexisting host-compound formal receipt covers cutpoint 2-cycle SAT for 4/6 unit configurations; both native proofs succeeded, both deliberately wrong mutations produced counterexamples; hashes of the actual log/source receipts independently matched. These are limited proofs, not whole-chip signoff.

Earlier receipts: 80 targeted A tests; deliberate deadline-reset mutation failed; 28 targeted B tests and 220 broader targeted tests passed; original Verilator compatibility suite 12/12 including actual overflow after successor transfer passed. Decode independently with Sigrok on authorized Linux later: Windows Application Control blocked the decoder and WSL not installed. No system policy change or bypass attempted. Original 52 decoder-dependent failures and old source binding audit remain open; the branch is not fully digital/physical qualified.

## Reproduce

From the isolated checkout with its pinned existing project venv and CAD suite, use new label per run, never reuse an existing output directory. `phase2_batch.py` records source hashes and after the continuation change also checks before/after stability. `latency_phase2_manifest.py` re-scores selected ledgers, checks frozen XML decisions, compares matched stimuli and simulator evidence, records raw and source hashes, and writes CSV/JSON evidence. Existing historical receipts record the earlier scorer/harness bytes; replacement aligned runs record the corrected harness. Scorer-only gate tightening and strict malformed-response validation are independently tested and old valid frames remain rescorable. See final receipts below for precise scope.


## JARVIS continuation — final receipts

- 11/11 aligned replacement Verilator runs completed; one replacement aligned Icarus p1-010 completed. 19 matched simulator ledgers (18 exact bytes, one metadata-only difference) verified; both early/late aligned Icarus pairs exact. New final short-111 and sparse-111 runs in both simulators are exact byte matches to the corresponding earlier aligned ledgers; no new performance gain claimed from the strict-response fix.
- Codex's detached Icarus compatibility run completed 12/12, matching Verilator 12/12. A redundant duplicate 7-case Icarus compatibility run was stopped once the original complete XML was recovered; the partial run is not counted.
- Tightened status read validates raw response type and exact length only on explicit compound reads; maps structural faults to StreamFault while preserving transport OSError/TimeoutError semantics and legacy read behavior. Independent tests cover truncated, overlong and invalid-type input, post-payload malformed status veto and unchanged legacy reads.
- Final source: 183/183 focused host, model and independent scorer unit tests passed; `tools/gen/gen.py --check` and `git diff --check` passed. Fresh actual chip overflow-during-successor-read passed on both simulators against the tightened code. Fresh blind reviewer confirmed both fixes and no further candidate implementation blocker within documented assumptions. No new source RTL change after the matched alias build; verified hashes of both native 4/6-unit scoped SAT proofs and two negative variants.
- `LATENCY_PHASE2_EVIDENCE.json` pins selected raw logs, source provenance, qualified/frozen-veto XML, 19 cross-simulator comparisons, final exact-source representative replays, unit/compatibility/overflow receipts and proof hashes. `LATENCY_PHASE2_MEASUREMENTS.csv` records full per-run metrics. `latency_phase2_manifest.py` regenerates both. Prior successful traces ran on pre-strict-fix host code; all retain valid raw response lengths and were rescored with the final stricter oracle. We do not claim a fresh 91-row simulation of every exact final source byte.
- All prior raw ledgers and failed XMLs preserved; no hosted CI, push, machine changes, decoder bypass, or production/default promotion.

Next recommendation: keep A/B experimental opt-ins, leave C disabled by default; if further sustained work is desired, separately register a simpler fixed cadence or TC6-inspired status-bearing transaction design, not a post-hoc replacement of C. Address independent decoder coverage, current-source formal/physical receipt mismatch and late pause recovery before qualifying the combined path.
