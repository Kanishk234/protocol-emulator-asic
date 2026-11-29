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
