# PDForge worklog

## 2026-11-28 — Bootstrap through remote validation preparation

Authorized workspace verified: `/home/younix/tripwire-autonomous-pd`, branch
`autonomous-pd`, initial HEAD `5676299a48adb2a1e4848ff7568a991e79bfb82f`.
Initial dirty inventory: only user-supplied `pdforge/bootstrap/` documents.
Read START, DESIGN, PLAYBOOK, RESEARCH in full; inspected engineering contracts,
current Phase 3 checklist, decisions/bugs/worklog, existing screen scripts and
workflow upload formats. No production hardware/config/official job changed.
Created local `.venv` without installing packages; PDForge uses stdlib.

Implemented core evidence/parser/diagnostics, knowledge index, durable controller,
roles/review, bounded supervisor, safe copies/unpack, backend contracts, CLI and
13-category synthetic benchmark. `python -m unittest discover -s pdforge/tests -q`
passed 30 tests. `doctor` and `benchmark` executed; raw output in ignored `.local`.
Local Yosys exists at `~/oss-cad-suite/bin/yosys` (0.66+179, e74db6dea), absent from
PATH; pinned OpenROAD/LibreLane not verified locally. This does not block remote
architecture. Network namespaces available, filesystem sandbox unqualified.

User explicitly superseded no-commit/push/remote restrictions for PDForge branches.
Read-only GitHub inspection shows active developer branch `efpga`; no runs touched.
Existing unit/test/formal/etc run on all pushes. Added token-scoped validation to
our existing non-template repo-audit workflow, with five-minute timeout, branch
restriction and non-cancelling branch concurrency; normal audit preserved. Publish
with `[skip ci]`, then dispatch only the token-specific validation mode. Initial
remote evidence and historical SE0 download still pending at this checkpoint.

Next: finish historical replay, publish scoped infrastructure/CI changes, execute
one inexpensive budgeted remote validation, download and verify its artifacts,
record actual run and limitations. No full EDA/qualification run justified yet.

## 2026-11-28 — Integrated controller, real backends and physical report reasoning

Implemented 61 passing local tests covering typed diagnosis/roles, source-bound
remote ownership, budgets and overrun stopping, stage dependencies, single-change
copies, safe archives, mock checkpoint equality, independent review, async results,
collateral rejection, oscillation and idempotent offline campaigns. The benchmark
classifies 13 distinct synthetic metric failures and tests anti-loop/recovery in
all 13 categories; it makes no real closure or first-attempt claim.

Published PDForge only on autonomous-pd using [skip ci]. The approval reviewer
initially applied the old no-commit instruction, then accepted the explicit later
user override after branch/protected-input scope checks. No workaround was used.
Real runs 46185303133 and 46207753425 passed (30 and 53 tests); artifacts were
retrieved, SHA-256/source/run/attempt/token verified and accepted into the ledger.
No other developer's run was cancelled; no official flow was triggered or changed.

Downloaded historical SE0 official and screen archives, verifying GitHub digests.
Known-label replay reproduced 52 failing endpoints, -1.437336 ns worst setup,
-19.197251 ns observed negative endpoint sum, one common launch and 152 transitions.
Verified screen engine pins and all 35 candidate-input hashes. Paired replay found
the exact ordered path and -4.072649 ns slack delta: +4.401043 ns arrival versus
+0.328395 ns required time. Largest data increments match documented _25163_/Y,
_25147_/Y and _25040_/Y. Reused existing frontier parser rather than its gate logic.
Full official source-map equivalence and parasitic causal attribution remain open.

Optional native smoke passed with Yosys 0.66+179/e74db6dea: fixed toy counter, ten
generic cells, no PDK/timing/physical qualification. Real Codex diagnostic ran with
execution tools disabled, isolated credentials/state and bounded resources. Two
initial failures (SIGXFSZ, token exhaustion) were retained, diagnosed and corrected;
successful invocations reported explicit unknowns and valid citations. The final
provenance-bound invocation used 12,354 input + 174 output tokens. The network
adapter now restricts inputs to registered public synthetic fixtures, preserving
bootstrap's no-chip-upload rule. Mock/manual five-role roundtable is implemented;
full autonomous chip proposal engineering is not validated.

Seven pinned references and six validated skills were packaged. Public fetch
conformance and existing qualified-input/promotion audits passed. Root physical
inputs/spec/macro/official GDS remain unchanged. Final source conformance and
scoped root worklog/evidence publication are next; no milestone/phase was falsely
ticked. See MIGRATION for the remaining production autonomy work.

