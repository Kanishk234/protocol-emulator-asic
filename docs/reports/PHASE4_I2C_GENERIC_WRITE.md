# Generic complete cold write: bounded research

The new graph quantifies every8-bit pointer and data pair:65536 combinations
through the actual compiled lanes, producers/consumers, fabric, guard, synchronized
pins and static owner mux. It retains the original literal one-clock SRAM
model with one mutable EEPROM word. Only the external bytes, derived expected
addresses/data/page pointer and final register oracle become symbolic. Native
RTL/ROM/configuration and all existing assertions remain; one completion
deadline is added.

The original proof used pointer07/dataA5. The generalized independent oracle
requires writing32+pointer, incrementing within its eight-byte page, prefetching
the next untouched FF word, all ACKs/STOP multicasts and drained idle. All256
pointers stay inside the EEPROM32..287 range; next pointer differs from the
written one and stays in the same page. The compiled initial region must be
exactly256 FF words, leaving routines/entry table unchanged.

This attempt fixes the original admissible peer schedule, proves650 clocks
and explicitly requires completion by time640. It is bounded complete-
transaction verification, not arbitrary-paused/unbounded proof. A separate
native wrong-store mutation must produce actual FAIL/VCD. Both cloud tasks
allow7200 seconds and140-minute job limits. Existing complete fixed-transaction
induction attempts and source graphs are untouched.

Nine native Icarus replays pass through655 clocks:00/00,00/FF,07/A5,08/00,
1F/FF,7F/5A,F8/01,FE/80,FF/FF. These exercise byte extremes, upper pages and
page wrap. They are finite debug evidence, not symbolic proof acceptance. A
preservation test substitutes07/A5 back and recovers the entire original
service graph byte-for-byte after removing the added completion assertion;
all other native/ROM files are unchanged. Cloud result and independent review
remain required. No warm/repeated/multiwrite/queued/read/recovery or L5b claim.

## Actual negative-control acceptance

The wrong-store job49052115195 completed with the required actual FAIL/VCD
in4393.063 seconds. The [independent review](phase4_generic_write_control_49052115195.json)
regenerates the whole native graph and exact single native mem_wdata mutation,
checks the complete source inventory, task config/snapshots/log/status/VCD,
and decodes clock425: pointer130, address162, expected data4, actual data5.
A summary FAIL without an actual corrupt native store is rejected. Positive
bounded proof is still in progress; this control is not theorem acceptance.

Positive bit-level task49052115195 ended TIMEOUT7200s while checking step501
of650. The [timeout record](phase4_generic_write_timeout_49052115195.json) binds
actual original inputs/config/log/timeout receipt. Partial progress is not
bounded acceptance. No counterexample was returned and no unchanged rerun
is launched. [Word-level comparison](PHASE4_I2C_WORDLEVEL.md) is in progress
with the same native sources/oracles/schedule/bound/solver.

## Accepted all-byte positive and recovered negative control

Cloud run49071933979 later completed and its strict reviewer accepted the
650-clock all-byte BMC for all65536 pointer/data pairs, requiring completion
by640. Its compact receipt is
[phase4_generic_abc_bounded_acceptance_49071933979.json](phase4_generic_abc_bounded_acceptance_49071933979.json).
The separate native wrong-store recovery run49074081458 was independently
accepted earlier. A second recovery, run49147318988, has now also passed the
strict reviewer against the same original ABC ERROR witness and positive
obligation inputs. It confirms an actual native store at clock425 to address32
with pointer0, expected0 and corrupted actual1; receipt:
[phase4_abc_recovery_accept_49147318988.json](phase4_abc_recovery_accept_49147318988.json).
This is control evidence only. The original ABC converter status remains
ERROR, and these finite cold-write results do not prove unbounded, warm,
arbitrary-transaction or L5b behavior.
