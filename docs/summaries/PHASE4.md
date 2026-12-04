# Phase 4: verification and freeze

**In progress, December 4, 2026.** Three of nine exit items are complete: the expanded CAN deferral (D-197),
the source-checked 100-million-clock campaign, and the reaction/isolation proofs
under approved D-199/D-200 premises. The qualified
hardware and official workflows are unchanged.

## Goal

Check the existing design more deeply, close coverage gaps and freeze a
revision with passing verification and official physical qualification.

## Work so far

The [100-million-clock RTL/model campaign](../reports/phase4_lockstep_100m.json)
passed twenty distinct seeded five-million-clock workloads with zero divergences.
All XML/logs and current input hashes were independently rechecked locally. The full chip regression passes 55/55 cases; five
component runs pass 137/137. Combined basic-block source-line coverage is 99.70%,
with the three remaining lines explained in the
[coverage report](../reports/PHASE4_COVERAGE_BASELINE.md). Functional covergroups
remain open, so the combined coverage exit gate is not ticked.
[Runtime lane and channel bins](../reports/PHASE4_FUNCTIONAL_COVERAGE.md)
meet their targets under both simulators. All pin-unit bins also pass in
61/61 checks per simulator. Rotation/protocol accounting and remaining
toggle-point classification still need completion.

The [UART receive-service proof chain](../reports/PHASE4_UART_SERVICE_LEMMA.md)
passes locally under explicit receive-only and host-drain-deadline assumptions. It
combines native receiver cadence, native channel/program service and the
receiver's overrun contract. Fault controls and covers are retained. Two
monolithic attempts timed out and are not counted as passes. Full L5b acceptance
remains open; this is not whole-chip formal verification.

The [conditional I2C transmitter proof](../reports/PHASE4_I2C_ACK_HOLD.md) now
passes unbounded ACK/NACK setup and hold checks at both declared profiles.
Reachability covers and deliberately broken setup/hold controls pass their
expected checks. Command delivery through the program, guard and memory path
still needs proof; no I2C L5b completion is claimed.

The [reaction and isolation proofs](../reports/PHASE4_REACTION_AND_ISOLATION.md)
pass locally and in formal CI47422478258 under approved D-199/D-200 premises,
including negative controls; the combined exit item is now accepted.
The [compiled SPI/I2C service lemmas and SPI sample proof](../reports/PHASE4_PROTOCOL_PROOF_PROGRESS.md)
also pass with explicit remaining composition obligations. Optional Hardcaml
L9 is deferred by approved D-201; no Hardcaml pass is claimed.

## Remaining work

Complete functional coverage and the toggle review, and add tests for remaining
gaps. Complete and review the UART, I2C and SPI program-specific proofs and the
remaining program-proof composition. Then qualify the freeze commit with required CI,
official GDS and Basys 3, record final physical results, and publish the freeze
tag and artifacts. No optional hardware extension is being adopted.

**Takeaway:** verification is progressing on the qualified core; Phase 4 is
still open and no physical requalification is claimed by the new local proofs.
