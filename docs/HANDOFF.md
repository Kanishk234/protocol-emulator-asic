# Project status

The current release is [v1.1.0](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0). It passed the official ASIC flow and [runs on a PYNQ-Z2 board](../fpga/pynq-z2/RESULTS.md). The [write-up](../writeup/README.md) describes it. The paragraph below records the earlier v1.0 release.

The published [v1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.0) points to commit `6e0462ef`. It passed the official ASIC flow, the full-design Basys 3 build, and a clean-clone regression. The published layout matches the release artifacts. The FPGA result is a bitstream build and timing check.

## Submission work

- **Independent setup.** A second computer reproduced the release with AI assistance and a local no-sudo tool setup. That setup was undocumented at the time, so the README-only checklist item is still open. The review and its environment findings are in the [release report](reports/PHASE6_RELEASE_CANDIDATE.md#independent-reproduction).
- **Competition submission.** Submit the release through the organizer’s process and save the confirmation. The [Phase 6 checklist](design/phases/PHASE6_SUBMISSION.md) tracks the remaining items.

Use the [qualified baseline](BASELINE.md) for source revisions and run IDs, and the [verification guide](guides/verification.md) for the limits of the evidence.

The [December development checkpoints](https://github.com/Kanishk234/protocol-emulator-asic/blob/2c6adc607ecc5760a6e2ca08ae943ab44375179e/docs/HANDOFF.md#historical-checkpoints) preserve the earlier proof, coverage, and physical design investigations with their original commands and status notes.
