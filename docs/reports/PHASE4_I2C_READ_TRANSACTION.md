# Native cold read transaction through STOP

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
