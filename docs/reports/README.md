# Evidence index

Start here for accepted results. Files in this directory also preserve older
investigations; an old report's "next step" is not the project's current status.

## Current qualification

Start with [Verification of v1.1.0, claim by claim](VERIFICATION_CLOSEOUT.md). The
[older report](VERIFICATION_REPORT.md) is about v1.0. The [v1.0 release receipt](PHASE6_RELEASE_CANDIDATE.md)
binds the published artifacts to the exact source and official GDS run.

| Evidence | Where to look |
| --- | --- |
| ASIC release and Pages match | [Release qualification](PHASE6_RELEASE_CANDIDATE.md#release-qualification) |
| Protocol roles, rates and replay scope | [Protocol matrix](../guides/protocols.md) |
| Functional and code coverage | [Coverage closure](phase4_coverage_closure.json), [line coverage](phase4_line_coverage_3b581f28.json) |
| Scheduling and isolation | [Proof receipt](phase4_reaction_isolation_acceptance.json) |
| Released program bounds and premises | [Combined proof receipt](phase4_l5b_combined_ci_1412f52b.json) |
| Fault detection and model tolerance | [Mutation campaign](PHASE5_MUTATION.md), [measured tolerance points](phase5_impairments.json) |
| Basys 3 build and route | [Release FPGA evidence](PHASE6_RELEASE_CANDIDATE.md#full-design-fpga-result) |
| Every claim with its proof or test, limits and command | [Verification of v1.1.0](VERIFICATION_CLOSEOUT.md) |
| Gates with real delays | [Results and limits](GATE_DELAYS.md), [earlier attempt](PHASE5_SDF_REPLAY.md) |
| Power while the SRAM is busy, estimated by tools | [Results and limits](SRAM_POWER.md) |
| Faults planted at random | [2,000 faults and who noticed them](PLANTED_FAULTS.md) |
| Six chosen faults that one test missed | [The proofs catch all six](SIX_FAULTS.md) |
| Inputs that do not keep to the chip's clock | [Results and limits](INPUT_UNCERTAINTY.md) |
| Firmware and waveforms | [Demo index](demo/README.md) |

## Firmware and verification reports

| Topic | Readable report |
|---|---|
| Phase 5 datasheet | [Local PDF build receipt](PHASE5_DATASHEET.md) |
| I2C memory, deadline and recovery | [Memory](PHASE3_I2C_MEMORY.md), [deadline evidence](PHASE3_I2C_DEADLINE_EVIDENCE.md), [guarded recovery](PHASE3_I2C_GUARD.md) |
| Independent I2C controller | [Peer verification](PHASE3_I2C_PEER.md) |
| SPI memory | [Command subset and tested rates](PHASE3_SPI_MEMORY.md) |
| 1-Wire | [Standard/overdrive profiles](PHASE3_ONEWIRE_OVERDRIVE.md) |
| PS/2 | [Framing and capture checks](PHASE3_PS2_FRAMING.md) |
| UART multicast | [Echo and host capture](PHASE3_UART_MULTICAST.md) |
| Real-device recordings | [UART/I2C/SPI replay](PHASE3_RECORDED_CAPTURES.md) |
| Independent decoders | [L3 coverage and exclusions](PHASE3_L3_DECODER_COVERAGE.md) |
| Metamorphic relations | [LOOP/IDLE](PHASE3_METAMORPHIC_LOOP_IDLE.md), [TAP](PHASE3_METAMORPHIC_TAP.md), [PERM](PHASE3_METAMORPHIC_PERM.md), [SCALE](PHASE3_METAMORPHIC_SCALE_PHASE.md) |
| Conditional compiler bounds | [Selection](PHASE3_REACTION_SELECTION.md), [ACK tokens](PHASE3_ACK_TOKEN_BOUND.md), [pin-path composition](PHASE3_ACK_EDGE_BUDGET.md); final campaign scope in [CLAIMS](../CLAIMS.md#phase-3-compiler-gate-evidence) |

## Report history

The [historical index](HISTORICAL_INDEX.md) links to earlier physical
candidates, proof development and detailed coverage reviews.
