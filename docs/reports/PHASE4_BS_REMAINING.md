# Directed native BITSYNC remaining paths

Five new full-pin cases pass native system Icarus12 on unchanged qualified
RTL. Hardware/physical inputs match the integrated qualification manifest.
The new stimulus is a separate overlay on7c75db9e; neither baseline inputs
nor original counters are rewritten. Cloud Icarus and pinned Verilator5.049
will retain exact source receipts, XML, functional witnesses and counters.
No coverage reduction is accepted until independent identical-point review.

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

Full-pin97, lean0, chip1375 and the wider protocol matrix remain unchanged
pending new cloud counters. No expanded CAN, USB, chip or per-instance
coverage claim and no Phase4 exit box is ticked.