## 2026-11-28 — Final source conformance and handoff

Source freeze 044ef08f5ecb1e28a501c264a36cccb99f878584 passed GitHub Actions run
46209094438 with all 61 tests. Controller downloaded and verified the archive,
source/config/fixture manifest, actor/run/attempt/token identities and result hashes,
then marked the experiment completed with physical_qualified=false. Receipt hash:
5d4a991df78db77ee4725de392bff779f5c4f5a7071830adc5e67ecadee3065e.
Executable/config/fixture identity:
8768eb98743726185ea599887230e36a18948cf3a1fde1bdc7ae47870dd00e5d.

Rechecked all initial physical-input hashes: unchanged. Reused qualified-input and
promotion audits again: passed, no new official signoff asserted. No original
worktree, main, other developer branch, production RTL/config/spec/macro or official
GDS job was changed. Only the dedicated branch and the existing non-template
repo-audit workflow's token-specific validation mode were published. All three
remote experiments were inexpensive infrastructure checks; no full physical run
was launched, no other run was cancelled, and no TRIPWIRE phase box was ticked.

Persistent operation: source .venv/bin/activate; python -m pdforge run-mock
pdforge/examples/mock-campaign.json. Read README for all JSON CLI/remote commands;
export/status/resume use ignored local SQLite records. Remaining implementation
and validation are explicitly listed in STATUS and MIGRATION: general physical
provider execution, geometry/SPEF/name mapping, actual native checkpoint reuse,
full independent model proposal engineering under a suitable data policy, and a
family-held-out real closure benchmark. This is infrastructure evidence, not a
claim that the entire production Level 3 roadmap has been achieved.

## 2026-11-29 — Native cloud execution and independent engineering evidence

Pinned OpenROAD GitHub Actions run 46231368701 read the historical 101,579-instance
SE0 database and produced identical clean/resumed DEF hashes. This qualifies only
database roundtrip, not native flow continuation or closure. Real DEF/SPEF joins
and independent public-evidence proposer/reviewer roles are implemented. Selected
isolated pin-I/O case-decoder candidate passed two-state output/next-state
correspondence (4 visible state bits) and a finite 221,184-case / 442,368-observation
four-state matrix. Receipts remain in ignored autonomy-se0-live scratch. No physical
benefit is claimed before measurement. Inner GNU time now meters sandboxed tool
CPU rather than incorrectly measuring only the namespace launcher.

93 local tests passed, including explicit concurrent-retained disk accounting:
ephemeral executor disk is released only on verified terminal receipts, retained
artifact sizes are remeasured, and compute/spend reservations are never refunded.
Legacy campaign policies remain immutable. New campaigns must explicitly select
this stock accounting; the old probe campaign is not silently enlarged. A small
counter clean/resumed global-route job is prepared to validate the actual flow
adapter before expensive chip candidates. User authorization supersedes bootstrap
no-remote/no-commit restrictions on dedicated PDForge branches. Production inputs
and official gates remain unchanged. Actual candidate physical outcomes, native
flow continuation, multi-category closure, matched Codex comparison and fresh
Codex discovery remain outstanding; this is not a completed Level 3 deliverable.

## 2026-11-29 — Actual native flow continuation validated

Run46290628280 at a255cdd5 completed clean RTL-to-global-route and a restart from
STAPrePNR/Floorplan. DEF/netlist/SDC hashes and checked finite metrics matched.
Checkpoint key6290066419d3820a2ebe1f9d3a11395e74c3001824483479880e10edc3957d90.
Fresh three-corner STA repeated twice passed setup/hold/electrical; cumulative
old-corner metrics were deliberately not used as current-stage proof. Runtime
121.132s; measured inner-container CPU23.995s; image/scratch6,506,144,603bytes.
Evidence e6bc8bc06d3843141db23c07b8329975db0d84662b0578babcd7d0572d01364a.
Failures46234341665/46234614103 retained/charged; seeBUGS. No waiver/reset erased
these failures; retry used a separately diagnosed compatibility mechanism.

