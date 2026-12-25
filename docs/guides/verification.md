# Verification

We check how released firmware behaves at TRIPWIRE's pins, then use internal
tests and formal properties to check why it behaves that way. The model and
RTL are separate implementations of the architecture. Protocol peers and
sigrok decoders provide independent checks on selected waveforms.

| Check | What it covers | Where to start |
| --- | --- | --- |
| Model and compiler | Program behavior, encodings and compiler diagnostics | [Development guide](../DEVELOPMENT.md#choose-the-right-check) |
| Top-port simulation | Firmware load over host SPI and UART, SPI and I²C traffic at the chip pins | [test/](../../test/README.md) |
| Internal simulation | Individual blocks, SRAM scheduling, recovery and extended whole-chip traffic | [test_internal/](../../test_internal/README.md) |
| Formal | Stated scheduling, isolation and program-specific properties under documented premises | [Verification plan](../design/VERIFICATION.md), [program proof receipt](../reports/phase4_l5b_combined_ci_1412f52b.json), [formal source map](../../formal/README.md) |
| Coverage and mutation | Which code directions were exercised or explained and which injected faults the tests detected | [Coverage receipt](../reports/phase4_coverage_closure.json), [mutation report](../reports/PHASE5_MUTATION.md) |
| Hardened ASIC | Top-port tests on the released netlist and static timing checks on the extracted design | [v1.1.0 official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189), [v1.0 qualification](../reports/PHASE6_RELEASE_CANDIDATE.md) |

The [verification report](../reports/VERIFICATION_REPORT.md) summarizes the
numbers and methods. The [protocol matrix](protocols.md) records the
behavior and configuration behind each demo. The [evidence index](../reports/README.md)
links to exact inputs and receipts.

## Limits

- Full typical-corner timing annotation remains unverified. The available
  simulators could apply only part of the official timing file. Functional
  gate-level tests and static timing signoff passed. [SDF replay audit](../reports/PHASE5_SDF_REPLAY.md)
- v1.1.0 includes the correction for the BITSYNC flag and abort priority
  issue reproduced at `STUFF_N=15`. The directed regression covers both
  bit orders and valid frames after flag or abort handling. [Directed regression and scope](../reports/BITSYNC_FLAG_PRIORITY_CURRENT_MAIN.md) ·
  [v1.1.0 qualification](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0)
- The PYNQ-Z2 ran 146 pin replays and exercised on-FPGA protocol partners.
  External device interoperability and silicon measurements remain open.
  [Board results and limits](../../fpga/pynq-z2/RESULTS.md)
