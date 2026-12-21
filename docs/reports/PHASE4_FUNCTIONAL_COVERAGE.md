# Phase 4 functional and toggle coverage

## Coverage closeout

[Functional CI 50904420272](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50904420272)
passed all 58 jobs on `80410e6e`. The [reviewed receipt](phase4_coverage_closure.json)
binds both simulator artifacts. Each I2C job passed 52 native and 52 model
tests. Both SPI flash jobs passed the four-offset 781.25 kHz test. The eight
400 kHz arbitration captures match exactly between CI, the local RTL
simulators and the qualified official netlist. These close the remaining
[protocol matrix](PHASE4_PROTOCOL_MATRIX_AUDIT.md) cases. The line and toggle
results below apply to the same RTL.

## Coverage on the integrated revision

[Functional CI 50865325111](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50865325111)
passed all 56 jobs on `3b581f28`. The
[artifact review](phase4_functional_ci_3b581f28.json) verifies the JUnit
results and source hashes for both simulators across nine test families.

| Verification §7 group | Verified runtime evidence |
| --- | --- |
| Slot fields and scheduler | 4,096/4,096 field combinations, 4/4 tag/head-enable combinations, 12/12 ready counts and priority winners, 4/4 urgent/routine combinations and 4/4 implicit block categories |
| Channels | 15/15 blocking and tap topologies, producer stall and tap drop. The pin collector observed sticky RX overrun. |
| Pin units | 11/11 TX commands, 4/4 RX modes, 2/2 linked edges and 4/4 event categories, including LATE, STRETCH wait and AUTOREARM. Each simulator ran 106 pin oracles and the final bin assertion. |
| SRAM rotation | All eight requester masks, with grant selection checked on each sampled slot. |
| Protocols | Passing UART rate and parity, SPI mode, default firmware and I2C controller CI artifacts. The original I2C arbitration collector exercises `PERIOD=500` and `124`. The timing collector separately checks Standard and Fast modes. The [1 MHz arbitration and recovery case](PHASE4_I2C_ARBITRATION.md#1-mhz-write-side-arbitration) passes on the model and both RTL simulators. |

The [exact whole-chip ledger](phase4_combined_exact_toggle_ledger.tsv)
accounts for all 586 starting counters with 515 observed and 71 explained.
The [current line review](phase4_line_coverage_3b581f28.json) recomputes
991/994 covered source lines (99.70%) from the archived native databases.
Every bound source and test input matches the integration revision.
Two uncovered lines are the inactive uncached BITSYNC decode in
`trw_pin_unit.v`. The third is the invalid-owner diagnostic in
`trw_pins.v`, where the owner mux gates drive to a valid pin unit.
All three stay in the denominator.

The 1 MHz image replaces the earlier
463 kHz recovery diagnostic with a measured 1 MHz waveform on the RTL and
qualified official netlist. The [SPI flash rate diagnostic](PHASE4_PROTOCOL_MATRIX_AUDIT.md#spi-flash-rate-diagnostic)
adds a checked endpoint for the tested fixture.

The native lane and channel collectors credit observed RTL activity. Loaded
instructions and configured subscriptions alone earn no execution hits.
Every reported simulation also runs the existing native-output reference checks.

## Functional bins

| Group | Local result |
|---|---|
| OP × DST × ASRC × BSEL encodings | 4,096 / 4,096 executed |
| Tag/head-enable cross | 4 / 4 |
| Ready count | 12 / 12 |
| Priority winner | 12 / 12 |
| Urgent × waiting routine | 4 / 4 |
| Implicit dependency blocks | Input, output, pending flag and CALL-busy observed |
| Blocking × tap topology | All 15 combinations of 0–4 blocking and 0–2 tap consumers |
| Channel pressure | Native producer stall and tap drop observed |
| RX overrun | Native sticky overrun observed during the retained-token oracle |
| Pin TX commands | All 11 CTRL opcodes taken in meaningful modes; ignored-mode takes excluded |
| Pin RX modes | Off active; shift, linked and BITSYNC word loads observed |
| Pin timing | LATE, native stretch wait, autorearm back-to-back and both linked edges observed |

Both Icarus and Verilator pass the lane, channel and full-pin collectors. The
[compact receipt](phase4_functional_bins.json) binds the six simulation results,
source inputs and raw artifact hashes. Reserved DST7
and BSEL3 encodings remain in the encoded cross and exercise their defined
alias behavior. This is coverage of the specified field cross, not every
possible instruction sequence. Channel checks use HOST_IN; producer stall
is not credited as RX overrun. The [rotation collector](PHASE4_ROTATION_COVERAGE.md)
now observes all eight native requester combinations under both simulators.
The wider protocol matrix and remaining toggle review still need completion. No combined coverage gate
completion is claimed.

## Native toggle review

This table preserves each native hierarchy/parameter group and each run.
Verilator already collapses some physical instances into wildcard hierarchy
groups. Both directions in a collapsed group can come from different instances;
these totals must not be called per-instance toggle closure.
Initialization transitions are included; these counts alone do not establish
functional exercise or closure.

| Simulation | Direction points hit / total | Native groups with both directions / total |
|---|---|---|
| chip | 22512 / 26312 | 11224 / 13156 |
| pin-full | 5953 / 7426 | 2943 / 3713 |
| pin-lean | 3009 / 4404 | 1478 / 2202 |
| host | 2242 / 2936 | 1070 / 1468 |
| lane | 3993 / 4670 | 1991 / 2335 |
| pins | 347 / 364 | 170 / 182 |

The [toggle receipt](phase4_toggle_review.json) retains per-file counts and
zero-hit examples. Remaining zero-hit points require classification and directed
exercise where meaningful; no threshold or exclusion has been invented to
declare this review complete. The separate source-line target is met at
[99.70%](PHASE4_COVERAGE_BASELINE.md).

Run the collectors by selecting `COCOTB_TEST_MODULES=test_functional_coverage`
in `test_internal/lane` or `test_internal/chan`. The separate
`phase4-functional` workflow is being expanded with rotation and the new firmware
matrices under both simulators.
At `6d07380`, both Verilator jobs passed; both Icarus jobs failed before
simulation because the CAD Suite bundled library could not load hosted Python.
The correction installs and explicitly selects system Icarus, matching the
existing unit CI setup. The six-job follow-up [47424011141](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47424011141)
passed at `c92e59d`. The expanded sixteen-job follow-up
[47462612158](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47462612158)
passed at `b7e2746`, including both simulators for all new SPI/UART matrices.
The subsequent arbitration and pad-reset additions need their own CI result.


The pin collector replays all 60 existing full-unit oracle cases and adds a
final runtime-bin acceptance test: 61/61 pass under each simulator. It adds a
read-only monitor through a driver subclass; original source tests and drivers
are unchanged. Per-test cocotb cleanup keeps clock and monitor tasks isolated.
An incomplete, skipped, unexpectedly failing or changed oracle inventory is
rejected. Commands merely taken and ignored in the wrong mode earn no TX bin.
The coverage records are observations of these passing tests, not independent
protocol correctness proofs or extra unique line-coverage testcases.


The chip dataset contains 12,482 direction points with wildcard hierarchy names.
Its counts are aggregate groups, not resolved physical-instance counts. The five
component datasets have no wildcard hierarchy points. Reclassification preserves
all raw counters and zero-hit points; no missing direction is removed. The
installed Verilator runtime's `combineHier` and coverage writer explicitly
combine counts unless `forcePerInstance` is enabled. The existing data did not
enable it. Collector tests preserve distinct native groups and expose collapsed
hierarchy rather than inferring unrecorded instance activity.

## Structural zero-counter classification

A [source-bound classifier](phase4_toggle_gap_classification.json) now accounts
for every zero direction counter, retaining all unresolved points. Exact rules
identify the ALU extraction mask's always-one bit, six constant padding bits in
each host port-status word, reserved host-pad outputs/owners, and the pad-owner
invariant. No zero counter is changed to a hit or removed from the denominator.

| Run | Zero directions | Classified structural/invariant points | Still unresolved |
|---|---:|---:|---:|
| chip | 3,800 | 125 | 3,675 |
| pin-full | 1,473 | 0 | 1,473 |
| pin-lean | 1,395 | 0 | 1,395 |
| host | 694 | 124 | 570 |
| lane | 677 | 1 | 676 |
| pins | 17 | 16 | 1 |

The remaining baseline `pins` point is reset reassertion. A separate
[live-owner reset witness](phase4_pad_reset_witness.json) passes under Icarus
and Verilator, and its additional coverage records both reset directions.
It checks that reset releases an actively driven pad and restores owner `none`.
The original dataset stays intact; this targeted result does not close the
remaining chip, pin-unit, host or lane toggle gaps. Disabled-feature signals
are not automatically excluded merely because the lean unit was tested.

## Directed host boundary follow-up

The [host witness](phase4_host_extremes_witness.json) passes on both simulators.
It drives zero/all-one/zero lane and peripheral boundary values, checks decoded
readback, and verifies every port/unit write-select strobe. These are component
boundary inputs, not a claim that all concurrent states occur in the full chip.

The [exact native-counter comparison](phase4_host_coverage_delta.json) finds
255 previously-zero host direction points observed by the new test. Of the old
694 zero directions, 439 remain zero in both runs. The original dataset and
denominator remain intact. Identity includes hierarchy, source location, page
and direction; another instance cannot fill a gap. The unchanged host-specific
RTL/test dependencies are checked rather than unrelated firmware in the combined
baseline manifest. Remaining structural classifications and gaps still apply.

## Completed host and pad-owner baseline review

The later [component review](PHASE4_COMPONENT_COVERAGE_REVIEW.md) supersedes the
host/pad-owner outstanding counts for these recorded datasets. The two-test
directed host suite passes on both simulators and records 422 previously-zero
directions, including the earlier 255. Its 272 still-zero directions retain
separate explanations: 124 structural/invariant, 128 harness constants, eight
parameter-dependent IRQ zeros and twelve guarded padding directions.

The pad-owner component's live reset records its one missing direction; the
other sixteen remain structural/invariant zeros. Both components now have no
unresolved baseline zero counters. All original counters remain; this does not
close chip, full/lean pin-unit or lane review or transfer hits across instances.
The wider protocol matrix and combined coverage exit gate remain open.

## Lean optional-field constants

The [lean source review](PHASE4_LEAN_CONSTANT_REVIEW.md) explains 596 of the
1,395 lean-instance zero directions: 524 masked optional-field views, 62 explicit
no-BITSYNC outputs and ten disabled cached-feature views. All original counters
remain; 799 are unresolved. This is an explicit source/parameter review, not an
automatic exclusion of disabled features, new simulation hits or full-unit
closure. The exact full/chip/other-instance contexts are not credited.