32 pinned references, ten specialized skills and17 actual native-help commands
are packaged. 112 tests passed. Fresh-session discovery remains to be tested.
Actual historical SE0 agent candidate published ONLY on dedicated branch
pdforge/se0-case-decoder-a255 at38a255eb; main infrastructure branch excludes its
replacementRTL. Candidate experiment19fe6b55-591b-4d63-b757-1e82ba230dcc reserved
90min/2CPU/9GB/$2.25 in /tmp/pdforge-se0-case-decoder-a255/pdforge/.local/se0-campaign.sqlite.
A paired exact baseline is prepared; no physical gain/closure claimed before
actual artifacts. Other developers' workflows and production inputs untouched.

## 2026-11-29 — Native placement/PDN recovery and adoption limits

Exact OCI Nix payload now runs the pinned OpenROAD locally under bwrap, without
Docker/system installation or network. Full OCI metadata overlay preparation
failed three times (absolute paths, virtual root entry, read-only overwrite) and
its family is blocked; no reset or budget enlargement. Read-only native payload
version/operation probes independently succeed. This narrower support is explicit.
Physical controls actually detected/repaired off-site placement and disconnected
power rails. Broad detailed placement changed unrelated cell locations, failed
collateral guards, and triggered a different geometry-derived site snap. Both
minimal placement and native grid regeneration reproduced identical baseline DEF.
Native campaign resume reuses prior verified commands. Original states/failures
remain in native-recovery.sqlite; current one-thread campaign summary is
.local/native-recovery-campaign-1thread.json. No historical closure/model-gain claim.

A fresh installed-wheel Codex session automatically found the project skill,
but its execution transport failed before successful use. The invocation reported
142792input (131968cached) +715output tokens, beyond the32k reservation. Ledger
records overrun and stops future calls; no silent fresh campaign for retries.
Exact Codex0.172 source confirms weighted rollout accounting differs from our
all-input token accounting. Local helper/sandbox probe with private project-local
CODEX_HOME and runtime dirs works; do not blame a permanent external blocker yet.

Real geometry CLI replay passed native inventory agreement for101579 instances,
380 selected signal nets,432 failing-cone instances and all selected SPEF networks.
Source inventory and wheel building now prune .local before traversal, avoiding
175k-file native-cache scans. Compile checks exclude .local; broad compileall
incorrectly visited third-party Nix sources once and is not a project test failure.
117 local tests pass. Native controls and resource-boundary tests added; actual
historical fanout artifact44801334512 downloaded/verified and native exact-library
preflight reproduced _25615_/Y limit8 fanout9. A bounded electrical ECO is running;
all-corner/routing/equivalence gates remain outstanding. Cloud SE0 candidate
46290933336 remains active on dedicated experimental branch38a255eb.

## 2026-11-29 — historical electrical/antenna recovery and clean integration

Fresh native three-corner before/after audit passed for the final historical
root-mode repair. Fanout1→0; intermediate antenna collateral0→1 rejected and
recovered to0 using one passive diode. Slow functional setup0.917259→0.926589 ns;
fast hold0.125274→0.128613 ns. All final slew/cap/fanout/antenna counts are0.
Native structural refinement preserved43,190 original cells/221,376 pins/45 ports
modulo one identity buffer and one passive diode, checked against all three
Liberty models. Evidence0087620d92ae62f48d4065c182de07842fe675f238b13e4ba792bf799afde1ee;
corner audit798ea6a5d9038630ebc07289aa65ad2084ad41779d96f43aa8c684a4506034e4.
Summary: pdforge/reports/historical-fanout-recovery.json. Full exclusion-policy,
repeated final screen, detailed-route/extracted/DRC/LVS qualification remain open;
no autonomous model-superiority claim. A redundant audit was refused by the
fingerprint guard before execution; no nonce/renaming override was used.

Integration-only diff applies cleanly to main revision1e3dc667120bbbe54f521e7da0ca4a39bd607d0a
in /tmp/pdforge-integration-1e3dc667 on dedicated pdforge/integration-1e3dc667.
Offline wheel install and installed CLI doctor/mock-resume pass;128 tests pass
after fixing first-use agent output-directory creation. The first clean test
correctly exposed3 directory-dependent errors; fixes use an empty temporary
workspace regression. Source and installed skill discovery require no local EDA.
Native snapshot/proof CLI is reusable and caches verified terminal evidence.
First snapshot attempt could not start namespaces in the default sandbox;
CPU was unknown, corrected in the ledger, and no reservation was refunded.
Authorized namespace execution passed. No production RTL, physical config,
official gates, main, other developer branch, or phase checklist changed.
Next: ingest the active full-chip candidate/baseline, enforce campaign budgets,
and measure whether agent-selected changes improve real engineering outcomes.
