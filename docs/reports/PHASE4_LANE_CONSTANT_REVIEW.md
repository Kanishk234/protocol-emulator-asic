# Lane component zero-counter review

The restored, hash-checked lane baseline contains **4,670 native direction
counters**, including **677 zero directions**. This bounded source/evidence
review explains **five** of those zeros and leaves **672 unresolved**. No
simulation was rerun, and no counter or denominator changed.

| Source | Original zero directions | Explained | Unresolved |
|---|---:|---:|---:|
| Native lane | 650 | 4 | 646 |
| Its ALU | 27 | 1 | 26 |
| Total | 677 | 5 | 672 |

The [source-bound receipt](phase4_lane_constant_review.json) preserves the exact
source, hierarchy, parameter page, source position, bit and direction for the
five explained points. It also lists every unresolved signal group without
combining slot indices or transferring component observations into chip counts.

## What the explanations mean

The ALU's `emask[0]` is always one: shifting `0xFFFF` right by an amount in
0..15 leaves its low bit set. Its zero `1->0` direction already had the general
structural explanation in the earlier toggle-gap review; this report binds it
specifically to the exact lane component. It is not an additional exercised hit.

The lane's scalar `take_unavail` and `load_full` supply four other zero
directions. They are enabled failure diagnostics for input availability and
output capacity. The reviewed Makefile defines `SIM_ASSERT`; the native macro
calls `$fatal` when either predicate is true at a checked non-reset rising
edge. All nine baseline lane tests pass without failures, errors or skips.
Those predicates are expected to stay false for accepted traffic.

This is an explanation of assertion-failure instrumentation, **not a claim
that either combinational wire is a hardware constant across reset or delta
cycles**, and not a new unbounded proof of lane safety. The reviewer requires
the exact assertion expressions, enabled fatal macro, native instance, XML
inventory and source hashes before applying that explanation.

## What remains

The other zeros remain unresolved. Examples of unexercised dynamic behavior
include upper register,
memory-data and address bits; per-slot action fields; routine `LDIH`/`GETK`;
and ALU `SHOR`/`EXT` selection. A zero count does not make these dynamic paths
constant. The receipt retains their exact groups for directed follow-up.

Nineteen helper tests check classification boundaries, changed source/macro
rejection, XML failures/skips, raw-data and dependency hashes, and unchanged
counter accounting. These are reviewer tests, not nineteen additional chip
or lane simulations. The overall lane toggle review and Phase 4 coverage gate
remain open.

## Reproduce

With the project venv active and the restored local baseline retained:

```sh
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_lane_constant_review.py
PYTHONPATH=scripts/ci:tools python -m pytest -q scripts/ci/test_phase4_lane_constant_review.py
```

The reviewer requires `build/phase4-coverage/{combined-report.json,lane.dat,lane.xml}`.
For a baseline whose raw metadata records another workspace, pass
`--recorded-source-root` with that original root; the raw files are never rewritten.
Output stays at `build/phase4-lane-constant-review.json`; the committed receipt
is a compact summary, not the raw coverage database or a fresh simulation claim.
