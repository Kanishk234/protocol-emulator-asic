# Phase 4: verification and freeze

Phase 4 is **3/9 complete**. The combined RX/BITSYNC hardware remains
qualified on `fix/bs-flag-current`. The candidate has passing official GDS,
timing, and gate-level replay evidence. Freeze selection remains open.

The first eight functional matrix jobs were independently reviewed. Lane,
channel, full-pin and SRAM rotation account for 128 passing Icarus and
Verilator test executions. Another 52 jobs were queued at the last check.
The line result remains 987/990 (99.70%). The toggle review has 15 unresolved
full-pin and 1,367 chip directions. All lean component directions have been
accounted for. The wider protocol matrix remains open.
[Coverage review](../reports/PHASE4_FUNCTIONAL_COVERAGE.md)

Both full I2C transaction-history jobs hit the two-hour limit. The first
second-byte admission experiment reached its cover and passed the 32-clock
base case, but failed induction. The follow-up tracks SRAM scheduling
separately from TX admission and is queued. Existing bounded I2C evidence
and the accepted conditional UART and SPI proofs retain their recorded
scope. The L5b program-proof gate remains open.
[Proof map](../reports/PHASE4_PROOF_GATE_MAP.md)

The checkpoints below retain their historical source and date scope.

December12 proof milestone: [direct native cold first-controller integration](../reports/PHASE4_I2C_NATIVE_CONTROLLER.md)
48943045199 now independently accepts unbounded induction, both decoded ACK/NACK
covers, reset BMC and two actual design fault FAIL/VCD controls. Complete cold
two-byte read/STOP also passes450-clock fixed-schedule BMC with decoded whole
transaction. General reads/writes/warm/repeated/recovery/compiler scope remains
open; Phase4 stays3/9. No hardware or physical change.

December12: refreshed fixed-source coverage accounts for all host/lane/pad-owner
component zeros; full-pin138, lean48 and chip1446 directions remain unresolved.
[Fresh review](../reports/PHASE4_FIXED_DIRECTED_COVERAGE.md). Complete finite cold read/STOP witness48941623281
is independently decoded through fourteen SRAM returns and drained idle;
unbounded program proof remains open. No RTL/config/physical change.
Phase4 stays3/9; the older status paragraphs below retain source/date scope.

Current checked checkpoint (December 11): Phase 4 remains **3/9**. Combined
RX/BITSYNC hardware `7c75db9e` has passing official GDS/precheck/gl_test/viewer,
extracted timing, and independently reviewed exact-netlist protocols22/22 and
showcases28/28. Its100M refresh48866091242 is now independently accepted:
20×5M compared clocks, zero divergences. Fresh coverage48892549945 is also
independently reviewed:192/192 tests,987/990 lines (99.70%); toggle and wider
functional-matrix closure remain open. These are candidate results, not freeze.

The conditional cold first-byte/controller ACK-or-NACK composition is accepted
across five source-bound proof banks; its regenerating CI48928291464 passes.
Full I2C/L5b remains open, including later wire bytes, warm/write/recovery and
compiler comparison. Actual next cached reply->L0->TX work is implemented.
Run48907155515 exposed an overstrong pre-CALL assertion: the address slot may
still reserve O0 in state6 (pipeline0x88). The reset trace shows normal completion,
not an established RTL defect. Corrected only that assertion; native48928291481 and next-command48928291562 on6d2aff17 now pass
reset diagnostics, covers and controls. Induction still fails: invented O0/O1
reservations or f0 histories survive long pauses. Added asserted no-flag-writer/
no-O1 and completed-address-reservation history; fresh cloud checks required. No new physical/config change or GDS run is justified by this finding.

Research remains on `fix/rx-phase-reset-current`; main8d2a95c3 lacks both fixes.
The separately qualified `fix/bs-flag-current` keeps combined hardware and its
strict physical manifest. Research repo-audit still rejects its older physical
manifest as expected; that is not green final-revision CI. Preserve `tt`.

