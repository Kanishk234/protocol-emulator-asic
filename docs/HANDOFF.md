# TRIPWIRE handoff — December 7, 2026

## Current combined-source work — D-209

User requested a physical layout containing both required fixes. New worktree
`/tmp/tripwire-bs-sram-closure`, branch `fix/bs-sram-closure`, stages the exact
reviewed one-expression BITSYNC fix and portable wire-length target100. The RX
fix is inherited. These are the only three source/config differences from main.
Main and official workflows remain unchanged; neither physical fix is accepted
on main. [Candidate evidence](reports/phase4_bs_sram_candidate.json) binds the
actual physical source bytes and verified local logical results. The candidate
is published at835d8fe3. Isolated wire100 run47979665871 passed; combined pipeline
47986426763 has passed its prerequisite and is now building/screening/routing the
combined source. There was no concurrent second physical route while waiting.
The remaining guarded stages proceed automatically.

[Reviewed wire100 receipts](reports/phase4_wire100_review.json): extracted cap,
slew/fanout and setup/hold violation counts0 at all three corners; slow actual
functional setup reserve+0.931479ns, fast hold+0.152089901ns. Overflow/routeDRC/
antenna0. SRAM output15 routed wire is53.27um and SPEF wire cap0.00998003pF,
versus348.4um/0.0641921pF before repair. This demonstrates the repair on RX source
b5909a01; combined BITSYNC-source full signoff and official qualification remain
pending. Do not relabel the pilot as a combined-layout or official pass.

Fresh results:117/117 on each pin simulator,25/25 full-chip protocol/EEPROM cases
with independent sigrok decoding, strict top lint, all four native full/lean
unit safety/cover tasks, flag-decision safety/two covers/two real fault controls,
and768 maintained helper tests. The sandboxed decoder run and overlapping retry
were aborted and excluded; only the single clean25-case run is accepted.

The launched `bs-sram-combined` auxiliary pipeline waits for exact isolated
wire100 run47979665871 to succeed before combined synthesis. It then builds
the complete source afresh, requires all strict screen/first-hop gates, and
continues native Classic through GDS/KLayout/LVS. Missing/nonzero required
signoff counts fail; the resulting GDS is hash-bound. This is diagnostic native
GDS, not an official workflow/precheck pass or a Phase4 freeze. No old-source
proof/L2 receipt is automatically relabeled. Publication used skip-ci to avoid
accidental official GDS on this draft source. The manual combined run is already
dispatched; do not duplicate it. Official qualification is a deliberate next step.

The following sections preserve historical RX evidence and its running isolated
repair; source-specific facts are not promoted by this new candidate.

## Checkout and gates

Work is in `/tmp/tripwire-rx-event-phase-reset`, branch
`fix/rx-event-phase-reset`. Published hardware revision is `b5909a01`.
The main worktree at `/home/younix/protocol-emulator-asic` remains clean at
`5f61c59e`; its qualified hardware has not been replaced.

Historical main has 3/9 Phase 4 exit items. The RX candidate now also has 3/9:
CAN deferral, freshly revalidated reaction/isolation and the accepted 100M
refresh. No freeze, release, complete I2C proof or complete coverage claim.
Read the [Phase 4 checklist](design/phases/PHASE4_STRETCH_AND_FREEZE.md) and
latest [WORKLOG](WORKLOG.md) before continuing. Historical details and receipts
remain in those reports; do not rehash old receipts onto new inputs.

## Qualification stopping rule — latest user direction

Avoid a repeated screen/route/GDS loop. Diagnostic47950474343 has completed:
screen passes, extracted capacitance fails. No current physical run is active.
Do not dispatch speculative or duplicate physical trials. Any successor needs
the preceding result, a specific diagnosed cause, one proposed change and an
explicit pass/fail comparison. Infrastructure failures provide no design result.

The Phase3 GDS remains valid for its exact historical source. Current required
changes are the confirmed RX framing fix, isolated maximum-run BITSYNC fix and
the measured SRAM capacitance repair still being investigated. These are the
known blockers, not a guarantee that verification cannot expose another bug.
Optional hardware improvements remain held.

