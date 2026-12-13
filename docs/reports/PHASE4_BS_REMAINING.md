# Directed native BITSYNC remaining paths

Five new full-pin cases pass native system Icarus12 on unchanged qualified
RTL. Hardware/physical inputs match the integrated qualification manifest.
The new stimulus is a separate overlay on7c75db9e; neither baseline inputs
nor original counters are rewritten. Cloud Icarus and pinned Verilator5.049
retain exact source receipts, XML, functional witnesses and counters. The
independent identical-point review below accepts only actual matching hits.

| Case | Actual token/pad oracle |
|---|---|
| Long readback |1040 transmitted ones against a separate sensed zero; each received zero and every mode2 line-bit status checked through count1039 |
| Blocked status | Actual subscriber blocked360–699; first queued status retained, later statuses/words dropped; retained EVENT resumes701 before new words; sticky OVERRUN clears on request |
| Response JAM | Sixteen level1 bits after four subsequent non-stuff samples; exact128-clock drive interval343–470 and complementary pads |
| Armed JAM | Actual sixth-zero stuff error gives ERR1005 at348; sixteen level1 JAM bits begin at next boundary, pad drive351–478 |
| SE0/J | Longest sixteen-bit SE0 then one J bit; exact both-low/complementary pad levels,136-clock drive interval and release |

These target the remaining full-unit status-buffer/counter and wide JAM/SE0
directions. A first response-JAM fixture queued its command before the frame
and incorrectly excluded idle sample points from its expected delay. The
failed run is preserved. The command is now offered after the first in-frame
sample308: four subsequent samples316/324/332/340 imply boundary342 and
visible response343. Exact delay/length/pad oracles are retained; no native
logic or existing oracle changes. All five final Icarus cases PASS.

## Independently accepted cloud results

[Run49066381695](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49066381695)
passes all five cases on both RTL simulators, with zero failures/skips. The
[independent review](phase4_bs_remaining_review_49066381695.json) reproduces
the complete baseline/directed/source/proof acceptance chain, checks exact
qualified inputs, overlay/orchestration Git hashes, XML, artifact hashes,
functional witness fields and baseline-pinned Verilator identities.

It accepts72 newly exercised full-pin directions:97->25 unresolved. Full-pin
now1393 exercised +55 source/proof explanations +25 unresolved =1473 original
zero directions. Native counters/denominators are unchanged. Lean0/chip1375
and the wider protocol matrix remain separate; no component traffic or
per-instance credit transfers to the chip. Reviewer rejects hits conflicting
with prior source/proof explanations and inconsistent counter inventories.

The remaining25 include retained word/count bounds, status-collision paths,
dynamic status bits and the carrier timer high bit. A focused native BITSYNC
state proof was prepared for retained-word bounds/queue exclusion, with native
functional text unchanged, arbitrary static configuration/commands/pads/
backpressure/restarts, coherent cached settings, two covers and two semantic
fault controls. No property is accepted until actual engine/cover/FAIL-VCD
evidence and an independent review pass. That subsequent
[native proof](PHASE4_BS_RETAINED_STATE.md) is now independently accepted and
explains six further directions, leaving19; the72 exercised directions and
all original counters stay unchanged. No expanded CAN/USB or whole-chip
theorem and no Phase4 exit box is ticked.
