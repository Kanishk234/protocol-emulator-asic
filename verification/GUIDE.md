# Verification

We check how released firmware behaves at TRIPWIRE's pins, then use internal
tests and formal properties to check why it behaves that way. The model and
RTL are separate implementations of the architecture. Protocol peers and
sigrok decoders provide independent checks on selected waveforms.

| Check | What it covers | Where to start |
| --- | --- | --- |
| Model and compiler | Program behavior, encodings and compiler diagnostics | [Development guide](../docs/DEVELOPMENT.md#choose-the-right-check) |
| Top-port simulation | Firmware load over host SPI and UART, SPI and I²C traffic at the chip pins | [test/](../test/README.md) |
| Internal simulation | Individual blocks, SRAM scheduling, recovery and extended whole-chip traffic | [test_internal/](../test_internal/README.md) |
| Formal | Stated scheduling, isolation and program-specific properties under documented premises | [Verification plan](../docs/design/VERIFICATION.md), [program proof receipt](../docs/reports/phase4_l5b_combined_ci_1412f52b.json), [formal source map](../formal/README.md) |
| Coverage and mutation | Which code directions were exercised or explained and which injected faults the tests detected | [Coverage receipt](../docs/reports/phase4_coverage_closure.json), [mutation report](../docs/reports/PHASE5_MUTATION.md) |
| Hardened ASIC | Top-port tests on the released netlist and static timing checks on the extracted design | [Release qualification](../docs/reports/PHASE6_RELEASE_CANDIDATE.md) |

The [verification report](../docs/reports/VERIFICATION_REPORT.md) summarizes the
numbers and methods. The [protocol matrix](../protocols/SUPPORT.md) records the
behavior and configuration behind each demo. The [evidence index](../docs/reports/README.md)
links to exact inputs and receipts.

## Limits

- Full typical-corner timing annotation remains unverified. The available
  simulators could apply only part of the official timing file. Functional
  gate-level tests and static timing signoff passed. [SDF replay audit](../docs/reports/PHASE5_SDF_REPLAY.md)
- The released BITSYNC receiver has a flag/abort priority failure reproduced
  at `STUFF_N=15`. The released UART, SPI and I²C examples use other pin modes.
  [Directed regression and proposed fix](https://github.com/Kanishk234/protocol-emulator-asic/pull/1)
- FPGA evidence covers builds and routed timing. Physical FPGA interoperability
  and silicon measurements remain open. [FPGA guide](../fpga/README.md)
