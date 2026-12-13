# Phase 4 freeze readiness

## Latest checkpoint

Phase 4 remains **3/9**. Both all-history Z3 jobs reached their two-hour
limit. The native I2C second-byte admission follow-up is queued after the
initial experiment passed its cover and base case but failed induction.
The revised check separates SRAM rotation from TX command admission.
[Proof status and receipts](PHASE4_PROOF_GATE_MAP.md)

Eight functional matrix jobs have independently reviewed artifacts.
The 128 passing executions exercise lane, channel, full-pin and SRAM
rotation bins across two simulators. The other 52 jobs were queued at the
latest check. Full-pin toggle review has 15 unresolved BITSYNC status
directions, and chip review has 1,367 unresolved directions. The wider
protocol matrix, L5b and freeze selection remain open.
[Coverage review](PHASE4_FUNCTIONAL_COVERAGE.md)

## Previously accepted evidence

December13 proof update: actual qualified-source native cold controller
run49152664604 now has independent acceptance for unbounded induction, decoded
ACK/NACK consumption endpoints, reset diagnostic and two native fault
controls; see [source-bound receipt](phase4_i2c_native_controller_acceptance_49152664604.json).
Fresh actual-L1 next-command run49152676952 is also independently accepted for
the next cached FF through native L0/fabric to TX command70FF; see its
[source-bound receipt](phase4_i2c_next_read_command_acceptance_49152676952.json).
The same qualified source also has an independently accepted finite two-byte
cold-read/ACK/NACK/STOP package with fourteen SRAM returns, a 450-clock reset
BMC and four actual controls; its unbounded induction timed out at1800s.
See [the finite receipt](phase4_i2c_read_transaction_finite_49151975576.json)
and [the timeout review](phase4_i2c_second_read_timeout_49151975576.json).
The all-byte warm readback now has independent fixed-schedule1500-frame BMC
acceptance, completing by1490 for all65536 pointer/data pairs under an
internal8/8-clock schedule ([receipt](phase4_warm_abc_bounded_accept_49141224975.json)).
The corrected warm wrong-readback control still lacks an actual replayed
FAIL/VCD; its runner shut down at frame1081. A second cold wrong-store witness
replay is independently accepted ([receipt](phase4_abc_recovery_accept_49147318988.json)).
These bounded/control results do not close unbounded I2C or full L5b; Phase4
remains3/9.

December13: carrier PDR plus independent cloud acceptance49147319059 passed.
Its exact raw-counter review explains two full-pin directions (17->15), with no
new hits or chip transfer; chip remains1367. See [carrier bound evidence]
(PHASE4_CARRIER_BOUND.md). The all-byte warm I2C positive49141224975 now has
accepted bounded BMC evidence; the corrected warm fault replay49148399984
ended at runner shutdown without a VCD. The duplicate cold wrong-store
replay49147318988 is independently accepted. Current proof and coverage
campaigns remain open; the old combined baseline is stale for five changed
inputs. Phase4 remains3/9; no RTL, physical or FPGA change.

December12 proof milestone: [direct native cold first-controller integration](PHASE4_I2C_NATIVE_CONTROLLER.md)
48943045199 now independently accepts unbounded induction, both decoded ACK/NACK
covers, reset BMC and two actual design fault FAIL/VCD controls. Complete cold
two-byte read/STOP also passes450-clock fixed-schedule BMC with decoded whole
transaction. General reads/writes/warm/repeated/recovery/compiler scope remains
open; Phase4 stays3/9. No hardware or physical change.

December12: refreshed fixed-source coverage accounts for all host/lane/pad-owner
component zeros; full-pin138, lean48 and chip1446 directions remain unresolved.
[Fresh review](PHASE4_FIXED_DIRECTED_COVERAGE.md). Complete finite cold read/STOP witness48941623281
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

