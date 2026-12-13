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
| [Partial functional matrix](PHASE4_FUNCTIONAL_COVERAGE.md#candidate-ci-artifact-review) | Reviewed lane, channel, full-pin and SRAM rotation jobs plus remaining coverage gaps |
| [Phase 4 proof map](PHASE4_PROOF_GATE_MAP.md) | Accepted program-proof scopes, current I2C experiments and open exit items |
| [Additional firmware matrix](PHASE4_FIRMWARE_MATRIX.md) | SPI modes/word sizes, UART parity, defaults and RX endpoint bursts on model, RTL and qualified netlist |
| [UART acceptance](PHASE4_UART_ACCEPTANCE.md) | Conditional default 8N1 receive composition and 256-frame wire witness |
| [Protocol composition](PHASE4_PROTOCOL_COMPOSITION.md) | Native SPI one/two-byte composition, I2C prefix and ACK-window lemmas, with explicit limits |
| [Compiler/native premises](PHASE4_COMPILER_PREMISES.md) | Matched lane bounds and conservative command-delivery window |
| [Write-side arbitration](PHASE4_I2C_ARBITRATION.md) | Loss, stretching and full sampled timing; final qualified replay pending |
| [Rotation coverage](PHASE4_ROTATION_COVERAGE.md) | All eight native SRAM requester combinations |
| [Functional coverage](PHASE4_FUNCTIONAL_COVERAGE.md) | Observed bins and remaining toggle review |
| [Configuration coverage](PHASE4_CONFIG_COVERAGE.md) | Checked native full/lean/chip configuration observations; exact historical counter comparison |
| [I2C first wire ACK](PHASE4_I2C_FIRST_ACK_RELEASE.md) | Conditional unbounded START/address-to-ACK setup/hold/release, own-ACK suppression, decoded covers and real controls; later transactions remain open |
| [I2C cold read command](PHASE4_I2C_FIRST_READ_COMMAND.md) | Unbounded delivery of DATA70FF into native TX, three covers and real blocked/corrupted/release controls; read wire/later memory remain open |
| [Full-unit timer checks](PHASE4_FULL_TIMER_COVERAGE.md) | Four carrier and three pulse-prefix/restart cases per simulator add 104 full-unit directions; 350 remain unresolved |
| [Chip lean constants](PHASE4_CHIP_LEAN_CONSTANT_REVIEW.md) | Exact parameter/mask/wiring review explains 695 aggregate zeros; 1,996 remain unreviewed, raw hits unchanged |
| [Chip lane-store coverage](PHASE4_CHIP_LANE_CONFIG_COVERAGE.md) | Direct native SPI/latch checks add 553 chip-group directions; 2,691 remain unreviewed |
| [I2C first command consumption](PHASE4_I2C_FIRST_COMMAND.md) | Unbounded native ACK-command take/producer release, three covers and three real fault witnesses; wire ACK and later traffic remain open |
| [RX length override coverage](PHASE4_RX_LENGTH_COVERAGE.md) | All 32 SETN encodings/both orders on full/lean and both simulators; 454/249 unresolved |
| [All-slot lane payload coverage](PHASE4_LANE_PAYLOAD_COVERAGE.md) | 2,420 checked host/forward/constant cases on both simulators; 334 new directions, 338 unresolved |
| [Pad-input coverage](PHASE4_PAD_INPUT_COVERAGE.md) | All 24 native pad inputs checked in four simulator/parameter runs; disjoint union leaves 474/269 full/lean unresolved |
| [16-bit RX coverage](PHASE4_RX_WORD_COVERAGE.md) | Full/lean both-order payload/timing checks; disjoint original-counter union leaves 506/303 unresolved |
| [I2C guard completion](PHASE4_I2C_GUARD_COMPLETION.md) | Native compiled lean TX nine-pulse/idle lemma; supplied command only |
| [I2C driver monitor](PHASE4_I2C_DRIVER_MONITOR.md) | Pause-aware driver helper proof and old-helper counterexample; no chip theorem |
| [I2C first address](PHASE4_I2C_FIRST_ADDRESS.md) | Unbounded native START/address to first ACK-command availability, with explicit reductions and endpoint |
| [I2C first cached reply](PHASE4_I2C_FIRST_CACHED_REPLY.md) | Cold native L1 immediate delimiter/direction service and first cached response; no later SRAM theorem |
| [I2C ACK wire witnesses](PHASE4_I2C_ACK_WITNESS.md) | Three independently decoded finite actual-L1/native-wire traces; symbolic ACK safety open |
| [Generic write ABC recovery](phase4_abc_control_recovery_acceptance_49074081458.json) | Independently checked native wrong-store witness replay; original ABC converter ERROR remains unchanged |
| [Warm readback ABC outcome](phase4_warm_abc_failure_49074081502.json) | All-byte positive timed out at frame1274; wrong-readback found frame1081 but converter ended ERROR; no acceptance |
| [Minimum warm timing windows](phase4_minimum_warm_windows.json) | Eight finite native runs at the shortest declared 1MHz/400kHz SCL-high windows |
| [U0 BITSYNC chip mapping](phase4_chip_bs_bound_review_48892549945.json) | Six exact source/proof zero explanations; zero new chip hits |
| [BITSYNC status exclusion](PHASE4_BS_STATUS_EXCLUSION.md) | Unbounded native `st_third` exclusion; explains two full-pin and two exact U0-chip zero directions, while the broader `st_second` exclusion has a real counterexample |
| [Lean disabled state](PHASE4_LEAN_DISABLED_STATE.md) | Reset-qualified native invariant explains 94 retained lean zero directions; no new hits |
| [Chip aggregate state](PHASE4_CHIP_STATE_REVIEW.md) | Exact lean-specialization group proof explains 94 chip aggregate records once; no per-instance credit |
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

[Cold first I2C read-byte composition](PHASE4_I2C_FIRST_READ_BYTE.md) records
the conditional eight-bit native wire theorem, independent decoding and limits.
[All-port tap saturation](PHASE4_CHIP_TAP_SATURATION.md) records 550 additional
exact chip observations, retaining source/proof explanations separately.

[Native I2C pad-owner integration](PHASE4_I2C_READ_PAD_OWNERS.md) extends that
cold FF-byte graph through actual four-unit SDA/guard routing, with symbolic
other units, unbounded safety, completed wire cover and real stolen-owner control.

[The native lane baseline review](PHASE4_LANE_SLOT_COVERAGE.md) is complete:
all 677 original zero directions are now exercised (672) or explained (five).
It preserves the exact original inventory and component scope.

The subsequent [wide timed SHIFT prefix/restart campaign](PHASE4_LONG_PERIOD_COVERAGE.md)
passes all sixteen native cases, adding four full and 78 lean directions. The
exact full/lean/chip unresolved totals are now 346/171/1,446; lane baseline review
is complete. Original counters and separate source/proof explanations remain.
Finite prefixes/restarts are not a complete long-duration waveform theorem.

[Finite actual-L1 cold-read evidence](PHASE4_I2C_NATIVE_READ_WITNESS.md) now
independently decodes the full FF byte, real owner routing and exact native SRAM
returns through advance_read completion (pointer 1/cache FF/M_WAIT). This uses
actual compiled L1, but is a fixed finite witness, not unbounded native-L1
acceptance or later/controller/recovery composition. L5b remains open.

[Wide native BITSYNC frames](PHASE4_BS_WIDE_COVERAGE.md) pass sixteen
native cases and add 118 full-unit observations. Full now has 1,209 exercised
original zeros, 36 source explanations and 228 unresolved. Frames complete up
to 2,047 bits with exact DATA/verdict/clocks; this is general primitive coverage,
not expanded CAN or a whole functional/matrix gate claim.