Earlier checkpoint notes below retain their original source/date scope.

Newest milestone: combined RX/BITSYNC hardware7c75db9e is physically qualified
on branch checkpointd14ee188. Official GDS, extracted timing and independently
reviewed22-protocol/28-showcase exact-netlist suites all pass; strict manifest
and repo_audit pass under unchanged policy. First-NACK solver tasks also pass,
but observation retention must be refreshed before independent acceptance.
Controller induction and full later I2C composition remain open.100M refresh
is queued, fresh coverage running. No new exit gate ticked (3/9); no freeze.
Older paragraphs below retain their date/source scope.


Current checkpoint: combined RX/BITSYNC source7c75db9e passes official GDS,
precheck, gate test and viewer (48824673378), plus read-only extracted timing
(48864969178): slow setup reserve+1.104056ns, fast hold+0.129576353315ns.
Exact-netlist protocol/showcase replays remain running. Final-source100M refresh
48866091242 is queued; fresh55-chip/five-component coverage refresh48868361169
is queued after correcting the launcher's SRAM timing flag. These are new
source-bound campaigns, not transfers of old counters or receipts.

Native I2C readiness48847991491 is independently accepted under its explicit
cold/read-only/grant/release premises. Controller ACK/NACK finite witnesses and
actual fault controls pass; unbounded induction remains open. Latest run
48867733247 checks the asserted reset-cleared f2 pending invariant, guarded by
an actual compiled-image no-writer check. No RTL or physical setting changed.
Phase4 remains3/9. All dated status paragraphs below are historical checkpoints;
[the handoff](../HANDOFF.md) identifies current runs and exact evidence scope.


December11 latest: [conditional native-L1 cold first-byte composition](../reports/PHASE4_I2C_COLD_INTERFACE.md)
and [native write/page-wrap component](../reports/PHASE4_I2C_WRITE_BYTE.md) now pass
independent review. Actual controller ACK/NACK/later data, warm/repeated/write
wire delivery/recovery and whole compiler agreement remain open. Both aggregate
flags remain false; Phase4 stays3/9. Combined-source GDS48824673378 is still
running; no physical pass inferred. Older run-status paragraphs below are history.


December11 update: **3/9 gates remain documented complete**. The RX-only
physical run failed setup; the combined RX+confirmed BITSYNC candidate is
now in official cloud hardening with unchanged settings. Native queued-read
and40-clock service-bound proofs pass independent review. The actual
wire/memory integration, writes/recovery and coverage gates remain open.
The wire-window proof48824481316 passes independent review; native
write/page-wrap research48826202694 is running in cloud. No new gate closes and no freeze date is established. The latest
[handoff](../HANDOFF.md) supersedes older run-status text below.



### Qualified-branch history preserved during consolidation

December12: refreshed fixed-source directed coverage completes host/lane/pad-owner
zero accounting; full138/lean48/chip1446 remain unresolved. Full matrix/program
proof gates remain open. No physical change or fourth Phase4 gate acceptance.

**In progress, December 10, 2026. Three of nine documented exit items are complete:** the CAN
scope decision (D-197), the 100-million-clock campaign, and conditional
reaction/isolation proofs (D-199/D-200). These retain their source scope;
final fixed RTL needs matching evidence. Official workflow jobs and physical
configuration remain unchanged.

The current candidate fixes the confirmed RX event/sample framing bug, with
288 passing native pin test-function results and scoped framing/producer proofs.
Cloud official GDS48714772345 is running. A separate maximum-run BITSYNC flag
bug, recovered from an older branch and reproduced on current sources, still
blocks freeze; its isolated fix passes native tests and component proof but
has not been adopted or physically qualified.

