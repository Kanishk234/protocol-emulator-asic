# Native lane baseline toggle review complete

December 7, 2026. Local native Icarus and original-matching Verilator results.
This completes the exact lane-component baseline zero-direction review, not the
whole-chip functional/matrix exit gate. Phase 4 remains 3/9.

The new directed suite checks every reflex index, both inputs and outputs,
IMM=0/255, next-state=0/15, every flag destination and kept/static tags. It also
checks explicit state/flag/tag/head readiness against the ISA reference. There
are 1,536 checked action cases and 768 condition cases: 192 fire and 576 block.

Four real native routines enter through SRAM, store and reload wide words at
addresses 140/1C0/100/180 hex, publish the read value, execute GETK/LDIH and return.
All SRAM accesses occur on the lane's rotation slot. Competing CALLs cannot fire
while RB is set. An urgent reflex preempts each selected fetch, requiring the
real RIR to retain and later execute the fetched instruction. Final synchronous
reset is checked for cleared registers, routine pointer, busy flags and RIR-valid.
EXT/SHOR results are independently checked at both F boundaries.

Both native simulators pass both tests with no failure or skip. The local
Verilator run uses a fresh process of the retained original-matching 5.053 devel
bench. Binary/compile manifest and all five project compile inputs are bound to
the earlier source-bound compiler receipt; no older compiler is substituted.

| Exact lane baseline | Directions |
| --- | ---: |
| Original native inventory | 4,670 |
| Original zero directions | 677 |
| Earlier wide-payload observations | 334 |
| New additional action/condition/routine observations | 338 |
| Combined observed original zeros | 672 |
| Retained source/fixture explanations | 5 |
| Unresolved original zeros | **0** |

The five explanations remain the constant ALU mask bit and enabled assertion
failure diagnostics, with their previously documented fixture/reset scope.
They are not newly exercised hits. Original raw counters and all denominators
remain unchanged. No lane observations transfer to wildcard chip groups.

[Acceptance receipt](phase4_lane_slot_coverage.json) checks sources, exact raw
identities, XML, collectors, native version, previous accepted evidence and
compilation provenance. Sixteen checker tests reject incomplete or wrong action,
condition, SRAM, GETK/LDIH, preemption, reset, ALU or source observations and
changed native metadata. Raw evidence remains ignored under
`build/phase4-lane-slot-fields/`.

```sh
source .venv/bin/activate
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_lane_slot_coverage.py
```

Our separate functional workflow runs this module on both simulators. Its
pinned-tool results are separate evidence from the local original-tool counter
comparison. No qualified RTL, physical inputs or official workflow changed.
