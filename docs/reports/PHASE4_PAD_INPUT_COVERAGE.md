# Checked native pad-input coverage

All 24 external pad inputs pass checked walking-one/zero and all-one/zero
patterns on FULL=1 and FULL=0 native units in Icarus and baseline-matching
Verilator 5.053. Each of four runs checks 50 complete external-line and settled
input vectors. All pin selectors are NONE and the unit is inactive; no TX take,
RX publication, late or overrun is permitted. These are finite component input
checks, not chip ownership, protocol timing, netlist or silicon evidence.

| Exact inventory | Original directions | Original zeros | Configuration | Additional RX | Additional pads | Source explanations | Proof explanations | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Full pin | 7,426 | 1,473 | 871 | 60 | 32 | 36 | 0 | 474 |
| Lean pin | 4,404 | 1,395 | 237 | 66 | 34 | 695 | 94 | 269 |

Pad traffic alone observes 43 full and 45 lean original zero directions;
11 in each overlap earlier configuration/RX observations. The table assigns
each original zero direction once. All newly additional points are native
`pads` input directions in pin IO/unit hierarchies. No credit is transferred
to chip wildcard groups or inferred separately for physical unit instances.
The original counters, denominators and line-coverage result remain unchanged.

The [receipt](phase4_pad_input_coverage.json) binds four passing XMLs, four
checked collectors, raw input counters, exact matching identities, source
hashes and tool version. It validates the prior RX receipt and disabled-state
proof before applying the disjoint union. Fourteen checker tests reject
incomplete/wrong observations, parameter/source mistakes, changed inventories,
wildcard credit and double counting. Raw evidence stays ignored under
`build/phase4-pad-inputs/`.

Our separate functional workflow includes full/lean pad-input checks on both
simulators and uploads raw coverage. Those changes are local; remote CI has
not validated them. Remaining component, chip, lane and wider matrix reviews
are open, so Phase 4 remains 3/9.

Recheck retained evidence in the project venv:

```sh
PYTHONPATH=scripts/ci python scripts/ci/phase4_pad_input_coverage.py --verilator /path/to/matching/bin/verilator
```