Diagnose the physical issue now, then finish all applicable RTL-level proofs,
boundary regressions and coverage review before selecting the final official
freeze candidate. Qualification of intermediate revisions is diagnostic evidence,
not final acceptance. Apply the one-change-per-hardening rule when measuring
changes; do not weaken gates or combine unexplained changes to save a run.
Final acceptance must bind the complete intended RTL/config to extracted timing,
electrical/antenna/DRC/LVS checks, official GDS/precheck and final netlist replays.
Once accepted, freeze physical inputs; documentation, firmware and verification
changes alone do not justify another GDS. A newly confirmed required hardware
fix does require fresh affected verification and physical qualification.

## Physical results and running CI

Full current-layout audit: [physical inventory](reports/phase4_rx_physical_inventory.json)
and [review](reports/PHASE4_RX_OFFICIAL_REVIEW.md). Rechecked35 required zero
metrics, all10 prechecks, all-corner STA diagnostics and routed connectivity.
No additional measured physical blocker beyond SRAM output capacitance. All75
unannotated drivers per corner are unused ena plus74 no-load clock-load outputs;
the sole disconnected pin is unused ena. BITSYNC qualification is still pending.
Do not transfer these results onto a changed route or treat reviewed Magic/IR
scope limits as newly completed silicon checks.

D-208 successor is running from measured geometry, not another cap-margin
sweep: [SRAM output diagnosis](reports/phase4_sram_output_geometry.json) finds
one sink181.107um away,348.4um routed wire and0.0641921pFwire cap before pin
load. Test native max-wire200→100 alone, keeping stock cap margin10. Variant
rx-wire100 adds a read-only geometry report; output15 must measure<=125um before
routing, as well as every existing strict screen gate. Probe validated against
the failed ODB. All755 helper tests pass. Production config/RTL unchanged.
Run47979665871 is bound to fa59a19c; it has completed source/artifact/PDK setup
and is installing the native engine at the latest check. Commits7e9b304c(tools),
39de86d9(auxiliary CI) and fa59a19c(diagnosis) are published. No duplicate trial
or official GDS was launched. Next dependency is this run's measured first-hop
and strict screen result; native DRT follows automatically only if both pass.

Latest review: [margin40 evidence](reports/phase4_cap_margin40_review.json).
Fresh screen gates pass, prior overflow0 and routeDRC0. Extracted STA still
finds one cap violation per corner at SRAM A_DOUT15. Native repair receives40,
but repaired and detailed-routed NL/PNL/ODB hashes exactly equal original47890149285.
Do not launch another margin-only trial. Diagnose the unchanged macro connection
before choosing a successor. Latest unit/functional/lint/test/docs and independent
helper-tests are green. Six failed cold-I2C jobs reject changed historical
dependencies; repo-audit rejects unqualified RX. No current qualification CI is
active; two empty October7 queued records are historical, not current work.

| Run | State at handoff | Meaning |
|---|---|---|
| Official GDS 47890149285 | All four jobs green | Exact RX-fix source; hardening 2 h 11 min 45 s |
| Strict timing audit 47935229367 | Failed | Only SRAM A_DOUT15 capacitance, one per corner |
| Netlist replay 47935235035 | All 5 groups and aggregate green; 28 selected cases pass | Independently accepted exact-netlist functional evidence |
|100M campaign 47890247672 | All 20 shards and aggregate green; 100M clocks, 0 divergences | Independently accepted L2 gate |
| Protocol replay 47946064978 | All four groups and aggregate green | Complementary 22-protocol exact-netlist suite; raw independent acceptance still pending |
| D-207 capacitance trial 47949396058 | Failed before physical repair | Missing CLI output directory; helper corrected and tested for relaunch |
| Corrected D-207 trial 47950474343 | Screen passes; extracted cap fails | Margin40 applied; repaired/routed outputs identical to original; reject as remedy |
| D-208 wire100 trial 47979665871 | Running, native engine installation at latest check | Single max-wire target; first-hop geometry and all strict gates precede DRT |

[Official review](reports/PHASE4_RX_OFFICIAL_REVIEW.md) binds source, final
metrics and audit. Slow functional setup reserve is+0.943080 ns; fast hold is
+0.146058 ns. Fast SRAM output load is0.067248 pF against0.064000 pF. Capacitance
was0 before routing and1 after extraction; previous accepted main had0.
Do not call this strict zero-electrical acceptance or waive the limit.
D-207's isolated GRT cap-repair margin10→40 is now measured and rejected as
ineffective. No production physical configuration or official workflow changed.

