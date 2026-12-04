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

Both Icarus and Verilator pass the lane and channel collectors. The
[compact receipt](phase4_functional_bins.json) binds the four test results,
source inputs and raw artifact hashes. Reserved DST7
and BSEL3 encodings remain in the encoded cross and exercise their defined
alias behavior. This is coverage of the specified field cross, not every
possible instruction sequence. Channel checks use HOST_IN; producer stall
is not credited as RX overrun. Pin-unit, SRAM rotation and protocol-specific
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
`phase4-functional` workflow prepares all four block/simulator combinations;
its publication and CI execution are still pending.
