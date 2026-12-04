# Phase 4 code-coverage baseline

The local full-chip regression passes **55/55 tests**, with no failures or
skips. Its executable basic-block source-line coverage is **915/987 (92.71%)**.
Adding five passing component runs gives **984/987 (99.70%)**, across **192
tests**, with no failures or skips. The numeric 95% line target is met in the
combined scope; functional covergroups and the combined coverage exit gate
remain open.

| Run | Passing cases | Scope |
|---|---:|---|
| Full chip | 55 | Qualified two-lane/four-unit core and existing protocol/showcase cases |
| Full pin unit | 60 | FULL=1, FRAC=8, promoted cached/merged interfaces |
| Lean pin unit | 60 | FULL=0, FRAC=8, promoted cached/merged interfaces |
| Host | 7 | Native host harness with generated two-lane/four-unit counts |
| Lane | 9 | Native lane, including response-contract cases |
| Pad ownership | 1 | Existing randomized generic NU=6 component test; broader than physical NU=4 |

The [chip receipt](phase4_chip_coverage.json) and
[combined receipt](phase4_combined_coverage.json) bind source inputs, XML and
raw-data/log hashes, per-file results and exact test inventories. All overlapping
source hashes agree across runs. Entry-source stamp `e357898` and component-source
stamp `3cf2871` differ, but their shared executable inputs are identical. No RTL,
physical configuration or official workflow changed.

## Counting method

The installed tool is Verilator 5.053 devel, revision
`v5.052-80-g0bad0faca (mod)`. `--coverage` collects several counter types.
Its combined LCOV export places toggle/expression records into source-line DA
records too. The first unfiltered summary, 94.23%, mixed these metrics and was
rejected during review; it is not the line-coverage result.

The collector keeps every native `line` and `branch` basic-block counter,
including zero-hit counters, and preserves its source-span metadata. The native
coverage tool expands those spans into LCOV. The collector then merges by
project source file and line, counting a line once across instances and runs.
Toggle and expression counters remain in the raw data but do not supply line
coverage credit. This follows the distinction between basic-block, branch and
toggle instrumentation in the [Verilator coverage guide](https://verilator.org/guide/latest/simulating.html#coverage-analysis).

Vendor macro models and test harnesses are outside the project `src/` metric.
No uncovered project line is removed from the denominator. Four source files
have no basic-block line records: the macro declaration, the top wrapper,
the generated fabric and the SRAM wrapper. They are listed in the receipts,
rather than assigned invented coverage. This metric does not establish toggle,
functional-bin, branch-outcome, timing or universal behavior coverage.

The compiler emits UNOPTFLAT warnings in the full-chip run. They are retained,
not disabled; combinational settling can increment counters more than once.
Counts are used only as hit/no-hit observations, not execution frequencies or
proofs of behavior.

## Remaining three uncovered lines

| Source | Lines | Explanation |
|---|---|---|
| `src/trw_pin_unit.v` | 117, 118 | Fallback uncached BITSYNC enable expression. The qualified chip and promoted pin harnesses select USE_BITSYNC_ACTIVE=1. These counters remain zero and remain counted |
| `src/trw_pins.v` | 79 | Assertion diagnostic for a driven pad with no valid owner. The owner mux gates drive to valid units; this is the assertion-failure path, not normal pad behavior. It remains counted |

The component runs cover the earlier BITSYNC JAM/SE0, carrier, SETN, host and
routine-flag gaps. Functional coverage still needs runtime collectors and legal
bin accounting; a named test passing is not automatic bin coverage.

## Reproduce the summary

With the source-bound raw data and XML under `build/phase4-coverage/`:

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/ci/phase4_coverage.py
python scripts/ci/phase4_coverage.py --blocks
```

The collector rejects changed or conflicting sources, missing/duplicate cases,
failures, skips and unknown counter types. Parameterized cases are enumerated
from their literal source values; receiving one variant cannot stand in for
both. Raw databases, LCOV and logs stay in ignored build output.
