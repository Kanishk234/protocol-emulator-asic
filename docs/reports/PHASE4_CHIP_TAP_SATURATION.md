# Native chip tap-counter saturation coverage

December 7, 2026. Local native Icarus and Verilator simulations both pass.
The test configures all nine channel consumers as taps through real host SPI
traffic. Each counter saturates at 255, clears to zero and refills to the exact
expected value against a separate architectural F4 interface-event history.
No internal counter drives the reference; no internal state is forced.

257 four-token HOST_IN batches and native L0 STEP service drive saturation.
The final refill is `[3,4,4,4,4,4,4,4,1]`. The reference observes producer loads,
availability, consumption and real host clear events. Linked pin transmitters
are deliberately paused; this is finite channel/host traffic, not a protocol
or arbitrary-backpressure theorem.

[Source-bound acceptance](phase4_chip_tap_coverage.json) checks both native XML
results, exact collectors and simulator versions, all native coverage identities,
original baseline and prior accepted evidence. All 144 directions in each of
the chip/fabric/host 72-bit dropped buses are exercised. Aggregate wildcard
records are counted once, without per-instance inference.

| Native chip inventory | Directions |
| --- | ---: |
| Original total | 26,312 |
| Original zero directions | 3,800 |
| Previously observed pin/lane-store union | 1,015 |
| Tap campaign alone hitting original zeros | 553 |
| Additional observations after previous union | 550 |
| Combined observed original zeros | 1,565 |
| Separate disabled-state proof explanations | 94 |
| Separate lean constant source explanations | 695 |
| Remaining unreviewed original zeros | 1,446 |

Source/proof explanations are not newly exercised coverage. Original raw
counters and denominators remain unchanged. Line coverage remains 984/987;
this campaign does not close the functional coverage/matrix exit gate.

The temporary matching compiler installation disappeared during a runtime
reset. The new Verilator simulation used a fresh process of the retained
original-matching compiled native bench, reporting Verilator 5.053 devel.
The acceptance binds its binary, compilation manifest, all 23 project compile
inputs, earlier source-bound compiler receipt and the fresh runtime logs.
No older compiler was substituted and no old simulation was relabeled.

Raw evidence stays ignored in `build/phase4-chip-tap-saturation/`. Run the new
native `test_chip_tap_saturation` module with the project venv on both simulators.
The separate functional workflow includes it, producing fresh XML, collector
and raw toggle artifacts; CI's pinned simulator results are separate from this
local original-tool coverage comparison. Local acceptance:

```sh
source .venv/bin/activate
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_chip_tap_coverage.py
```

The 18 acceptance tests reject incomplete observations, altered source bindings,
boolean counters, metadata mismatch and contradictions with source/proof
explanations. No qualified RTL, physical inputs or official workflows changed.
