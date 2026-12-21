# Phase 4 chip coverage follow-up

The integration baseline is `c9dfdd1b8011c29d4f09c9c1bbd5a5063e09c278`.
The supplied peer ledger assigned 379 exact directions. The lane/fabric
tests already observed 63 of those directions, leaving 316 for follow-up.
This batch closes all 25 chip-level directions in that remainder.

- The SPI test drives `ena` high and then low. Host ID reads and an SRAM
  write/readback check that the SPI host remains live. It passed on Icarus
  12.0 and Verilator 5.049. The archived force-instance wrapper and
  `--coverage-toggle` produced a fresh data file with all 46,622 baseline
  counter identities after source-root normalization. The new direction is
  `tb_chip.u_chip.ena:1->0`.
- The generated FULL mask enables U0 only. In U1–U3 the lean configuration
  branches tie `carrier_active` and `bitsync_active` low. The first
  operand of `bitsync_next` is false in those same instances. The
  lane/fabric handoff's lean producer proof establishes `rx_tag[0] = 0`
  for those units. These facts explain 24 directions and retain each
  instance and direction separately.

The [exact ledger](phase4_chip_followup_directions.tsv) and
[source-bound receipt](phase4_chip_followup_receipt.json) account for this
batch and leave 291 pin directions open in the combined local ledger.

| Source | Open |
| --- | ---: |
| `trw_pin_bs.v` | 181 |
| `trw_pin_tx.v` | 93 |
| `trw_pin_rx.v` | 9 |
| `trw_pin_unit.v` | 8 |

The component test at `70a21695` already demonstrates a coincident
linked/manual RX sample and odd fractional TX words. Its stimulus can
inform whole-chip tests on this baseline. Component counter identities
differ from the chip identities in this handoff, so this batch gives
them no whole-chip credit.

Run the test using the [lane/fabric coverage invocation](PHASE4_LANE_FABRIC_PARTNER_COVERAGE.md)
with `COCOTB_TEST_MODULES=test_coverage_chip_enable`. Use separate fresh
simulation directories and the same archived wrapper. The private evidence
archive contains both XML files, Verilator counters and reconciliation
inputs. No Phase 4 checklist items were ticked.
