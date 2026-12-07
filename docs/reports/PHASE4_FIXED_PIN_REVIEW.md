# Corrected-source pin coverage review

The D-205 RX candidate now has a complete **lean pin-unit component** review.
The full pin unit and whole-chip coverage remain open. This result does not
qualify timing or close the Phase 4 coverage gate.

| Native component | Direction inventory | Baseline zero directions | Exercised by directed runs | Checked explanations | Unresolved |
|---|---:|---:|---:|---:|---:|
| Full pin unit | 7,426 | 1,473 | 1,395 | 55 | 23 |
| Lean pin unit | 4,404 | 1,395 | 580 | 815 | 0 |

These are fresh corrected-source counters. The original denominators and
initialization observations remain intact. No component hit is transferred to
a chip instance or wildcard group. Historical main receipts remain unchanged.
See the [checked receipt](phase4_fixed_pin_review.json).

The baseline contains 60 tests per component. Additional directed runs pass
69 full and 54 lean tests. Ten new completed-transfer tests pass on each
component under both Icarus and Verilator, including fractional words in both
orders, queued future commands, persistent RX SETN, simultaneous SAMPLE/linked
edges, alternating receive lengths and the exact P32 horizon release.

Eighteen additional BITSYNC queue/status cases pass on both simulators: long
JAM/SE0 queues, independent armed/response settings, readback through line-bit
2043, retained status and blocked overflow. The full review includes these
actual observations and six explicit zero-extension directions. Early drafts
were corrected to select both BITSYNC modes, separate the sensed pin for the
TX-only queue cases, respect post-write OE behavior, and block before a preceding
complete word. No hardware was changed to satisfy those draft fixture errors.

Explanations distinguish constant encodings and masked optional features from
reset-qualified state proofs. The native RX framing-bound theorem supplies
storage bounds under its stated configuration/restart premises. The previously
accepted lean disabled-state theorem is reused only after verifying every
dependency is unchanged; its inputs exclude the changed ordinary RX. Boolean
load/open-drain identities and the unsigned 17-bit cursor expression are checked
against explicit source anchors. They are not counted as exercised directions.

The reviewer rejects changed input hashes, differing counter inventories,
wildcard transfers, missing or duplicate test identities, unexpected simulator
collectors, and an observed direction that contradicts an explanation. Fifteen
unit tests exercise these acceptance/rejection paths; eleven separate tests
check the UART/SPI carry-forward reviewer.

Reproduce from this checkout, after collecting the raw runs:

```sh
source .venv/bin/activate
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_fixed_pin_review.py
PYTHONPATH=scripts/ci:tools pytest -q scripts/ci/test_phase4_fixed_pin_review.py scripts/ci/test_phase4_rx_program_carry.py
```

Raw XML, logs, collectors and coverage databases remain ignored under
`build/phase4-fixed-coverage/`; their hashes are recorded. The new completed
transfer cases are selected by the separate project functional workflow.
No official workflow or hardware/configuration setting changed for this review.

Remaining full-component gaps include storage bounds, the largest flag window,
rare status collisions and carrier state. A separate maximum-run flag regression
found the D-206 bug; its failing cases are not used as passing coverage here.
The [fresh combined coverage receipt](phase4_fixed_combined_coverage.json) now
records985/988 lines and192 passing cases through the reviewed fixture-retry
union, with its original three missing-cache failures retained. The separate
[component/frontier review](phase4_fixed_components.json) closes host/pad/lane
baseline zeros and leaves1,446 chip directions unresolved. No whole coverage
gate is closed by these component results.
