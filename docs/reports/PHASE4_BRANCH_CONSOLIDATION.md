# Phase4 branch consolidation

The active work branch is `fix/bs-flag-current`; `main` remains8d2a95c3.
Merge d1a631e6 combines research1553d1f5 and qualifieda48d2bc0. The older
`fix/rx-phase-reset-current` checkpoint remains published for exact historical
proof reproduction. Both parents and all source-bound receipts are preserved.

Only the already-qualified `!f6` BITSYNC fix differs between the parents' RTL.
The merged hardware, physical config and official workflow jobs exactly match
qualified7c75db9e/a48d2bc0. Strict physical/repository audit and873 helpers pass.
Own formal/default pin tests retain the qualified BS regression. Six conflicts
were documentation only, resolved with both histories and gate evidence retained.
Pushing to the existing BS branch changes no GDS-trigger inputs, so no duplicate
hardening is needed. The freeze-revision GDS gate remains required later.

RX-only proof receipts are historical, not matching-hardware acceptance. Direct
native proofs now explicitly permit only that qualified BS input difference,
validate the complete qualified physical binding and unchanged EVENT projection
inputs, and run fresh solvers on actual current hardware. Their native-memory/
fabric/pin assertions are unchanged; graph checks forbid supplied boundaries or
additional assumptions. Old conditional cut receipts are not relabelled current.
All new proof acceptance requires actual source-matched cloud results.

This consolidation does not close L5b, coverage/matrix, freeze CI/Basys3,
freeze GDS/AREA, tag/release or Pages. Phase4 remains3/9. Main promotion remains
separate from the current work branch and requires reviewed matching checks.