Latest physical checkpoint: all22 protocols and28 showcases independently
accepted on exact7c75db9e netlist. Combined-fix branchd14ee188 now passes strict
physical qualification and repo_audit using official48824673378/timing48864969178/
protocol48864973874/showcase48864979614. This is candidate qualification, not
freeze selection.100M refresh queued, fresh coverage running. First-NACK solver
run passes but independent review needs retained native observations; fresh
48871812591 queued. Controller48871205442 queued. Phase4 remains3/9.
Older run-status paragraphs below are historical checkpoints.


Newest exact-netlist update: protocol48864973874 independently accepted22/22
from all four raw XML/receipt shards; exact official7c75db9e/netlist/model identity
matches. Showcase48864979614 remains open (only personalities shard running).
Strict manifest not advanced. Controller48869010860 and native first-NACK
48869622598 are queued; full I2C/L5b remains open.


Newest update: extracted timing audit48864969178 PASS on7c75db9e, functional
slow reserve+1.104056ns, fast hold+0.129576353315ns; report/input hashes checked.
Exact-netlist suites48864973874/48864979614 still pending. Required final-source
100M refresh48866091242 launched; no old-source receipt relabelled. Controller
induction still open; fresh asserted first-reply history run48866140231 active.
Phase4 remains3/9; strict qualification unchanged until all required checks pass.


Latest checked update: official combined-fix GDS48824673378 at7c75db9e passes
all four jobs in8270 GDS-job seconds; final instance AREA1198260um² including
filler, fast hold+0.129576353315ns. Extracted timing audit48864969178 and
exact-netlist protocol/showcase replays48864973874/48864979614 are pending;
strict qualification remains unchanged. Native I2C readiness48847991491 is
independently accepted ([scope](PHASE4_I2C_READ_READY.md)); controller unbounded
induction remains open, corrected run48864925142 active. Phase4 remains3/9.
The next paragraphs retain earlier checkpoint statuses as history.


December11 latest: [conditional native-L1 cold first-byte composition](PHASE4_I2C_COLD_INTERFACE.md)
and [native write/page-wrap component](PHASE4_I2C_WRITE_BYTE.md) now pass
independent review. Actual controller ACK/NACK/later data, warm/repeated/write
wire delivery/recovery and whole compiler agreement remain open. Both aggregate
flags remain false; Phase4 stays3/9. Combined-source GDS48824673378 is still
running; no physical pass inferred. Older run-status paragraphs below are history.


Latest checked state (December 11): Phase4 remains3/9. RX-only official
48714772345 **fails setup** at−0.398676658526ns; it is not qualified.
The confirmed BITSYNC flag fix is adopted on `fix/bs-flag-current` at7c75db9e,
with300 passing full/lean pin test-function results and fresh cloud GDS
48824673378 running under unchanged physical settings. No green result yet.
Native queued-read and40-clock service-deadline components are independently
accepted, but actual wire/memory composition remains open. Wire-window
48824481316 now passes independent source/log/wire/owner review; native-L1
interface refinement still remains. Both compiler aggregate
flags remain false. Read [the latest handoff](../HANDOFF.md). Older paragraphs
below are historical checkpoints, including superseded run-status statements.



### Qualified-branch history preserved during consolidation

December12: refreshed fixed-source directed coverage completes host/lane/pad-owner
zero accounting; full138/lean48/chip1446 remain unresolved. Full matrix/program
proof gates remain open. No physical change or fourth Phase4 gate acceptance.

Current candidate note (December 10): `fix/rx-phase-reset-current` contains the
RX event/sample fix, with source-bound native regressions and framing proofs.
Cloud GDS 48714772345 is running; the fixed RTL is not yet qualified. A separate
BITSYNC STUFF_N=15 flag defect was recovered from an older branch and reproduced
on current sources. Its staged fix has positive native/proof evidence but is
not adopted. See [the active handoff](../HANDOFF.md),
[RX evidence](PHASE4_RX_EVENT_PHASE_RESET.md) and
[BITSYNC candidate](PHASE4_BS_FLAG_CANDIDATE_CURRENT.md).
No new exit gate closes; the older coverage figures below are historical source
results, not fixed-RX coverage. Twelve current-source fractional-clock cases
pass, recorded in [their receipt](phase4_clock_boundaries.json).