New I2C progress is an unbounded actual memory-lane cache-advance theorem,
with seven independently decoded SRAM returns and two fault controls. It does
not prove later wire/memory composition. Twelve fractional-clock cases pass
on current full/lean sources and both simulators; historical coverage counters
are preserved. Current-RX cloud artifacts also revalidate scoped SPI, default
conditional UART and reaction/isolation. The overall formal workflow is red
on stale cold-I2C prerequisite receipts; their complete local refresh now passes
and awaits a fresh published CI run.
Read [the current handoff](../HANDOFF.md) for source bindings and active jobs.

## Goal

Close verification on the existing core, then freeze a revision with passing
CI and official physical qualification. No acceptance gate is removed to save
time. Optional Hardcaml is explicitly deferred by D-201.

## What passed

| Area | Evidence and scope |
|---|---|
| Long lockstep | Twenty distinct seeded five-million-clock RTL/model workloads, zero divergences; run 47367321046 and locally revalidated XML/logs |
| Source-line coverage | 984/987, 99.70%, across 192 passing chip/component tests; all three remaining lines retained and explained |
| Functional groups | Lane fields/scheduler, channel pressure, full pin-unit bins and all eight native SRAM requester combinations meet their targets |
| Reaction/isolation | Native bounded/unbounded proofs, real covers and expected counterexamples; accepted formal run 47422478258 |
| Default UART L5b subproperty | Conditional receive-only no-overrun proof plus a source-bound 256-frame full-chip wire witness and independent decoding; host-drain premise is explicit |
| Additional firmware | SPI modes 0–3 with 8/16-bit words and UART 8E1 pass model, both RTL simulators and the exact qualified official netlist |

The [firmware matrix](../reports/PHASE4_FIRMWARE_MATRIX.md) lists tested settings,
resource use and limits. It adds no RTL and makes no sustainable 1 Mbaud host
throughput claim. The original firmware remains available. The legacy UART RX
endpoint and default-image checks are tracked separately. I2C controller timing
now has sampled Standard/Fast checks, including queued STOP/START and long
stretching; the final corrected firmware also passes 35/35 on the qualified netlist.

[Native composition proofs](../reports/PHASE4_PROTOCOL_COMPOSITION.md) now connect
one/two-byte SPI lane output to its transmitter and the I2C START/multicast
guard prefix for arbitrary event gaps. A separate native memory-lane lemma proves immediate delimiter handling
despite routine activity or output backpressure. These are scoped prerequisites,
not complete arbitrary-transaction SPI/I2C proofs.

The [repeated SPI check](../reports/PHASE4_SPI_TRANSACTIONS.md) extends the default
image to arbitrarily many complete bytes, real RX contention and native CS/owner
gating. It retains explicit host-drain/setup/interbyte premises and a real fast-CS
abort overrun counterexample. It is not an unrestricted abort/recovery theorem.

## What remains

The wider [protocol matrix audit](../reports/PHASE4_PROTOCOL_MATRIX_AUDIT.md)
now links a separate write-side arbitration prototype with passing model and
both RTL simulators and the exact qualified netlist. Wider matrix review remains
open.
Finish that coverage and the remaining toggle-gap review. Exported chip toggle
counts include merged hierarchy groups; they are not per-instance closure.
Host and pad-owner baseline zeros now have a complete scoped review: each is
observed in directed tests or has a checked explanation. The host suite passes
2/2 on both simulators. Chip, full/lean pin-unit and lane review remain open;
see the [component follow-up](../reports/PHASE4_COMPONENT_COVERAGE_REVIEW.md).
The [lean review](../reports/PHASE4_LEAN_CONSTANT_REVIEW.md) now explains 695
explicit constant directions, retaining 700 unresolved lean zeros and every
original counter. It adds no new simulation or whole-chip coverage claim.

Complete the SPI/I2C target proof composition. Native CTRL-only memory and
guard-prefix lemmas now compose without relying on the earlier monolithic
experiment. A nine-clock ACK command-window proof covers the conservative
delivery budget with unchanged setup/hold gates. A receive-only native wire lemma
now proves the three-clock publication number and 8/1 framing. Connecting its
selection and drain premises to actual delivery remains open. Native single-bit
ACK TX/RX interaction now passes unbounded induction with supplied commands;
read-data transmission and subsequent transaction/memory behavior remain open.
The separate 8E1 image is not covered by the
accepted default 8N1 UART theorem. The combined L5b and coverage exit items
remain open until their complete stated scopes pass.

