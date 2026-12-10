# Official GDS result — 48423713607

The unchanged official Tiny Tapeout GDS workflow completed successfully on
`main` at `63ccf2afaa0c6e50671043a945aedaaf4ad34c0e`. The run contains the
BITSYNC boundary-predicate candidate (`src/trw_pin_bs.v` SHA-256
`bef9734bc9caa07c03cfd5d71d5a99a93d6b17d83eed25469c8a34dfd63d5f60`) and
the earlier D-211 TX cursor candidate. The downloaded final artifact's commit
receipt names the same revision. The source RTL SHA-256 matches the checkout.

## Official checks

GDS build, Tiny Tapeout precheck, gate-level test, and viewer all succeeded.
Precheck reports all ten listed checks passing. The gate-level result XML has
three passing tests: UART, SPI, and I2C.

Final routed/extracted metrics report:

| Check | Result |
|---|---:|
| Setup violations, all corners | 0 |
| Hold violations, all corners | 0 |
| Hold slack: fast / typical / slow | +0.160344 / +0.367798 / +0.753568 ns |
| Detailed-route DRC errors | 0 |
| Antenna violating nets / pins | 0 / 0 |
| Max slew / capacitance / fanout violations | 0 / 0 / 0 |
| Power-grid violations | 0 |
| KLayout DRC errors | 0 |
| LVS errors | 0 |

The stock setup WNS/WS metric is `0 ns` at each corner and setup TNS and
violation counts are zero. The reported worst setup path is a same-clock
register-to-latch path with exactly zero slack. This is a met path, not evidence
of positive setup margin. The project uses a separate, read-only extracted STA
audit to report functional flop/output setup reserve; that audit has **not yet
been run on this artifact**. Do not claim positive functional setup reserve
from the stock WNS metric.

## BITSYNC and SRAM findings

- The official artifact includes the candidate BITSYNC RTL byte-for-byte. The
  candidate's focused test report records 21/21 FULL-unit BITSYNC cases passing
  on Icarus and Verilator, with a SAT equivalence check for the rewritten
  boundary predicate. The official gate-level run additionally passes the
  UART/SPI/I2C top-level tests.
- SRAM macro collateral and SRAM RTL match the frozen manifest hashes. The
  SRAM-containing design passes official LVS, KLayout DRC, and power-grid
  checks. Detailed routing emits 47 `DRT-0418` SRAM macro pin-grid warnings;
  none becomes a final route violation in this run.
- Magic DRC remains intentionally disabled by the reviewed D-185 policy for
  unsupported SRAM abstract markers. Therefore this result claims zero under
  the required route, KLayout, and LVS checks, not zero raw Magic markers.
- The current `src/config.json` passes the D-185/D-196 signoff-policy verifier;
  the official workflow and timing constraints were not changed for this run.

## Qualification status

This is a successful official physical hardening for the exact candidate, and
it resolves the earlier official GDS failure for this candidate: no setup,
hold, route, antenna, electrical, KLayout, power-grid, or LVS violation is
reported. The SRAM warnings and Magic DRC exception remain documented policy
items, not new failures.

The repository's stricter current-candidate audit still binds the earlier
physical source hashes and requires an exact-run extracted functional setup
audit and routed protocol/showcase receipts. It must not be weakened or updated
by substituting synthetic evidence. The existing read-only audit helper and
manual workflow were pinned to LibreLane `3.1.0.dev8`, while this official
artifact records `3.1.0rc1`. The helper/workflow are now prepared to validate
and install the version recorded by the official artifact; this small change
has local unit-test and YAML-parse coverage but has not yet run remotely. After
publication, run the timing audit and protocol/showcase replay against this
exact official run, then reconcile the strict manifest from those receipts.
Phase 4 is not complete; its proof, coverage, and freeze checklist remains
authoritative.

Evidence was downloaded from the official run artifacts under
`/tmp/gds-48423713607-artifacts` for this review; raw artifacts are not checked
into the repository.