Phase 4 remains **3/9 exit gates complete**. This report describes the current
local checkpoint; it does not authorize freeze or publication.

| Exit gate | Current status |
|---|---|
| Expanded CAN decision | Complete: approved D-197 deferral |
| Program-specific L5b proofs/compiler comparison | Open: conditional UART/SPI evidence; I2C first-address, ACK-command consumption and cached-read admission accepted locally. Conditional first wire ACK accepted locally; read-byte/later transaction/memory/recovery composition remains open |
| Functional coverage/matrix | Open: latest exact native reviews below; wider rate/error matrix gaps remain |
| 100 million compared clocks | Complete: run 47367321046 and source-bound receipt |
| Reaction/isolation properties | Complete under approved D-199/D-200 premises: run 47422478258 |
| One freeze revision with required CI/Basys 3 | Open |
| Official freeze GDS within six hours/final AREA | Open |
| freeze-rtl tag/release artifacts | Open |
| Frozen Pages/viewer | Open |

## Current coverage evidence

The original combined line result remains **984/987 = 99.70%**, with all three
line gaps explained. It is not the entire functional/toggle coverage gate.
Original counters and denominators remain intact.

| Scope | Latest exact review |
|---|---|
| Full pin component | 1,473 original zeros: 1,209 directly observed, 36 source explanations, **228 unresolved** |
| Lean pin component | 1,395 original zeros: 435 directly observed, 695 source and 94 separate proof explanations, **171 unresolved** |
| Lane component | 677 original zeros: 672 directly observed, five source explanations, **0 unresolved** |
| Chip native groups | 3,800 original zeros: 1,565 directly observed, 94 aggregate proof and 695 source explanations, **1,446 unreviewed** |

Sources: [RX length union](PHASE4_RX_LENGTH_COVERAGE.md),
[all-slot lane payload checks](PHASE4_LANE_PAYLOAD_COVERAGE.md),
[direct chip lane-store union](PHASE4_CHIP_LANE_CONFIG_COVERAGE.md), and
[chip lean constant review](PHASE4_CHIP_LEAN_CONSTANT_REVIEW.md), plus
[all-port tap saturation](PHASE4_CHIP_TAP_SATURATION.md).
Each chip wildcard record is counted once. Component observations do not imply
per-chip-instance coverage; source/proof explanations are not exercised hits.
The [protocol-matrix audit](PHASE4_PROTOCOL_MATRIX_AUDIT.md) still identifies
unaccepted 1 MHz controller arbitration and SPI flash maximum-rate evidence,
plus remaining explicit rate/error mapping. The accepted 35-case expanded I2C
matrix and its exact qualified replay remain valid and were not repeated.

## Program proofs

The [first-address theorem](PHASE4_I2C_FIRST_ADDRESS.md) checks native RX,
producer release, compiled L0/full fabric and guard through command visibility.
The [first-command theorem](PHASE4_I2C_FIRST_COMMAND.md) extends to actual U0
consumption/producer release. The [cold-read theorem](PHASE4_I2C_FIRST_READ_COMMAND.md)
checks the initial cached DATA70FF entering native TX. Each has unbounded
safety, endpoint covers, real fault witnesses and explicit premises.

The [conditional first wire-ACK theorem](PHASE4_I2C_FIRST_ACK_RELEASE.md)
now passes unbounded safety, decoded covers and real fault controls. Later read-byte
transmission, queued replies, SRAM operations, repeated/warm transactions and
recovery remain unproved. The cold-L1 boundary, static configuration/owners,
digital timing premises and direct guard-feedback limit remain explicit.
Neither compiler-composition flag is promoted. UART's separate 8E1 image is
outside the default conditional 8N1 theorem; scoped SPI evidence does not imply
unrestricted partial-transfer recovery or arbitrary zero-gap conformance.

## Validation and publication

