# Phase 4 functional and toggle coverage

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
is not credited as RX overrun. SRAM rotation and protocol-specific
functional group accounting still needs completion. No combined coverage gate
completion is claimed.

## Native toggle review

This table keeps each run and hierarchical/parameterized bit identity separate.
A transition in one instance cannot supply a missing direction in another.
Initialization transitions are included; these counts alone do not establish
functional exercise or closure.

| Simulation | Direction points hit / total | Bits with both directions / total |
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
`phase4-functional` workflow now prepares six block/simulator combinations.
At `6d07380`, both Verilator jobs passed; both Icarus jobs failed before
simulation because the CAD Suite bundled library could not load hosted Python.
The correction installs and explicitly selects system Icarus, matching the
existing unit CI setup. The six-job follow-up CI result remains required.


The pin collector replays all 60 existing full-unit oracle cases and adds a
final runtime-bin acceptance test: 61/61 pass under each simulator. It adds a
read-only monitor through a driver subclass; original source tests and drivers
are unchanged. Per-test cocotb cleanup keeps clock and monitor tasks isolated.
An incomplete, skipped, unexpectedly failing or changed oracle inventory is
rejected. Commands merely taken and ignored in the wrong mode earn no TX bin.
The coverage records are observations of these passing tests, not independent
protocol correctness proofs or extra unique line-coverage testcases.
