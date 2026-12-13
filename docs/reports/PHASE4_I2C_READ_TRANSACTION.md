# Native cold read transaction through STOP

Current matching-source result: [48943045308](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48943045308)
on903161e2 passes whole-transaction cover and450-clock fixed-schedule BMC.
[Independent current review](phase4_i2c_read_transaction_finite_48943045308.json)
checks the same native sources as the accepted first-controller induction.
All eight evidence corruptions are rejected. Actual design controls remain
pending. The older8cac8fbd control run was superseded and stopped; its accepted
cover/BMC records keep their historical source scope below. Neither whole
transaction induction is accepted.

Remaining induction48943045308 invents transaction_done=1 before any command
(command_count0, native L1 initial state0), halting RUN while the original START
checker still expects RX. The basecase passes; witness conversion also errors.
Added asserted terminal/STOP history, preserving every earlier oracle/input
premise; the complete450-clock debug run still passes. Fresh cloud checks are
required for that assertion refinement. This is not an established RTL bug.

Cloud [48941623281](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48941623281)
on8cac8fbd reaches the complete finite native transaction. The independent
[review](phase4_i2c_read_transaction_finite_48941623281.json) checks actual
historical Git objects, solver inputs/config/log/status/VCD hashes and decodes:

- START, addressA1, target ACK, FF, controller ACK, FF, controller NACK and STOP.
- Both real L1 FF publications, native fabric/L0 consumption and all three TX
  commands; ACK-to-next-command is checked against the eight-clock obligation.
- Fourteen actual SRAM requests/returns, including the second prefetch at34.
- STOP EVENT polarity, native L0 consumption and CTRL3002 multicast to both L1
  and guard; both lanes return idle with pointer2/cacheFF and drained inputs.

Eight corrupted-evidence checks reject wrong/missing SRAM reads, reply/TX
words, STOP polarity/delivery, final state and read counter. These are decoder
checks, not replacements for actual HDL fault controls. Cover optimization drops
unused saved reply observers; decoding uses actual functional producer sequence,
heads/takes and TX acceptance instead of fabricating missing observations.

This is **finite witness acceptance only**. The unbounded induction result is
not accepted; reset diagnostic and design fault-control jobs must be inspected
separately. Later generic/warm/repeated/write/error-recovery and full compiler/
L5b agreement remain open. SRAM starts FF and stays read-only. Configuration,
owners and reset assumptions remain static; the proved EVENT low-timestamp
projection is retained, not a raw timestamp theorem. No analog/SDF/silicon claim.

The first second-byte attempt48939667381 had an invalid service schedule: ACK
fell before the next TX command, omitting the first data-launch falling edge.
Its cover was unreachable and diagnostic failed; no acceptance. Corrected driver
holds ACK high through command delivery plus four clocks, then releases SDA
three clocks into the following low phase. Data/NACK half-phases are at least
eight clocks; STOP setup/high phases are eight clocks and idle is checked within
24 clocks. Arbitrary longer pauses remain possible in safety. Required400kHz/
1MHz profiles have room for these digital intervals; this does not claim
unrestricted faster operation. The complete450-clock Icarus debug graph passes
all assertions through STOP/idle. Formal jobs run in cloud, not locally.

The matching reset diagnostic now also passes **450-clock BMC** (573.642s).
Independent review checks exact matching witness/diagnostic sources, actual
solver snapshots/config/status/log hashes, mode/depth/fixed-schedule define,
assumption checks through449 and passing assertion checks through449. This
accepts bounded cold-read safety on that fixed admissible A1/initialFF schedule.
It does not accept arbitrary pauses, transaction counts or whole L5b. Design
fault-control jobs remain separate and pending; no unbounded acceptance.

All four matching903161e2 design controls are now independently accepted:
wrong second TX bit, corrupted later cache return, blocked second NACK and
blocked STOP delivery each produce real FAIL/VCD. The reviewer checks their
exact single mutations and unchanged native files/task config against the
passing450-clock baseline. This completes bounded cold-transaction evidence on
that historical RX-only source; it is not unbounded or qualified-BS acceptance.

## Refreshed bounded package after address-scope fix

49010610683 on71bd43c7 now has independently accepted complete read/STOP cover,
450-clock reset BMC and all four exact actual design FAIL/VCD controls. Source,
raw snapshots/log/status, decoded wire/native memory/STOP/idle, task settings and
all control mutations are verified. Its receipt is
phase4_i2c_read_transaction_finite_49010610683.json. Induction still fails on
read-count provenance and is not accepted; this is a bounded transaction package.

## Current qualified-source induction attempt — December 13

The native second-read-wire attempt49151975576 has a source-bound timeout
review at
[phase4_i2c_second_read_timeout_49151975576.json](phase4_i2c_second_read_timeout_49151975576.json).
Its reachable witness, reset-reachable 450-clock diagnostic, and all four
actual design controls passed independent review. The complete bounded
transaction receipt is
[phase4_i2c_read_transaction_finite_49151975576.json](phase4_i2c_read_transaction_finite_49151975576.json).
It decodes START/A1, two `FF` bytes, controller ACK then NACK, native STOP
multicast, fourteen SRAM returns and drained idle; completion is at clock392.
The strengthened unbounded induction graph timed out at1800s while attempting
induction step0; the solver returned neither PASS nor FAIL. This timeout is
not a design counterexample or accepted theorem. Longer complete read/write
history49151975600 and parallel ABC PDR49151975581 remain active; no unchanged
retry of the1800s task is accepted.
