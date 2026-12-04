# Repository review before Phase 4

Reviewed main at `49c6f11` after Phase 3 qualification. The starting tree had
541 tracked files, including 69 Markdown documents under `docs/`. The main
problems were stale facts and poor separation of accepted results from history.

## Findings and changes

| Finding | Change |
|---|---|
| The introduction described every response as exactly seven clocks and used an extended kitchen analogy | Rewrote [How it works](../HOW_IT_WORKS.md) in direct language. Timing now names scheduling, output-availability and program assumptions |
| The documentation map still called Phase 3 upcoming and pointed to older qualification | Replaced [the map](../README.md), updated summaries and connected readers to current main receipts |
| Protocol documentation cited old runs and left a completed decoder gate open | Updated [the scenario matrix](../PROTOCOL_SUPPORT.md) to the main 22-case and 28-case receipts, with case identifiers and scope |
| The physical-flow guide mixed current settings, smoke-project tasks, obsolete FPGA plans and historical fallback advice | Rewrote [physical design and CI](../design/PHYSICAL_DESIGN_AND_CI.md) around the actual qualified config, implemented FPGA path and unchanged freeze requirements |
| The local GL helper defaults to the older Phase 2 PDK, while the README implied automatic current-model selection | The [development guide](../DEVELOPMENT.md) now shows the current PDK override and explains how to select another submission's models |
| The model README still said encodings were hand-written until the generator existed | Updated [the package guide](../../tools/tripsim/README.md) to generated encodings, current modules and model limits |
| Readers could mistake a 681-line experiment diary for current instructions | Added [an evidence index](README.md), a diary status note and reading guides for the ledgers |
| Recent prose retained the candidate's 180-file count although the main replay receipt contains 185 entries | Corrected the prose from the actual receipt; validation already iterated all entries |
| Qualification checks were compressed into long statements | Reformatted the two repository/qualification audit helpers without changing their Python ASTs |

The README's workflow badge bar is preserved. New readers can follow the root
README to the introduction, development guide, protocol matrix and current
evidence. Maintainers have a [script map](../../scripts/README.md) that separates
routine tools, formal entry points and retained diagnostics.

## What stayed in place

The qualified RTL, physical config, macro views, encodings, firmware and
executable compiler/model/test sources retain their behavior and paths.
Historical qualification receipts and vendor provenance remain unchanged.
The architecture and ISA contract were not rewritten or relaxed.

The 28 files under `spikes/` include fixtures used by the qualifier, staging
tests and status-queue proofs. They are explained rather than removed as
apparently unused clutter. The earlier experiment archive remains at its
existing immutable reference. Local build output and caches are ignored and
were not deleted during this review.

No official workflow file, dependency pin or acceptance gate changed. No
hardware or GDS run was introduced by cleanup. Phase 4 verification requirements
are unchanged and have not been marked complete.

## Evidence and provenance

- All 36 qualified physical-input hashes still match.
- All four official workflow hashes still match.
- Two entries in the 185-file main replay inventory changed: `programs/README.md`
  and `tools/tripsim/README.md`. Both edits are documentation-only. Every
  non-document replay input is unchanged. Existing run receipts retain the
  original source hashes; no fresh replay is claimed for this cleanup.
- The two reformatted audit helpers have identical parsed ASTs before/after.
  Their predicates, constants, outputs and control flow are unchanged.
- All 103 CI helper tests pass, including qualification-rejection controls.
- Repository audit passes: physical inputs, official jobs, source lists,
  generated encodings, links and vendor provenance.
- The documented UART compile command and CLI help command execute successfully.
- Local Markdown file links and heading targets in the changed reading path
  are checked separately. [The validation receipt](repository_review_20261204.json)
  records counts and before/after helper hashes.

The contract remains a technical reference. The worklog, decisions and bug ledger
retain historical proposals, failures and earlier pending states; their new
reading notes point to accepted current results. Documentation polish does not
turn those older results into current qualification or silicon measurements.
