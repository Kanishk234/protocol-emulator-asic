# Maintainer records

- [Handoff](HANDOFF.md) tracks current release and submission work.
- [Phase plans](design/phases/) and [summaries](summaries/README.md) record acceptance criteria and outcomes.
- [Decisions](DECISIONS.md) records design choices and approvals.
- [Bug ledger](BUGS.md) records failures, root causes and follow-up checks.
- [Worklog](WORKLOG.md) is the chronological session record.
- [Qualified baseline](BASELINE.md), [claims](CLAIMS.md) and [evidence index](reports/README.md) preserve the source revisions and scope of accepted results.
- [Archive guide](archive/README.md) locates retired experiments.

## Source paths and published evidence

| Area | Implementation and reference files |
| --- | --- |
| Architecture | `architecture/` contains the encoding specification and overview. `docs/design/` retains the detailed contract. |
| Toolchain | `toolchain/` contains the compiler, independent model, host API and reference peers. |
| RTL | `src/` holds the qualified Verilog and Tiny Tapeout configuration. |
| Verification | `verification/` holds the internal simulation harnesses, formal properties and vendor fixtures. `test/` remains the Tiny Tapeout top-port harness. |
| Physical design | `physical/` holds the ASIC guide and local gate-level tools. `src/`, `macro/` and `info.yaml` retain the official flow inputs. |
| Board builds | `fpga/` holds the build tools, board constraints and wrappers. |
| Firmware | `protocols/` holds the programs, recipes and support matrix. |
| Release evidence | `docs/reports/` preserves exact source paths, hashes and run IDs. |

The old `spec`, `tools`, `programs`, `test_internal` and `formal`
names are symbolic links for existing scripts and workflow commands.
Use a Linux or WSL checkout that preserves Git symlinks. The earlier
tagged trees retain their original layout.

The [historical report index](reports/HISTORICAL_INDEX.md) keeps older
investigations discoverable. Reports retain their original paths so
published URLs, proof receipts and source manifests can still find
them. Use the [reader index](README.md) for the current guides.
