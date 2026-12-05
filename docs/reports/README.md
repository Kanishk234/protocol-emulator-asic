# Evidence index

Start here for accepted results. Files in this directory also preserve older
investigations; an old report's "next step" is not the project's current status.

## Current qualification

| Question | Evidence |
|---|---|
| What hardware is qualified? | [Baseline](../BASELINE.md), [active input manifest](phase3_integrated_physical_manifest.json) |
| Did the official main flow pass? | [Main GDS receipt](phase3_main_official_green_47246278170.json), run 47246278170 |
| What is the extracted functional timing reserve? | [Read-only audit](phase3_main_functional_timing_47268837447.json), run 47268837447 |
| Which routed protocol cases passed? | [22-case receipt](phase3_main_protocol_replay_47269784566.json), [readable support matrix](../PROTOCOL_SUPPORT.md) |
| Did the additional showcases pass? | [28-case receipt](phase3_main_showcase_replay_47269784558.json) |
| What formal properties passed, and under what assumptions? | [Acceptance receipt](phase3_main_formal_acceptance.json), [claims table](../CLAIMS.md#phase-3-formal-gate-audit) |
| Does the full FPGA build meet its internal clock? | [Basys 3 receipt](phase3_final_basys3_result.json), [build scope](PHASE3_BASYS3_PREFLIGHT.md) |
| Did RTL and the independent model agree? | [Million-clock refresh](phase3_final_l2_result.json) |

Machine-readable receipts record hashes, counts and run identities. Explanatory
reports supply the premises, negative controls and limits. Neither a green
workflow badge nor a single favorable timing number describes the full scope.

## Firmware and verification reports

| Topic | Readable report |
|---|---|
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

## Phase 4 progress

Phase 4 is in progress. See [its current summary](../summaries/PHASE4.md) for
completed gates and remaining obligations. Start with [the current handoff](../HANDOFF.md). The [freeze readiness review](PHASE4_FREEZE_READINESS.md)
lists the evidence still needed before tagging and release.

| Evidence | Scope |
|---|---|
| [Additional firmware matrix](PHASE4_FIRMWARE_MATRIX.md) | SPI modes/word sizes, UART parity, defaults and RX endpoint bursts on model, RTL and qualified netlist |
| [UART acceptance](PHASE4_UART_ACCEPTANCE.md) | Conditional default 8N1 receive composition and 256-frame wire witness |
| [Protocol composition](PHASE4_PROTOCOL_COMPOSITION.md) | Native SPI one/two-byte composition, I2C prefix and ACK-window lemmas, with explicit limits |
| [Compiler/native premises](PHASE4_COMPILER_PREMISES.md) | Matched lane bounds and conservative command-delivery window |
| [Write-side arbitration](PHASE4_I2C_ARBITRATION.md) | Loss, stretching and full sampled timing; final qualified replay pending |
| [Rotation coverage](PHASE4_ROTATION_COVERAGE.md) | All eight native SRAM requester combinations |
| [Functional coverage](PHASE4_FUNCTIONAL_COVERAGE.md) | Observed bins and remaining toggle review |
| [Protocol matrix audit](PHASE4_PROTOCOL_MATRIX_AUDIT.md) | Baseline inventory, added firmware evidence and remaining arbitration gap |

## Investigation history

The [status-merge/GDS investigation](PHASE3_STATUS_MERGE_OFFICIAL_GDS.md)
is a chronological laboratory record. It includes failed candidates and old
instructions. Its final main qualification is summarized by the current
receipts above. Do not use an early screen's area or slack as current signoff.

Reports beginning `PHASE2_`, the September [protocol roadmap](PROTOCOL_SUPPORT.md),
`ARCH_EXPLORATION.md`, `AREA_ESTIMATE.md` and the earlier lane/pin-unit studies
retain their original scope and dates. `AREA.md` is a measurement ledger,
not the active hardware specification. The [archive guide](../archive/README.md)
locates retired files and immutable history.

The reports stay at their existing paths because tests, decisions and receipts
reference them. New readers should follow this index instead of reading all
experiments in filename order.

## Repository maintenance

[Host and pad-owner coverage follow-up](PHASE4_COMPONENT_COVERAGE_REVIEW.md)
records the directed SPI checks and exact zero-counter review for those two
component datasets, with all original counters and remaining whole-chip scope.
[The lean constant review](PHASE4_LEAN_CONSTANT_REVIEW.md) explains a bounded
subset of lean pin-unit zeros while preserving dynamic and unreviewed points.

[The sampled-pad I2C receive lemma](PHASE4_I2C_WIRE_RX.md) records the native
three-clock observer/framing proof, witnesses and remaining composition premises.
[The ACK TX/RX lemma](PHASE4_I2C_ACK_RX.md) adds supplied single-bit responses
and native open-drain feedback, retaining selection/drain/delivery premises.

[The December 4 review](REPOSITORY_REVIEW_20261204.md) records the documentation
overhaul, stale claims corrected, unchanged qualified inputs and validation.
It adds no physical or protocol-support claim.