Current priority is physical blockers first, per the latest user instruction.
The D-207 pinned native repair/screen/conditional-route diagnostic is prepared
in `scripts/ci/rx_cap_margin_trial.py` and its separate workflow. Dispatch the
already registered project-owned `status-merge-screen.yaml` on this branch
with `variant=rx-cap-margin40`; it calls the new reusable workflow, bypassing
the historical dev4 screen. All fresh screen gates must pass before routing.
The extracted log parser rejects the real existing capacitance failure at all
three corners. Full maintained helper suite now746/746 passes. The measured
trial failed extracted capacitance. Do not claim either physical blocker
resolved until the exact revised design passes fresh qualification.

The user explicitly authorized commits/pushes and launch after reviewing this
trial, overriding the supplied AGENTS Git restriction for this work. The grouped
publication/launch commands are retained for reproducibility:

```bash
git add scripts/ci/rx_cap_margin_trial.py scripts/ci/test_rx_cap_margin_trial.py
git commit -m "tools: screen native RX capacitance repair"
git add .github/workflows/rx-cap-margin-trial.yaml .github/workflows/status-merge-screen.yaml
git commit -m "ci: add pinned capacitance repair trial"
git add docs/DECISIONS.md docs/HANDOFF.md docs/WORKLOG.md
git commit -m "docs: record physical blocker priorities"
git push origin HEAD:fix/rx-event-phase-reset
gh workflow run status-merge-screen.yaml --ref fix/rx-event-phase-reset -f variant=rx-cap-margin40
```

Published tool/CI/docs commits are347c348b,03e152b9,a0721bfc. Trial47949396058
is bound to a0721bfc and the unchanged physical sourceb5909a01. Its failure was
an invocation-directory bug, not physical evidence. Main remains unchanged. All746 helper
tests passed again in9.17s before this publication. Next is to inspect the trial
screen and, if admitted, its fresh extracted results before adopting a config.

Invocation fix6f77228e and reviewea145d4f are published. Replacement trial
47950474343 is queued on ea145d4f. All746 helper tests pass in9.54s, including
the real CLI empty-directory prerequisite and reuse rejection. Latest completed
repo-audit helper-tests47949396276 are green; its source-qualification job remains
correctly rejecting. Do not rerun the obsolete47949396058 revision.

Candidate unit, functional, test, lint and docs CI passed at b5909a01.
Formal channels/reaction-isolation jobs passed in47890149320, with raw
source/log/witness acceptance in `phase4_rx_reaction_isolation_acceptance.json`.
Other I2C formal jobs reject changed historical parent hashes; repo-audit rejects
`Changed qualified physical input: src/trw_pin_rx.v`. Those guards stay strict. The independent helper-test job uses immutable
positive fixtures; all724 helper tests pass locally. The actual candidate verifier
still rejects RX, and an explicit changed-RX unit control checks that behavior.

## New functional blocker: maximum BITSYNC flag run

Both simulators reproduce P27 flag-framing failure at legal STUFF_N=15, in both
orders. Lower7/14 controls pass. See [D-206 candidate review](reports/PHASE4_BS_FLAG_BOUNDARY.md),
BUGS and the tracked `reports/patches/bs_flag_max_run.patch`.

The candidate is isolated in `build/bs-flag-candidate/src`: current RX fix plus
one BITSYNC expression, s_due qualified with !f6. Production `src/` is unchanged.
It passes 117/117 on each native simulator and all four existing qualified
full/lean native-unit safety/cover tasks. The separate flag-decision safety
proof, both N15 flag/abort covers and actual old-expression/bad-flag-reset fault
controls pass. Preserve earlier timeouts as non-acceptance research history.
Physical qualification remains required before adoption. Finish the boundary
review before choosing another hardware revision for hardening.

## Verification completed on the RX candidate

- Expanded RX regression93/93 under full/lean Icarus and Verilator; all33
  event/sample cases fail on old lean RTL. Framing-bound unbounded safety,
  covers and two real controls pass. Strict top lint and25 L3/EEPROM cases pass.
