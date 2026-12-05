# Lean pin-unit constant review

This source-derived review explains **596 of the 1,395 recorded zero direction
counters** in the integrated `FULL=0` pin-unit baseline. It leaves **799
unresolved**. All 4,404 original direction counters and their hit counts remain
unchanged. This is classification, not new test execution or a formal proof.

| Explanation | Zero directions |
|---|---:|
| Masked optional-field views | 524 |
| Explicit no-BITSYNC output assignments | 62 |
| Disabled cached-feature flags | 10 |
| Unresolved | 799 |

The [receipt](phase4_lean_constant_review.json) binds the raw baseline, reviewed
source files, harness and generated configuration definitions. The reviewer:

- Reconstructs the core field mask from the generated specification and checks
  it against the RTL mask. In `FULL=0`, optional fields are not stored; their
  configuration outputs have explicit zero assignments. Each classified unit
  field must directly select its declared configuration slice.
- Checks the integrated configuration/unit/TX connections and the literal
  `g_nobs` branch. Only its fifteen explicitly tied-off outputs are classified.
- Requires the exact lean hierarchy and parameter pages. Full-unit, chip,
  vendor and wildcard identities do not inherit these explanations.

Timers and other state are not assumed constant merely because a feature is
absent. The classifier leaves those points unresolved, as well as all RX and
other unreviewed signals. The lean review and overall Phase 4 coverage gate
remain open. No RTL, physical configuration, workflow or acceptance threshold
changed.

Ten tests check widths, mask agreement, source connections, context boundaries
and refusal to classify dynamic state. The full helper/model regression passes
280 tests. No new simulation campaign was needed.

Use the project venv and retained local baseline:

```sh
python scripts/ci/phase4_lean_constant_review.py
```

The tool needs `build/phase4-coverage/{combined-report.json,pin-lean.dat}`.
For raw data from another workspace, `--recorded-source-root` names its original
absolute source root without changing the raw file or its hash. These retained
raw baselines are not committed to Git. Output is
`build/phase4-lean-constant-review.json`.
