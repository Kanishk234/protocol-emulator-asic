# Phase 4: verification and freeze

**In progress, December 4, 2026. Three of nine exit items are complete:** the CAN
scope decision (D-197), the 100-million-clock campaign, and conditional
reaction/isolation proofs (D-199/D-200). The qualified hardware and official
workflows remain unchanged; these firmware/test changes do not reopen Phase 2.

## Goal

Close verification on the existing core, then freeze a revision with passing
CI and official physical qualification. No acceptance gate is removed to save
time. Optional Hardcaml is explicitly deferred by D-201.

## What passed

| Area | Evidence and scope |
|---|---|
| Long lockstep | Twenty distinct seeded five-million-clock RTL/model workloads, zero divergences; run 47367321046 and locally revalidated XML/logs |
| Source-line coverage | 984/987, 99.70%, across 192 passing chip/component tests; all three remaining lines retained and explained |
| Functional groups | Lane fields/scheduler, channel pressure, full pin-unit bins and all eight native SRAM requester combinations meet their targets |
| Reaction/isolation | Native bounded/unbounded proofs, real covers and expected counterexamples; accepted formal run 47422478258 |
| Default UART L5b subproperty | Conditional receive-only no-overrun proof plus a source-bound 256-frame full-chip wire witness and independent decoding; host-drain premise is explicit |
| Additional firmware | SPI modes 0–3 with 8/16-bit words and UART 8E1 pass model, both RTL simulators and the exact qualified official netlist |

The [firmware matrix](../reports/PHASE4_FIRMWARE_MATRIX.md) lists tested settings,
resource use and limits. It adds no RTL and makes no sustainable 1 Mbaud host
throughput claim. The original firmware remains available. The legacy UART RX
endpoint and default-image checks are tracked separately. I2C controller timing
now has sampled Standard/Fast checks, including queued STOP/START and long
stretching; the final corrected firmware also passes 35/35 on the qualified netlist.

[Native composition proofs](../reports/PHASE4_PROTOCOL_COMPOSITION.md) now connect
one/two-byte SPI lane output to its transmitter and the I2C START/multicast
guard prefix for arbitrary event gaps. A separate native memory-lane lemma proves immediate delimiter handling
despite routine activity or output backpressure. These are scoped prerequisites,
not complete arbitrary-transaction SPI/I2C proofs.

The [repeated SPI check](../reports/PHASE4_SPI_TRANSACTIONS.md) extends the default
image to arbitrarily many complete bytes, real RX contention and native CS/owner
gating. It retains explicit host-drain/setup/interbyte premises and a real fast-CS
abort overrun counterexample. It is not an unrestricted abort/recovery theorem.

## What remains

The wider [protocol matrix audit](../reports/PHASE4_PROTOCOL_MATRIX_AUDIT.md)
now links a separate write-side arbitration prototype with passing model and
both RTL simulators and the exact qualified netlist. Wider matrix review remains
open.
Finish that coverage and the remaining toggle-gap review. Exported chip toggle
counts include merged hierarchy groups; they are not per-instance closure.
Host and pad-owner baseline zeros now have a complete scoped review: each is
observed in directed tests or has a checked explanation. The host suite passes
2/2 on both simulators. Chip, full/lean pin-unit and lane review remain open;
see the [component follow-up](../reports/PHASE4_COMPONENT_COVERAGE_REVIEW.md).
The [lean review](../reports/PHASE4_LEAN_CONSTANT_REVIEW.md) also explains 596
explicit constant directions, retaining 799 unresolved lean zeros and every
original counter. It adds no new simulation or whole-chip coverage claim.

Complete the SPI/I2C target proof composition. Native CTRL-only memory and
guard-prefix lemmas now compose without relying on the earlier monolithic
experiment. A nine-clock ACK command-window proof covers the conservative
delivery budget with unchanged setup/hold gates. A receive-only native wire lemma
now proves the three-clock publication number and 8/1 framing. Connecting its
selection and drain premises to actual delivery remains open. Native single-bit
ACK TX/RX interaction now passes unbounded induction with supplied commands;
read-data transmission and subsequent transaction/memory behavior remain open.
The separate 8E1 image is not covered by the
accepted default 8N1 UART theorem. The combined L5b and coverage exit items
remain open until their complete stated scopes pass.

Then choose the freeze commit, require all applicable CI plus official GDS and
Basys 3 on it, record the final physical results, and publish the freeze tag,
release artifacts and viewer. New verification CI must pass after publication;
all seven push workflows and nightly pass at 7defd5d. Further additions need fresh CI.

**Takeaway:** substantial verification and firmware coverage now pass on the
same qualified hardware; the remaining program-proof and coverage obligations
are explicit, and Phase 4 is still open.

The [current handoff](../HANDOFF.md) records the local runs, source-bound evidence
and the next collaborator's starting point.