Then choose the freeze commit, require all applicable CI plus official GDS and
Basys 3 on it, record the final physical results, and publish the freeze tag,
release artifacts and viewer. New verification CI must pass after publication;
all seven push workflows and nightly pass at d1bfc16. The local December 6
proof/review additions remain unpublished. Further additions need fresh CI.

**Takeaway:** substantial verification and firmware coverage now pass on the
same qualified hardware; the remaining program-proof and coverage obligations
are explicit, and Phase 4 is still open.

The [current handoff](../HANDOFF.md) records the local runs, source-bound evidence
and the next collaborator's starting point.

## December 6 evidence checkpoint

The restored original raw coverage hashes match. The lane review explains 5 of
677 baseline zeros (672 unresolved); the full-pin review explains 36 of 1,473
(1,437 unresolved). These preserve every counter and add no exercised hits.
The [EVENT projection lemma](../reports/PHASE4_I2C_EVENT_PROJECTION.md) proves
that the exact L0 program ignores EVENT timestamp bits while preserving polarity
and payloads. Its native safety/covers/fault controls pass. The larger raw-wire
first-address integration still times out and is not accepted; later ACK/read/
memory/recovery and the combined L5b gate remain open. The matrix review also
retains missing fast arbitration and native SPI-flash maximum-rate evidence.

The subsequent [configuration tests](../reports/PHASE4_CONFIG_COVERAGE.md)
pass on both simulators. They exercise previously-zero native counters without
changing original totals: 871 full, 237 lean, and 462 separate chip-group
observations. Combined source review leaves 566 full/463 lean unresolved;
chip and lane reviews remain open. New native guard-completion and pause-aware
driver-monitor lemmas pass with covers and actual fault controls. First-address
integration has no accepted safety result, and these additions close no whole
gate. Local CI additions still need publication and remote validation.

The later [first-address proof](../reports/PHASE4_I2C_FIRST_ADDRESS.md) now
passes unbounded k-induction, all three covers and three actual semantic fault
controls. It connects raw START/address reception to first ACK-command
availability through native producer release, compiled L0, fabric and guard.
It supersedes the unaccepted-draft status above. Native ACK transmission,
subsequent memory/read behavior and recovery remain open; 436 helper/model
tests pass and Phase 4 is still 3/9.

The next checkpoint adds an unbounded cold-L1 cached-reply lemma and three
independently decoded finite native ACK wire traces. These advance I2C evidence
without claiming symbolic ACK or later-transaction closure. A native lean-state
invariant explains 94 retained zero directions, and checked 16-bit RX on both
simulators adds 60 full/66 lean observations beyond configuration runs. Current
unresolved totals after the later checked pad-input union (another 32 full/34
lean observations) are 454 full and 249 lean, with original counters retained.
499 helper/model tests pass. Chip/lane/matrix review, complete I2C composition
and freeze/publication remain open; Phase 4 stays 3/9.

The chip aggregate review now explains 94 exact lean-specialization group
records once, leaving 3,244 of its still-zero records unreviewed. It infers no
per-instance exercised coverage. Final helper/model regression is 575 passing
tests. The complete proof and coverage gates remain open.

The next checkpoint proves native first-ACK command consumption/release and
queued cold-read DATA70FF admission, including covers and actual fault controls.
Direct checked traffic adds 20 full/20 lean RX override directions, 334 lane
directions and 553 chip-group directions: current unresolved totals are
454 full, 249 lean, 338 lane and 2,691 chip-group records. The latest helper/model
regression passes 575 tests. Whole I2C/coverage/freeze gates remain open.

