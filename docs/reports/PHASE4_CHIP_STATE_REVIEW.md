# Chip aggregate disabled-state review

The exact chip lean-TX parameter group has **94 reset-qualified proof
explanations**. They are the same disabled carrier/PULSE state identities proved
by the [native lean invariant](PHASE4_LEAN_DISABLED_STATE.md), matched in every
native metadata field except hierarchy. Chip parameter/reset forwarding and
baseline source hashes are checked independently.

| Original chip native-group accounting | Directions |
|---|---:|
| Original direction records | 26,312 |
| Original zeros | 3,800 |
| Newly observed in chip configuration run | 462 |
| Still zero in both raw runs | 3,338 |
| Of those, proved aggregate explanations | 94 |
| Remaining unreviewed zeros | 3,244 |

The [receipt](phase4_chip_state_review.json) binds original/directed chip raw
hashes, known lean specialization metadata, the proof receipt, exact source and
parameter context, and verifier. The candidates are only
`tb_chip.u_chip.g_unit[*].u_unit.u_tx` with page `v_toggle/trw_pin_tx__U1`.
The checked mask is `TRW_PC_UNITS_PULSE=4'b0001`, unit FULL forwards to TX,
USE_LEVEL_CACHE is 1 and FRAC defaults to 8 without an override. The chip bench
instantiates the native chip without parameter overrides and forwards reset.

Each aggregate record is counted once. The wildcard group is not expanded into
three instances, and no per-unit exercised coverage is inferred. FULL=1 records,
other pages/hierarchies, shared timers and changed source locations receive no
credit. Component test observations are not transferred to chip. A newly hit
candidate is rejected as a contradiction to the proposed zero explanation,
rather than silently classified as proved zero.

Thirteen tests check exact accounting, full/individual/group exclusions,
changed positions, contradictory hits and altered mask/FRAC/cache/bench/default
parameters. No original counter or denominator changes. The source-line receipt
is unchanged. Overall chip review and the Phase 4 coverage gate remain open.

Reproduce in the project venv with retained local evidence:

```sh
PYTHONPATH=scripts/ci python scripts/ci/phase4_chip_state_review.py
```
