# Phase 4: stretch goals and RTL freeze

**Started December 4, 2026.** Phase 3 is complete and cleanup CI is green at `e357898`. D-197 applies the existing late-entry rule: expanded CAN is deferred, with the existing tested scenario preserved. Work begins with verification and coverage on the qualified core; optional RTL additions remain held. The original December 6 freeze date is a planning target, not permission to waive an exit requirement.

**Combined candidate:** D-209 stages the required BITSYNC fix and SRAM wire100
recipe on `fix/bs-sram-closure`. Existing checked RX receipts below still refer
to b5909a01; they do not silently qualify the changed candidate. Its fresh unit
and showcase checks are recorded separately, and affected exit evidence must
be revalidated before freeze. No new exit box is ticked from candidate staging.

| | |
|---|---|
| **Dates** | Nov 30 → Dec 6, 2026 (freeze Dec 6, before finals week) |
| **Goal** | Expanded CAN is deferred by D-197. Close coverage. Prove the per-program properties. Freeze the RTL on a commit where every workflow is green. |
| **Devices needed** | None |
| **References** | `../VERIFICATION.md` §6 (L5b), §7, §11; `../PHYSICAL_DESIGN_AND_CI.md` §9 |

---

## 1. Entry criteria
- Phase 3 exit checklist passed. If it has not fully passed by Nov 30, **skip CAN** and go straight to coverage and freeze.

## 2. Tasks

### 2.1 CAN stretch goal (deferred by D-197)
1. `can_node.trw` across 2 lanes:
   - **bit lane:** sampling, destuffing, arbitration readback;
   - **frame lane:** fields, ACK slot, error handling;
   - destuffed bit stream **multicast** to CRC (CRC-15 polynomial) and the frame lane.
2. L3-CAN:
   - two TRIPWIRE-model nodes arbitrating;
   - co-simulation with the **OpenCores CAN controller** RTL as a third node, if its licence and our testbench allow;
   - sigrok `can` on every run.
3. Speeds: 125 kbit/s required, 250/500 kbit/s reported as measured.
4. Any RTL change for CAN is a separate hardening run with an AREA row. **Drop CAN if it threatens the freeze date.**

### 2.2 Program-specific formal (L5b)
5. Formal harness: load the slot images via `$readmemh`, with the pins constrained by protocol assumptions.
6. Prove, for the shipped programs:
   - I2C target ACK/NACK setup before the corresponding SCL rising sampling edge (400 kHz and 1 MHz profiles), with the level held through SCL-high; SDA transitions during high must match intended START/STOP conditions (D-198);
   - UART RX: no OVERRUN at the configured baud with back-to-back frames;
   - SPI target: MISO bit valid at the controller's sample edge.
   - Default 115200-baud 8N1 UART subproperty accepted locally under explicit receive-only/host-drain premises; [source-bound acceptance](../../reports/PHASE4_UART_ACCEPTANCE.md). The separate new 8E1 image is outside that theorem. SPI/I2C [composition prerequisites](../../reports/PHASE4_PROTOCOL_COMPOSITION.md) pass within their stated scopes; the combined exit item stays open.
7. Compare each against the `tripc` report. Log any mismatch in `BUGS.md` and fix it.

### 2.3 Coverage closure
8. Run the functional covergroups from `VERIFICATION.md` §7 and fill the holes with directed or random tests.
   - Lane/scheduler, channels, pins and all eight native SRAM requester combinations now meet their targets; [functional report](../../reports/PHASE4_FUNCTIONAL_COVERAGE.md), [rotation receipt](../../reports/phase4_rotation_coverage.json). Separate SPI mode/word-size and UART parity firmware pass the [extended matrix](../../reports/PHASE4_FIRMWARE_MATRIX.md) on unchanged RTL and the qualified netlist. I2C arbitration, long stretching and sampled Standard/Fast timing now pass the expanded native matrix; the corrected firmware also passes 35/35 on the qualified netlist. Wider matrix and remaining toggle review are still open. [Handoff](../../HANDOFF.md).
