# Host and pad-owner coverage follow-up

The [directed host suite](phase4_host_transactions_witness.json) passes **2/2
checks on Icarus and Verilator**. It combines the earlier readback-extremes test
with real SPI transactions covering:

- Every owner register with all four legal unit owners and `none`, including
  protected host pads: 80 readback checks.
- IRQ status and 14 enable masks, including unused status bits.
- Fifteen HOST_IN payload/tag patterns, plus a refused write under backpressure.
- RUN/live behavior and each lane's slot-write, register-write and STEP strobe.
- Both SRAM address endpoints and four unmapped addresses, with ignored writes
  checked against strobes, control/owner state and SRAM sentinels.

The host, SPI, input synchronizers, owner registers and HOST_IN producer are
native RTL. Other peripheral status inputs are driven by the component test;
SRAM storage is the harness's behavioral array, not the physical macro. These
checks do not establish full-chip concurrent reachability or silicon behavior.

## Review of the recorded zero counters

The [review receipt](phase4_component_coverage_review.json) preserves exact native
identities: hierarchy, parameter page, source location, bit and direction.
Different inventories, collapsed hierarchy or changed component dependencies
are rejected. This is a review of the existing baseline, not a new percentage
or a transfer of component hits into chip counters.

| Explanation | Host baseline zeros | Pad-owner baseline zeros |
|---|---:|---:|
| Newly observed in directed simulations | 422 | 1 |
| Structural constants or ownership invariant | 124 | 16 |
| Host harness ties off unit drivers/selects | 128 | 0 |
| Unused IRQ status bits in the four-unit host instance | 8 | 0 |
| Status padding when a valid port is selected | 12 | 0 |
| Unresolved | 0 | 0 |
| **Original zero-direction total** | **694** | **17** |

The host retains all **2,936** direction counters; **272** original zeros still
have no hit. The pad-owner component retains all **364** counters; **16** original
zeros remain. The table explains these points; it does not turn them into hits.
Initialization transitions remain included in the raw observations.

The host harness sets A/N drivers and enables to zero, and pin selectors to
31. Those tie-offs explain its pad-mux counters only for the exact reviewed
`tb_host.u_pins` four-unit instance. They are not exclusions for actual chip pads.
Unused IRQ status bits likewise depend on the exact host instance parameters.

The upper six bits of a selected port-status word are zero padding. An
out-of-range mux value is unobserved by the read-data mux; it is not claimed
to be always zero. The reviewer checks the padding and range-guard expressions.

The prior pad-owner live-reset witness supplies the missing reset direction.
Reserved host pads/owners and the ownership invariant explain its other zeros.
Chip, full/lean pin-unit and lane zero-counter review remain open. The wider
protocol matrix and full Phase 4 coverage exit item are not closed here.

## Reproduce and retain evidence

Use the project venv. Run `test_readback_extremes,test_transactions` in
`test_internal/host` on both simulators. For Verilator, add `EXTRA_ARGS=--coverage`.
Our separate [functional workflow](../../.github/workflows/phase4-functional.yaml)
runs both tests, requires both JSON collectors
and uploads the Verilator `host-directed.dat` file.

Local accepted outputs are `build/phase4-host-directed-{icarus,verilator}.*`,
their extremes/transactions JSON files and
`build/phase4-host-directed/coverage.dat`. The reviewer also needs the retained
historical `build/phase4-coverage/{combined-report.json,host.dat,pins.dat}` and
`build/phase4-pins-reset/coverage.dat`. These raw files are local and ignored;
do not assume the historical baseline is downloadable from GitHub.

```sh
python scripts/ci/phase4_component_coverage_review.py
```

The raw baseline receipt and its committed copy differ only by the documented
local-evidence annotation. All source, artifact and result fields must match
exactly. Current dependency checks cover the component RTL and test inputs;
historical firmware hashes stay historical.

When analyzing retained raw files from another workspace, use
`--baseline-source-root`, `--directed-source-root` and `--reset-source-root`
to name the absolute roots recorded in those files. Paths are normalized for
identity comparison without rewriting the raw artifacts or their hashes.

The subsequent [checked pad-input union](PHASE4_PAD_INPUT_COVERAGE.md) adds
32 full/34 lean directions beyond configuration and RX traffic, leaving
474 full and 269 lean directions unresolved. Original counters remain intact.

December 7 lane closure: the [exact native lane baseline review](PHASE4_LANE_SLOT_COVERAGE.md)
now exercises 672 of its 677 original zero directions, retains five checked
source/fixture explanations and leaves zero unresolved. Both simulators pass
all-slot fields/conditions, wide native SRAM routines, urgent preemption,
GETK/LDIH, busy-CALL and reset checks. These component observations do not
transfer to chip wildcard groups. Full/lean/chip and protocol-matrix review
remain open; Phase 4 remains 3/9.

The subsequent [wide timed SHIFT prefix/restart campaign](PHASE4_LONG_PERIOD_COVERAGE.md)
passes all sixteen native cases, adding four full and 78 lean directions. The
exact full/lean/chip unresolved totals are now 346/171/1,446; lane baseline review
is complete. Original counters and separate source/proof explanations remain.
Finite prefixes/restarts are not a complete long-duration waveform theorem.

[Wide native BITSYNC frames](PHASE4_BS_WIDE_COVERAGE.md) pass sixteen
native cases and add 118 full-unit observations. Full now has 1,209 exercised
original zeros, 36 source explanations and 228 unresolved. Frames complete up
to 2,047 bits with exact DATA/verdict/clocks; this is general primitive coverage,
not expanded CAN or a whole functional/matrix gate claim.
