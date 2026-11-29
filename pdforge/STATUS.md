# PDForge implementation and evidence

Updated 2026-11-29. Production Level 3 completion is **not claimed**.

| Capability | Measured evidence | Remaining limitation |
|---|---|---|
| Native cloud execution | Run 46290628280 completed counter RTL through synthesis, placement, CTS and global routing using exact pinned LibreLane/OpenROAD/PDK | General small-design path validated; archived full-chip candidate in progress |
| Native checkpoint continuation | Same run restarted from STAPrePNR through global routing: identical DEF, netlist and SDC hashes, identical checked metrics | Qualified for this dependency key and stage; not arbitrary checkpoint reuse or full-chip continuation |
| Current-stage multi-corner checks | Six fresh STA commands (three corners, repeated twice) passed setup, hold, slew, cap and fanout on the counter; physical views unchanged | Timing/electrical screen only; no detailed-route/extracted/DRC/LVS signoff |
| Actual engineering agents | Independent RTL/physical/alternative proposals plus separate reviewer selected one isolated historical pin-I/O candidate | Diagnostic role exhausted its allocation; round explicitly incomplete, no superiority claim |
| Candidate correctness | Binary output/next-state correspondence for four visible state bits; 221,184 finite four-state cases / 442,368 observations passed | Unit scope, not chip-wide or exhaustive four-state proof |
| Geometry/parasitics | Real SE0 DEF/SPEF/path joins, macro context, RC first moments and native inventory comparison; CLI available | First moments exclude driver/slew/aggressor effects; uncertain synthesis mappings remain unknown |
| Knowledge/skills | 32 hash-pinned public documents/command sources/licenses, exact-revision retrieval, 17 native command-help receipts, ten specialized skills | No measured knowledge-benefit comparison yet; fresh Codex discovered project skill; successful operation blocked by tool-runtime failure |
| Persistent campaigns | SQLite admission, asynchronous ownership-bound remote execution/artifacts, immutable budgets, duplicate/stagnation checks, explicit retained-disk accounting | GitHub/provider billing and daemon CPU overhead remain unknown; generic third-party cloud adapter unconfigured |
| Recovery | Two real native adapter failures retained and charged, diagnosed before changed mechanism; successful native retry | Actual native placement collateral rejection/site recovery and PDN disconnection/regeneration validated; historical fanout repair/antenna collateral recovery passed a three-corner global-route check and restricted structural proof; full signoff and general feedback autonomy remain open |
| Comparison | Controlled benchmark contracts require model/conditions/budget identity; previous unpinned-model round excluded from rigorous equivalence claims | No valid ordinary-Codex versus PDForge effectiveness result yet |
| Adoption/integration | Offline wheel installation in separate worktree passed; isolated experimental candidate lives on pdforge/se0-case-decoder-a255 | Automatic fresh-session discovery observed; installed CLI/offline resume passed on a clean current-main worktree; fresh Codex execution and final integration review remain pending |

128 local tests pass after native recovery/boundary and stale-corner guards. Source-scoped compile checks pass; ignored native caches are excluded. Synthetic policy cases are separate from real engineering
outcomes. Native run 46290628280 result SHA-256:
`e6bc8bc06d3843141db23c07b8329975db0d84662b0578babcd7d0572d01364a`.
Its qualified checkpoint dependency key:
`6290066419d3820a2ebe1f9d3a11395e74c3001824483479880e10edc3957d90`.

Historical TRIPWIRE agent candidate: experimental branch
`pdforge/se0-case-decoder-a255`, source `38a255eb436ce4c8cad82c3ce724532c070e759c`.
Only that branch contains the experimental replacement RTL. The autonomous-pd
branch contains reusable infrastructure and a small counter fixture. No official
qualification requirement or production hardware was changed.

Historical fanout recovery now has measured final evidence in
`reports/historical-fanout-recovery.json`: fanout 1→0, intermediate antenna 0→1
rejected, then diode recovery restores antenna 0 with all three corners clear of
electrical violations. Functional setup and hold remain positive. Structural
refinement checked all 43,190 original cells, 221,376 pins and 45 ports, admitting
only one identity buffer and one passive diode. Standard-cell area rises
14.5152 µm²; native estimated power rises about 0.0015–0.0018%. This is a
root-directed native engineering benchmark with programmatic triage, not a
completed general autonomous LLM campaign or official qualification.
