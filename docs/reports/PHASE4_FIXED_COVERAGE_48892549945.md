# Fresh combined-fix coverage baseline

Cloud [48892549945](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48892549945)
on hardware7c75db9e passes all192 required chip/component tests, zero failures
or skips. The [receipt](phase4_fixed_coverage_48892549945.json) records
**987/990 instrumented project lines (99.70%)**. Independent
[review](phase4_fixed_coverage_review_48892549945.json) checks422 candidate
source hashes, all24 raw artifact hashes, exact test inventories and recomputes
the native line/branch filter and LCOV using the matching pinned Verilator5.049.
The local system5.020 exporter gives different span counts; it is not used for
acceptance. Original counters remain unchanged.

Three zero lines remain counted: trw_pin_unit117–118 is the fallback BITSYNC
expression while the qualified design/fixtures use USE_BITSYNC_ACTIVE=1;
trw_pins79 is the invalid-owner assertion diagnostic. Wrapper/wiring/SRAM files
without instrumented basic blocks are separately listed in the receipt.

The [fresh native toggle inventory](phase4_fixed_toggle_inventory_48892549945.json)
retains each run separately and the original zero counts. This baseline has
3800 zero chip directions,1473 full-pin,1395 lean-pin,694 host,677 lane and17
pad-owner. Exact structural classifications explain only their named points.
Historical directed-counter hits and residual counts are not transferred to
this new source/tool baseline. Wildcard native groups do not establish
per-instance coverage; initialization transitions remain included. Wider matrix
and directed toggle-gap reconciliation remain open. This passes the line
threshold; it does not close the complete coverage gate or add a fourth gate.
