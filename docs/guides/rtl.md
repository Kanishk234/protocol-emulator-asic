# RTL

[`tt_um_tripwire.v`](../../src/tt_um_tripwire.v) is the Tiny Tapeout top module.
[`trw_chip.v`](../../src/trw_chip.v) connects the host, lanes, fabric, memory and pins.

| Block | Source to start with | What it does |
| --- | --- | --- |
| Host | [trw_spi.v](../../src/trw_spi.v), [trw_host.v](../../src/trw_host.v) | Receives SPI transactions and applies register and memory access rules. |
| Lanes | [trw_lane.v](../../src/trw_lane.v), [trw_slots.v](../../src/trw_slots.v), [trw_alu.v](../../src/trw_alu.v) | Selects ready reflexes, executes actions and steps SRAM routines. |
| Channels | [trw_fabric.v](../../src/trw_fabric.v), [trw_chan_prod.v](../../src/trw_chan_prod.v), [trw_chan_port.v](../../src/trw_chan_port.v) | Routes tokens and tracks consumption, filtering and tap drops. |
| Memory | [trw_sram.v](../../src/trw_sram.v) | Gives the host and lanes scheduled access to shared SRAM. |
| Pins | [trw_pins.v](../../src/trw_pins.v), [trw_pin_unit.v](../../src/trw_pin_unit.v) | Assigns pads to pin units and selects the timing engine for each mode. |
| Timing engines | [trw_pin_tx.v](../../src/trw_pin_tx.v), [trw_pin_rx.v](../../src/trw_pin_rx.v), [trw_pin_bs.v](../../src/trw_pin_bs.v) | Drives scheduled signals and samples input streams. |

The [architecture contract](../design/ARCHITECTURE.md) defines the block
interfaces. [trw_defs.vh](../../src/trw_defs.vh) is generated from the
[encoding specification](../../spec/tripwire.yaml). See the
[verification guide](verification.md) for tests, and the
[physical design guide](physical-design.md) for the flow inputs
that also live in `src/`.
