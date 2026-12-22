# Maintainer records

- [Handoff](HANDOFF.md) tracks current release and submission work.
- [Phase plans](design/phases/) and [summaries](summaries/README.md) record acceptance criteria and outcomes.
- [Decisions](DECISIONS.md) records design choices and approvals.
- [Bug ledger](BUGS.md) records failures, root causes and follow-up checks.
- [Worklog](WORKLOG.md) is the chronological session record.
- [Qualified baseline](BASELINE.md), [claims](CLAIMS.md) and [evidence index](reports/README.md) preserve the source revisions and scope of accepted results.
- [Archive guide](archive/README.md) locates retired experiments.

## Source paths and published evidence

The reader guides follow the chip lifecycle. Keep path-dependent
inputs where their tools expect them.

| Area | Maintained paths |
| --- | --- |
| Architecture and encodings | `docs/design/`, `spec/tripwire.yaml` |
| Toolchain | `tools/`, with Python imports rooted at that directory |
| Hardware | `src/`, `macro/`, and `info.yaml` as listed by the Tiny Tapeout flow |
| Verification | `test/`, `test_internal/`, `formal/`, and the runners in `scripts/` |
| Board builds | `fpga/` and its build scripts |
| Firmware | `programs/`, compiled and loaded by name in test fixtures |
| Release evidence | `docs/reports/` with exact source paths, hashes and run IDs |

The [historical report index](reports/HISTORICAL_INDEX.md) keeps older
investigations discoverable. Reports retain their original paths so
published URLs, proof receipts and source manifests can still find
them. Use the [reader index](README.md) for the current guides.