- [Restricted RX correspondence](reports/PHASE4_RX_FIX_CONTEXT.md): unbounded
  no-reset and stable-B LINKED_RX/SAMPLE0 profiles, covers and actual relaxed
  counterexamples pass. The default UART115200/8N1 and mode0 SPI conditional
  logical scopes carry through the no-reset profile after checking actual images
  and every other dependency. Wider settings and I2C are not automatically carried.
- Fresh native wire-RX and ACK TX/RX lemmas pass safety, covers and actual fault
  controls. Separate receipts: `phase4_fixed_i2c_wire_rx.json` and
  `phase4_fixed_i2c_ack_rx.json`. Full I2C memory/warm/later transaction
  composition remains open; no complete L5b or compiler-composition flag is set.
- Current-source native-L1 research passes its 32-step base but times out
  induction at 300 s. Depth1 additionally encounters solver witness-export sort
  ERROR. Maintained diagnostic: `scripts/formal_i2c_native_read_candidate.py`;
  outputs under `build/formal_i2c_native_read_candidate*`. No acceptance.

## Fresh coverage

[Combined receipt](reports/phase4_fixed_combined_coverage.json):985/988 lines
(99.70%) and192 passing case identities. Chip results combine52 original passes
with 3 verified capture retries; the original missing-cache failures are retained.
The first isolated worktree lacked its pinned capture cache, now restored and
hash-verified. This is not a single all-green55-case invocation.

| Scope | Original zero directions | Exercised | Checked explanations | Unresolved |
|---|---:|---:|---:|---:|
| Full pin |1473|1395|55|23|
| Lean pin |1395|580|815|0|
| Host |694|422|272|0|
| Pad owner |17|1|16|0|
| Lane |677|672|5|0|
| Chip native groups |3801|1566|789|1446|

Exact inventories and initialization observations are retained. No component hit
is transferred to chip instances; each wildcard record is counted once.
See [pin review](reports/PHASE4_FIXED_PIN_REVIEW.md) and
`reports/phase4_fixed_components.json`. Eighteen queue/status cases pass on
both simulators; the separate maximum-run failing regression is not accepted
as passing coverage. Both chip config/lane/tap runs pass 3/3 with checked collectors.
The separate project functional workflow includes the new completed-transfer
and queue cases; official template jobs remain unchanged.

## Reproduce and continue

From this worktree use the main project venv and append the CAD Suite:

```sh
source /home/younix/protocol-emulator-asic/.venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_capture_retry_review.py
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_fixed_pin_review.py
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_fixed_component_review.py
PYTHONPATH=scripts/ci:tools python scripts/ci/phase4_bs_flag_candidate_review.py
```

These reviewers require the source-bound raw XML/log/DAT/collectors in ignored
`build/phase4-fixed-coverage/` and the staged candidate. Another clone must
regenerate them or obtain matching CI artifacts; Git intentionally contains
summaries/hashes rather than raw logs/build output. A new clone needs its own
venv from `scripts/setup_venv.sh`. Restricted RX proof in a shallow clone must
fetch immutable5f61c59e first; the separate formal job does so explicitly.

Gate replay uses Icarus13, its matching UDP models and PDK. Stock Icarus12 is
invalid for those gate cells (BUGS1). Sigrok must run normally; missing or empty
decoding remains a failure. Do not overwrite the historical qualified receipts.

Next actions:

1. L2 and 28-case netlist replay aggregates have been reviewed and recorded in
   `phase4_rx_lockstep_47890247672.json` and `phase4_rx_netlist_replay_47935235035.json`.
   Retain exact source bindings; the later BITSYNC patch is not included.
2. Finish the BITSYNC control/boundary audit; decide its adoption only with
   affected proof/regression and fresh physical qualification.
3. Investigate the extracted SRAM capacitance with unchanged gates. D-207 is a
   proposed native repair target, not a measured fix or a changed constraint.
4. Continue I2C L1 composition and full/chip coverage. The matrix also needs
   actual1MHz controller arbitration and native/qualified SPI-flash maximum-rate
   reconciliation; PERIOD labels alone are not measured bus speeds.
5. Once verification closes, select the actual freeze revision, require all
   listed CI/Basys3 and strict official physical acceptance on it, then publish
   freeze-rtl/release/viewer. Do not start Phase 5 or claim final freeze now.

No monitor or automatic workflow-launch daemon is installed. Only explicitly
started test/proof commands and the listed remote workflows may be running.
