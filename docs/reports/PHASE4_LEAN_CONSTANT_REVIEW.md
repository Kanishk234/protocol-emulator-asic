# Lean pin-unit constant review

This source-derived review explains **695 of the 1,395 recorded zero direction
counters** in the integrated `FULL=0` pin-unit baseline. It leaves **700
unresolved**. All 4,404 original direction counters and their hit counts remain
unchanged. This is classification, not new test execution or a formal proof.

| Explanation | Zero directions |
|---|---:|
| Masked optional-field views | 524 |
| Explicit no-BITSYNC output assignments | 62 |
| Disabled cached-feature flags | 10 |
| Combinational consequences of disabled features | 99 |
| Unresolved | 700 |

The [receipt](phase4_lean_constant_review.json) binds the raw baseline, reviewed
source files, harness and generated configuration definitions. The reviewer:

- Reconstructs the core field mask from the generated specification and checks
  it against the RTL mask. In `FULL=0`, optional fields are not stored; their
  configuration outputs have explicit zero assignments. Each classified unit
  field must directly select its declared configuration slice.
- Checks the integrated configuration/unit/TX connections and the literal
  `g_nobs` branch. Only its fifteen explicitly tied-off outputs are classified.
- Checks exact expressions for fourteen TX and three unit combinational views.
  FULL gates disable PULSE and carrier qualifiers. Masked symbol fields force
  the selected pulse lengths/first level to zero and `p_t2one` to one. Those
  constants also disable pulse action qualifiers and the cached carrier phase
  expression. The disabled BITSYNC flag, literal SE0 output and FULL-gated
  next-mode predictor establish the three unit views. Their original zero
  directions total 99; no sequential timer or state is credited from this chain.
- Requires the exact lean hierarchy and parameter pages. Full-unit, chip,
  vendor and wildcard identities do not inherit these explanations.

Timers and other state are not assumed constant merely because a feature is
absent. The classifier leaves those points unresolved, as well as all RX and
other unreviewed signals. The lean review and overall Phase 4 coverage gate
remain open. No RTL, physical configuration, workflow or acceptance threshold
changed.

Twenty-three tests pass, checking widths, mask agreement, source connections,
context boundaries and refusal to classify dynamic state. Negative controls
remove FULL gates, change a symbol operand or output expression, alter a default
parameter and disconnect the next-mode gate. They must invalidate the review.
No new simulation campaign was needed. The earlier 280-test helper/model result
is historical; this extension's complete regression is recorded separately.

The original raw baseline was restored from the user's archive and checked
against its committed hash before rerunning the reviewer. Its raw SHA256 remains
`468190dbc634dda9373ba966da2fb6af5620b370cc604877e7c512192dea53da`.
The original 4,404 direction records, 1,395 zero directions and all hit values
are preserved. The remaining 700 zeros are TX 357, RX 166, unit 95,
configuration 58 and I/O 24. Source explanations are not new observed hits.

Use the project venv and retained local baseline:

```sh
python scripts/ci/phase4_lean_constant_review.py
```

The tool needs `build/phase4-coverage/{combined-report.json,pin-lean.dat}`.
For raw data from another workspace, `--recorded-source-root` names its original
absolute source root without changing the raw file or its hash. These retained
raw baselines are not committed to Git. Output is
`build/phase4-lean-constant-review.json`.