9. Verilator line/toggle coverage ≥ 95% line; explain every gap in the report.
   - December 4 baseline: 55/55 full-chip cases pass, with 92.71% basic-block line coverage. With 137 passing component cases, combined coverage is 984/987 (99.70%), with all three remaining lines explained. Evidence: [coverage report](../../reports/PHASE4_COVERAGE_BASELINE.md). Functional covergroups and toggle review remain open; the exit item below is not ticked.
   - December 5: [host and pad-owner baseline zero review](../../reports/PHASE4_COMPONENT_COVERAGE_REVIEW.md) is complete within those component scopes. Directed host suite passes 2/2 on both simulators; original counters remain. Chip, full/lean pin-unit and lane review still need completion.
10. Long L2 lockstep: ≥ 10⁸ compared clocks, zero divergences (nightly workflow).

Corrected-source continuation: the [pin component review](../../reports/PHASE4_FIXED_PIN_REVIEW.md)
now has zero unresolved lean directions and 107 full directions. Whole-chip
coverage, the wider matrix and the combined exit item remain open. The three
recorded-capture cases in the fresh chip attempt need replay after restoring
their verified fixtures; the failed attempt is not accepted as passing coverage.

### 2.4 RTL freeze (owner: physical/CI)
11. Pick the freeze commit. Run `gds` **by hand** on it (`../PHYSICAL_DESIGN_AND_CI.md` §9).
12. Record the final AREA row; tag `freeze-rtl`; archive the gds artefacts as a release asset.
13. From here, RTL changes only for verification-found bugs, each re-hardened and logged.

---

## 3. Deliverables
- (Optional) CAN program and tests.
- L5b proofs for the shipped programs; coverage report.
- The `freeze-rtl` tag with archived artefacts and final numbers.

---

## 4. Phase exit checklist (all must pass)
- [x] **Decision logged:** expanded CAN deferred under the November 30 entry cutoff; existing tested CAN remains. Evidence: DECISIONS D-197, December 4, 2026.
- [ ] **L5b** proofs pass for the I2C target, UART RX and SPI target programs, and match the `tripc` reports.
- [ ] Functional coverage goals met (every covergroup at target); line coverage ≥ 95%, gaps explained.
- [x] L2 lockstep ≥ 10⁸ clocks with zero divergences on the corrected RX. Evidence: [47890247672](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47890247672), source b5909a01; [reviewed receipt](../../reports/phase4_rx_lockstep_47890247672.json). All 20 distinct seeded 5M-clock receipt/XML/log triples match, aggregate recomputation equals CI, and every current campaign input matches. Twenty independent RX-priority workloads, not one continuous random-program trace. Historical 47367321046 is unchanged; another RTL change requires fresh affected evidence.
- [x] F-SCHED-3 and F-ISO-1 revalidated on the RX fix under approved D-199/D-200 premises. Evidence: passing `channels` and `reaction-isolation` jobs in [47890149320](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47890149320); [source/log/witness acceptance](../../reports/phase4_rx_reaction_isolation_acceptance.json). Original properties, covers and actual counterexamples retained; only RX differs in reaction inputs. Other program-composition jobs remain open; this is not whole-workflow or phase completion.
- [ ] **Freeze commit:** `test`, `docs`, `gds` (gds, precheck, gl_test, viewer), `lint`, `unit` and `formal` all green on the same commit, and the Basys 3 build (D-022) passes on it. The template's iCE40 `fpga` workflow is informational only.
- [ ] `gds` on the freeze commit completed within the 6 h limit; final AREA row recorded.
- [ ] Tag `freeze-rtl` pushed; gds artefacts attached to a release.
- [ ] GitHub Pages shows the frozen design.

## 5. Risks in this phase
| Risk | Response |
|---|---|
| CAN eats the week | It is conditional; drop it at the first sign of slipping |
| The freeze hardening fails or times out | Remove the last change and re-run; the previous green commit is the fallback freeze |
| Finals week | The freeze is placed before it deliberately; nothing after Dec 6 needs RTL work |
