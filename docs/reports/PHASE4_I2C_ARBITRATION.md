# I2C write-side arbitration and controller timing

`programs/i2c_controller_arbitration.trw` is a separate write-side example on
the qualified hardware. Its final timing fixes use one lane, 12 reflex slots,
two existing pin units and 153 SRAM words including the entry table. It adds
no RTL. The original controller retains reads and repeated START; its default
PERIOD is now 130 so the low phase meets Fast-mode's 1.3 us minimum.

The prototype uses LEVEL/WAIT/SAMPLE and ordinary lane comparisons. A mismatch
returns ERR 1 and stops issuing clocks/data. After the winner's STOP it waits
through bus-free time before retrying. SCL's high interval starts from the
observed rise after stretching; START waits for its scheduled SDA edge before
starting SCL; STOP preserves a queued bus-free interval.

| Host token | Operation or reply |
|---|---|
| EVENT 0 | START; a queued retry waits for the winner's STOP |
| DATA byte | Write eight bits and sample ACK/NACK |
| EVENT 0x8000 | STOP when the bus is owned |
| DATA reply | ACK=0 or NACK=1 |
| ERR 1 reply | Lost arbitration |

The host waits for each byte reply before queuing another byte. Reads, repeated
START and arbitrary multi-controller clock synchronization are outside this
prototype's scope. The existing controller remains the fuller example.

The [current progress receipt](phase4_i2c_arbitration_progress.json) records 36
model checks and 35 checks per RTL simulator and on the exact qualified netlist. It covers all eight loss positions,
ACK/NACK, short/long stretching, and two transactions with back-to-back physical
host STOP/START writes. Model fault controls reject wrong data, an unsafe low
time, missing bus-free time and premature SCL startup. Independent targets,
sigrok, timing assertions and native status checks remain required.

The sampled timing oracle uses [UM10204 Table 11](https://www.nxp.com/docs/en/user-guide/UM10204.pdf):
low/high/cycle, data setup, START hold, STOP setup and bus-free time at 20 ns per
clock. Recommended Standard/Fast settings are PERIOD=500/130. Explicit 124-clock
cases remain functional stress settings, not Fast-mode timing-compliance
claims. Analog rise/fall, thresholds and silicon behavior are outside the tests.

The final 35-case qualified-netlist replay passes with zero failures/skips; its
exact netlist/four-model inputs were rechecked after completion. This functional
replay has no SDF annotation and does not replace physical signoff. Older qualification
is preserved in [the a7a58a9 loss-only receipt](phase4_i2c_arbitration_loss_baseline_a7a58a9.json);
it does not qualify the final timing corrections. No combined coverage/Phase 4
exit item is closed by this report. See [the handoff](../HANDOFF.md) for the retained
log paths and exact remaining obligations.
