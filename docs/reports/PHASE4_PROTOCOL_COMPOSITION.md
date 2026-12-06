# Native protocol composition progress

The results below prove conditional components on unchanged RTL. The combined
L5b exit item remains open. Complete command lines and next steps are in the
[handoff](../HANDOFF.md).

| Component | Evidence | Scope still outside the proof |
|---|---|---|
| SPI lane to native transmitter, one byte | [Receipt](phase4_spi_program.json); safety, covers and wrong-bit control pass | Arbitrary transactions, CS/owner behavior and physical host timing |
| SPI lane to native transmitter, two bytes | [Receipt](phase4_spi_burst_composition.json); safety, both completion covers and fault controls pass | Bytes publish at clocks 2/12, at most one competing EVENT; continuously selected, HOST_OUT ready, first sample >=8 clocks after first publication, high/low >=2 clocks |
| Repeated SPI bytes through native RX, lane, TX and pad owners | [Report](PHASE4_SPI_TRANSACTIONS.md), [receipt](phase4_spi_transactions.json); unbounded safety, two covers, four concrete controls | HOST_OUT drained; eight-clock first sample, high/low >=2, five tail plus five gap clocks. Complete-byte CS changes only; a fast-abort overrun counterexample is preserved |
| I2C CTRL-only memory prefix and first ACK | [Receipt](phase4_i2c_prefix_composition.json); native lemmas, covers and three fault controls pass | Abstract RX tokens; native wire RX, U0 waveform, later transactions and SRAM data |
| I2C raw sampled pads to RX producer | [Receive-side lemma](PHASE4_I2C_WIRE_RX.md); native safety, two complete transfer covers and three fault controls pass | Continuously selected, no TX/restart, immediately drained; guard selection, TX echo/framing and actual fabric release remain separate |
| I2C ACK TX with RX feedback | [Combined lemma](PHASE4_I2C_ACK_RX.md); unbounded induction, complete ACK/NACK transfer covers and two fault controls | Continuous selection, immediate drain and supplied response commands; no lane/guard/memory delivery or read-data transmission proof |
| I2C ACK/NACK setup and hold | [Nine-clock command window](phase4_i2c_ack_command_window.json); both original 400 kHz/1 MHz profiles and suppress-ACK control pass | Initially idle/selected transmitter, one response; command-delivery and selection premises must hold |
| Default UART RX | [Accepted conditional subproperty](PHASE4_UART_ACCEPTANCE.md) | Explicit receive-only/host-drain premises; new 8E1 image is outside this theorem |

## Why the smaller proofs are valid

The SPI input timer saturates at 15 rather than 63. A separate unbounded proof
shows identical publication predicates at clocks 2/12, including arbitrary run
pauses; a deliberately too-small timer fails. Byte-by-byte assertions and
additional proved monitor invariants help PDR. Native RTL and allowed SCK
inputs are unchanged.

The I2C memory lemma proves immediate CTRL consumption, no output tokens and no
SRAM access for that prefix. The L0/full-fabric/guard proof then asserts the
CTRL-only boundary before the first ACK, using the proved L1 behavior. Matching
A0/A1 addresses deliver ACK DATA to U0.tx within six clocks of RX publication
for any event gap >=40 clocks; nonmatching addresses produce none. The real
guard must toggle and return selected. Dequeue removal, spurious memory-lane
output and a missing guard subscription each produce real counterexamples.
This composes a prefix guarantee, not later memory transactions.

## Timing-premise reconciliation

The [compiler/native audit](PHASE4_COMPILER_PREMISES.md) matches the isolated
four-clock address and two-clock write responses. Full-fabric first-address
availability has a conservative six-clock bound from RX publication. Adding
the assumed three-clock wire-to-RX path requires command availability by nine.
The older transmitter proof covered eight. The new proof covers nine with the
same response-edge, sample-edge, setup and hold requirements. No signoff gate
or physical timing constraint changes.

The receive-only wire lemma proves 8/1 framing and the three-clock observer
number under its explicit premises. The combined ACK/RX lemma now checks native
single-bit response transmission and echo suppression with supplied commands.
Guard-to-U0 selection, actual producer release and lane/fabric/memory delivery
must still be connected. Read-data transmission and later transactions remain open.
The compiler retains `entry_premises_proven: false`; neither this audit nor the
local lemmas become an unconditional pin-to-pin guarantee.
