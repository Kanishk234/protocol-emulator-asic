# Data-loss draft qualification checkpoint — 2026-12-22

## Scope

Draft PR #2 only, on the reviewed ancestor bd73bdf14e3d962310525ec9d450fd48ab0a5ebc. No new RTL, configuration defaults, clock constraints, historical qualification policy, acceptance bounds or original negative-control semantics changed in this batch. BITSYNC and latency are separate. This is a prospective requalification, not a merge or full-chip signoff.

- Proof guards now distinguish the actual default depth-one producer from the optional second slot and precisely target the original semantic mutations.
- Chip/lean audit checks verify the actual new parameter connections and disabled defaults; the previous historical coverage records are not re-credited.
- Current-source prerequisite receipts are generated and verified in disposable hosted checkouts, including all original safety checks, reachability, semantic controls and finite witnesses. Historical Git records remain intact. Artifacts bind exact sources and parents. Full workflow reruns, not individual failed jobs, are required if the prerequisite artifact belongs to a prior run attempt.
- Wire RX unbounded safety retains the same ABC PDR configuration and proof obligations, but the wall-clock allowance is 1,200 s instead of 180 s; native Windows diagnostic attempts at 180 s and 600 s timed out without a counterexample. Timeout still fails closed, stale result cannot survive, covers and mutation durations unchanged.

## Verified scoped local evidence

The final exact LF 15-file checker/workflow package passed 225/225 scoped tests. This includes 44 orchestration tests with stale/missing/duplicate artifacts, source identity, malformed result, and mutation evidence controls; the 3 extra resource budget controls; and the 178 previous checker tests. Actual Icarus default elaboration demonstrated that all 4 pin fences and 5 extra-slot parameters are off. Prior scratch exact LF first-address proof passed unbounded safety, reachability and all three expected semantic failure controls. All 12 native SRAM partitions and two bridge stages passed in local diagnostics; Windows path and line-ending differences mean these diagnostic receipts are not substituted for fresh hosted source-bound proofs. The latest wire RX full safety result is unqualified pending actual hosted proof completion.

## Verified current physical evidence

The current data-loss RTL and physical recipe are byte-identical to the successful ancestor used by these runs. The new active physical manifest references four NEW source-specific receipts rather than copying a legacy qualification hash. The immutable historical manifest and prior evidence files are unchanged.

| Evidence | Official run | Actual result |
| --- | --- | --- |
| GDS and downstream official checks | [51129935783](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51129935783) | all four jobs passed; ten recorded zero-violation metrics |
| Extracted functional timing | [51194793465](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51194793465) | fast 11.587611 ns, typical 7.382463 ns, slow 0.084100 ns positive setup reserve; exact ODB/netlist/SPEF hashes verified |
| Full protocol replay | [51194798351](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51194798351) | 22/22, zero failures/skips; aggregate XML verified |
| Showcase replay | [51194803153](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51194803153) | 28/28 selected, zero failed/selected skipped; 5 subgroup XML hashes and exact case inventories verified; one previously declared RTL-only case excluded |

Official hold reserves fast +0.100167 ns, typical +0.328567 ns, slow +0.683196 ns. Replay netlist digest b5154ef50886a229243785231253114f226d08ed0c1373fd70712220dc3a1dfe. The exact-source physical verifier passed; actual repository audit passed with UTF-8 (normal Linux text behavior), and current qualification tests 20/20 passed. Functional gate-level replay is not SDF timing replay. No SDF annotation claimed.

## Remaining requirements

All new hosted workflows on the final draft must complete, including actual fresh formal and L5b proof chains and the repo-audit helper suite. Keep this draft pending team review. Historical coverage numbers retain their old revision scope; no current full coverage or full physical chip signoff claim.