**593 helper/model tests pass** at this checkpoint. Repository audit, workflow
YAML/shell syntax and whitespace checks pass. Our separate functional workflow
has 46 jobs; accepted new formal scripts are in our separate formal workflow.
These changes remain local and require publication plus fresh remote CI.
Published main is d1bfc16, whose seven push workflows and nightly are green;
those passes do not validate the local additions.

Qualified hardware/physical inputs and all protected official workflow jobs are
unchanged. Official GDS 47246278170 at physical source aa4a243 retains the
reported +0.359268 ns slow setup reserve and +0.146526905867 ns fast hold slack
under the documented SRAM/Magic qualification policy. No new GDS, freeze tag,
release, viewer or real-hardware claim is made. Hardcaml remains deferred D-201.

### December 7 evidence extension

The conditional [cold first read-byte theorem](PHASE4_I2C_FIRST_READ_BYTE.md)
passes native safety, decoded covers and fault controls through the initial FF
byte's release, before controller ACK/NACK. Later response/memory/recovery and
full owner-mux composition remain open. Program-proof gate stays open.

[Tap-counter traffic](PHASE4_CHIP_TAP_SATURATION.md) adds 550 direct chip
observations: the current union observes 1,565 original zeros; 695 source and 94
proof explanations leave 1,446 chip directions unreviewed. Full/lean/lane remain
350/249/338 unresolved. Functional matrix review remains open. Phase 4 is 3/9.

The subsequent [native pad-owner extension](PHASE4_I2C_READ_PAD_OWNERS.md)
passes unbounded safety (46.519 s), complete read cover (89.261 s, step 204) and
actual stolen-owner FAIL/VCD (20.478 s). Independent decoding checks the FF byte
and actual owner/level/OE/feedback samples. This closes the direct-feedback mux
gap for that cold prefix only; controller responses, later data/memory/queued/
warm/repeated/recovery obligations and whole I2C/L5b remain open.

The subsequent [lane baseline review](PHASE4_LANE_SLOT_COVERAGE.md) closes all
338 previously unresolved lane directions with checked native traffic on both
simulators. Lane totals are now 672 exercised original zeros plus five retained
source/fixture explanations. No chip transfer or whole functional gate follows.

Latest pin extension: [wide timed SHIFT prefix/restart checks](PHASE4_LONG_PERIOD_COVERAGE.md)
pass all sixteen native cases and add four full/78 lean directions. Current
full/lean/chip unresolved totals are 346/171/1,446; lane is independently complete.
This finite-prefix evidence does not establish complete long-burst duration.

### Confirmed hardware blocker — concurrent RX event reset/sample

The qualified ordinary RX can retain stale phase1 on an EV_RESET concurrent
with a non-completing sample, missing the next expected word. P8/P38 require
phase0 restart. [BUGS](../BUGS.md) records the legal pin reproducer and the
[isolated fix](patches/rx_event_phase_reset.patch). The original qualified source
and GDS remain unchanged and do not contain the fix. Default I2C's stable-B
event premise excludes this case, but general primitive freeze is blocked.
Candidate validation and fresh affected verification/qualification must precede
adoption and freeze. No existing receipt is relabeled as fixed-hardware evidence.


## What final qualification still requires

The successful physical build is7c75db9e, with both confirmed fixes. Its strict
physical manifest can advance only after the already-passing official/timing
receipts and both complete exact-netlist replay suites match the same source,
netlist and models. This is evidence validation under unchanged signoff policy,
not a request for speculative redesign. The fresh100M and coverage campaigns
also target that hardware. Proof receipts must retain their actual input scope;
cold-wire receipts involving BITSYNC require a fresh matching prerequisite chain.

After L5b/compiler comparison and the full coverage/matrix gate close, select
one freeze revision with required CI and Basys3 green. The unchanged official
GDS must pass on that selected revision within six hours, with final AREA, then
freeze tag/release/viewer can follow. A prior candidate's green build is useful
qualification evidence but does not itself satisfy a different freeze revision.
