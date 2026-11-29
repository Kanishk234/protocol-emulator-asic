# PDForge infrastructure bugs

These concern infrastructure only. No TRIPWIRE hardware bug was repaired.

- **PDB-001 — Supervisor file limit killed Codex startup.** The first real CLI
  smoke exited with SIGXFSZ because the 64 KiB stdout retention limit was also
  used as RLIMIT_FSIZE for runtime databases. Added separate file and scratch-disk
  limits; CLI state/authentication is copied into private scratch and credentials
  removed after invocation. The initial failed probe inherited the normal Codex
  state home; later invocations use isolated CODEX_HOME. No global configuration
  was edited. Caught by the real CLI smoke; covered by supervisor disk-limit and
  agent isolation/nonzero-exit tests, plus a successful corrected CLI invocation.
- **PDB-002 — Context overhead exceeded the initial agent token reservation.**
  The CLI emitted a diagnostic but exited nonzero with `budget reached`. PDForge
  correctly rejected it. Raised only the separately budgeted test's token limit
  after inspecting this evidence; the 32k test succeeded and reported 12,538
  total input/output tokens. Covered by tests that reject nonzero exit even when
  a structured output file exists. Do not claim a failed diagnostic is accepted.
- **PDB-003 — Generic GitHub dry-run plan named the physical screen for a static
  infrastructure proposal.** Actual dispatch already used the validation bridge.
  Corrected planning to show the matching repo-audit validation workflow for
  static jobs; physical screen dispatch remains disabled.
- **PDB-004 — Naive category triage counted intermediate routing DRC as a final
  failure.** Final metrics can contain both iteration errors and a clean final
  count. Preserve iteration dimensions and exclude those rows from final-failure
  classification. Covered by `test_final_vs_transient_metric`.

An initial hand-entered incorrect full Git revision was rejected before remote
submission. This was an operator input error, not bypassed; the failed attempt
and corrected dispatch remain in the campaign ledger.
