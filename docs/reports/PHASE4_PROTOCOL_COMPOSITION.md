# Native protocol composition progress

Newest accepted milestone: [controller ACK/NACK delivery](PHASE4_I2C_CONTROLLER_RESPONSE.md)
48871205442 and [native first-NACK completion](PHASE4_I2C_FIRST_NACK.md)
48871812591 independently pass unbounded safety, covers and actual controls.
The former uses a cold reduced-L1 boundary; the latter supplied native inputs.
Actual native-L1/controller and extended service-window integration is now
implemented in separate research graphs, not yet accepted. Both aggregate
compiler flags remain false; full L5b and Phase4 coverage gates remain open.
Older pending status paragraphs below retain historical source/date scope.


Newest checkpoint: [native wait/readiness](PHASE4_I2C_READ_READY.md) is accepted;
controller wire ACK/NACK remains unaccepted pending unbounded induction in
48867733247. Older finite checks/controls do not replace this obligation. Actual
later native-memory service, second wire data, warm/repeated/write/recovery and
compiler comparison remain. Aggregate compiler flags stay false. Official
combined-source GDS and extracted timing pass; see
[the physical review](PHASE4_FIXED_OFFICIAL_GDS_48824673378.md). No L5b gate closes.
The older dated run statuses below retain their original source/date scope.


December11 latest: [conditional native-L1 cold first-byte composition](PHASE4_I2C_COLD_INTERFACE.md)
and [native write/page-wrap component](PHASE4_I2C_WRITE_BYTE.md) now pass
independent review. Actual controller ACK/NACK/later data, warm/repeated/write
wire delivery/recovery and whole compiler agreement remain open. Both aggregate
flags remain false; Phase4 stays3/9. Combined-source GDS48824673378 is still
running; no physical pass inferred. Older run-status paragraphs below are history.


December 10 update: affected cold-wire receipts have been refreshed for the RX
event/sample fix on `fix/rx-phase-reset-current`; earlier receipts retain their
named source scope. The new
[actual L1 cache-advance proof](PHASE4_I2C_ADVANCE_READ.md) establishes unbounded
component safety through all seven SRAM accesses and the native return endpoint
under cold/supplied-input/one-clock-return/four-clock-grant premises. Its two
covers are independently decoded and both deliberate fault controls fail.
First-byte/owner independent reviews and the finite actual-L1 wire witness
also pass on current RX; see [the refresh receipt](phase4_i2c_rx_fix_refresh.json).
Later wire/memory composition remains open; both aggregate flags stay false.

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

## December 6 projection and integration checkpoint

The [native EVENT projection](PHASE4_I2C_EVENT_PROJECTION.md) proves that removing
only EVENT timestamp bits preserves the compiled L0 boundary behavior under
its explicit release premises. Both covers and semantic controls pass. This
allows a source-checked abstraction without changing production RTL.

The separate `formal/props/i2c_first_address.sv` integration draft connects raw
pads, guard, real blocking release, L0 and fabric, and validates the reduced L1
and projection source bindings. It still hits the 180-second safety budget.
Its final source has no accepted safety/cover/control package. Earlier endpoint
covers and passing helper tests are not substituted for that missing result.
The wire-RX and later-memory compiler-premise flags remain false. Read-data,
later SRAM operations, queued responses and recovery remain open.

## December 6 first-address command boundary

The [raw START/address integration](PHASE4_I2C_FIRST_ADDRESS.md) now passes
unbounded k-induction, three covers and three actual service-path fault
controls. It connects native U0 wire RX and blocking producer release through
compiled L0/full fabric and native guard to first ACK command availability.
The proved EVENT timestamp projection and CTRL-only L1 reduction are source-
and image-checked, and their boundary premises are asserted on the graph.
The endpoint remains before native U0 ACK consumption/waveform; later reads,
queued responses, SRAM operations and recovery still require composition.
Both aggregate compiler-premise flags remain false. No whole L5b gate closes.

## Cold reply and finite first-ACK wire follow-up

The [cold L1 first reply](PHASE4_I2C_FIRST_CACHED_REPLY.md) passes unbounded
PDR, three covers and a wrong-reply fault control. It ends before SRAM access,
so later outputs are not assumed absent in the ACK composition prototype.
[Three native wire witnesses](PHASE4_I2C_ACK_WITNESS.md) use actual L1 and exact
compiled synchronous read-only SRAM contents; independent decoding verifies
address, ninth-clock ACK/NACK, command release and own-ACK suppression.
They remain finite schedules. Actual and reduced symbolic ACK attempts time out
at unchanged budgets; neither is accepted or added to required CI. Later memory,
queued replies and recovery remain open. Both compiler-composition flags stay false.

## Conditional first wire-ACK continuation

The [first-command](PHASE4_I2C_FIRST_COMMAND.md), [cold read-command](PHASE4_I2C_FIRST_READ_COMMAND.md)
and [first wire-ACK](PHASE4_I2C_FIRST_ACK_RELEASE.md) scopes now pass unbounded
induction, all endpoint covers and real semantic fault controls. The final graph
connects raw native RX, compiled L0/full fabric/guard, the proved cold-L1 response
boundary and native TX through ACK setup/hold/release and suppression of own ACK.
Its independent cover decoder checks wire/address/command/release observations.

This advances the old first-address availability endpoint under explicit static,
START/clock and direct-guard-feedback premises. Later boundary outputs remain
unrestricted. It does not instantiate the full owner mux or establish read-byte
completion, later SRAM/queued/repeated/warm transactions or recovery. The restored
published prerequisite artifacts allow the existing compiler-premise audit to
pass again; its two full-composition flags remain false. Full L5b stays open.

December 7 continuation: the conditional [cold first read-byte theorem](PHASE4_I2C_FIRST_READ_BYTE.md)
passes unbounded safety, decoded read/write/nonmatch covers and actual fault
controls through initial FF-byte tail release. It retains the cold-L1 reduction
and direct guard; controller ACK/NACK, later SRAM/queued/warm/repeated/recovery
and full owner-mux composition remain open. No complete I2C/L5b claim follows.
The [all-port tap campaign](PHASE4_CHIP_TAP_SATURATION.md) passes both native simulators and adds 550 exact
chip observations. Current chip union: 1,565 observed, 695 source explanations,
94 proof explanations, 1,446 unreviewed of 3,800 original zeros. No source/proof
explanation is counted as an exercised direction. Phase 4 remains 3/9.

The subsequent [native pad-owner extension](PHASE4_I2C_READ_PAD_OWNERS.md)
passes unbounded safety (46.519 s), complete read cover (89.261 s, step 204) and
actual stolen-owner FAIL/VCD (20.478 s). Independent decoding checks the FF byte
and actual owner/level/OE/feedback samples. This closes the direct-feedback mux
gap for that cold prefix only; controller responses, later data/memory/queued/
warm/repeated/recovery obligations and whole I2C/L5b remain open.

[Finite actual-L1 cold-read evidence](PHASE4_I2C_NATIVE_READ_WITNESS.md) now
independently decodes the full FF byte, real owner routing and exact native SRAM
returns through advance_read completion (pointer 1/cache FF/M_WAIT). This uses
actual compiled L1, but is a fixed finite witness, not unbounded native-L1
acceptance or later/controller/recovery composition. L5b remains open.