The first wire-ACK prefix now also passes unbounded induction, all three
independently decoded covers and actual suppressed-ACK/own-ACK-publication/
corrupted-forward controls. It connects real RX/L0/fabric/guard/U0 TX with the
proved cold-L1 boundary through ACK setup, hold and release, including initial
read-command queueing. This closes the previously stuck conditional first-ACK
composition, with static/timing/direct-feedback limits explicit. It does not
prove read-byte completion, later SRAM/repeated transactions or recovery, so
L5b and Phase 4 remain open. No solver remains running at this checkpoint.

A subsequent exact chip lean-mask/parameter review explains 695 still-zero
aggregate directions as source constants, leaving 1,996 unreviewed. No raw
counter changes or new exercised/per-instance credit. All 593 helper/model
tests pass. First-read-byte continuation remains a separate unaccepted diagnostic;
its wire-high oracle uses open-drain release rather than internal drive-high.

December 7 continuation: the conditional [cold first read-byte theorem](../reports/PHASE4_I2C_FIRST_READ_BYTE.md)
passes unbounded safety, decoded read/write/nonmatch covers and actual fault
controls through initial FF-byte tail release. It retains the cold-L1 reduction
and direct guard; controller ACK/NACK, later SRAM/queued/warm/repeated/recovery
and full owner-mux composition remain open. No complete I2C/L5b claim follows.
The [all-port tap campaign](../reports/PHASE4_CHIP_TAP_SATURATION.md) passes both native simulators and adds 550 exact
chip observations. Current chip union: 1,565 observed, 695 source explanations,
94 proof explanations, 1,446 unreviewed of 3,800 original zeros. No source/proof
explanation is counted as an exercised direction. Phase 4 remains 3/9.

The subsequent [native pad-owner extension](../reports/PHASE4_I2C_READ_PAD_OWNERS.md)
passes unbounded safety (46.519 s), complete read cover (89.261 s, step 204) and
actual stolen-owner FAIL/VCD (20.478 s). Independent decoding checks the FF byte
and actual owner/level/OE/feedback samples. This closes the direct-feedback mux
gap for that cold prefix only; controller responses, later data/memory/queued/
warm/repeated/recovery obligations and whole I2C/L5b remain open.

December 7 lane closure: the [exact native lane baseline review](../reports/PHASE4_LANE_SLOT_COVERAGE.md)
now exercises 672 of its 677 original zero directions, retains five checked
source/fixture explanations and leaves zero unresolved. Both simulators pass
all-slot fields/conditions, wide native SRAM routines, urgent preemption,
GETK/LDIH, busy-CALL and reset checks. These component observations do not
transfer to chip wildcard groups. Full/lean/chip and protocol-matrix review
remain open; Phase 4 remains 3/9.

The subsequent [wide timed SHIFT prefix/restart campaign](../reports/PHASE4_LONG_PERIOD_COVERAGE.md)
passes all sixteen native cases, adding four full and 78 lean directions. The
exact full/lean/chip unresolved totals are now 346/171/1,446; lane baseline review
is complete. Original counters and separate source/proof explanations remain.
Finite prefixes/restarts are not a complete long-duration waveform theorem.

[Finite actual-L1 cold-read evidence](../reports/PHASE4_I2C_NATIVE_READ_WITNESS.md) now
independently decodes the full FF byte, real owner routing and exact native SRAM
returns through advance_read completion (pointer 1/cache FF/M_WAIT). This uses
actual compiled L1, but is a fixed finite witness, not unbounded native-L1
acceptance or later/controller/recovery composition. L5b remains open.

[Wide native BITSYNC frames](../reports/PHASE4_BS_WIDE_COVERAGE.md) pass sixteen
native cases and add 118 full-unit observations. Full now has 1,209 exercised
original zeros, 36 source explanations and 228 unresolved. Frames complete up
to 2,047 bits with exact DATA/verdict/clocks; this is general primitive coverage,
not expanded CAN or a whole functional/matrix gate claim.
