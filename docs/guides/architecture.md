# How TRIPWIRE works

When TRIPWIRE receives a UART byte, a pin unit can hand that byte to a
lane. The lane can forward it, respond to it, or pass it to the host
over SPI. Load a different firmware program and the same chip can talk
to a flash device or respond to an I²C controller.

The hardware has two lanes, four pin units, a channel fabric, and
512 words of 16-bit SRAM for routines and data. The qualified design
runs at 50 MHz in 8×4 Tiny Tapeout CMOS5L tiles.

## The parts

| Part | Job |
|---|---|
| Pin unit | Sample inputs, generate events and schedule output changes |
| Token | Carry 16 bits of data and a 2-bit kind: DATA, CTRL, EVENT or ERR |
| Channel fabric | Deliver tokens to the consumers configured to receive them |
| Lane | Test conditions and execute the selected action |
| Reflex slot | Hold one condition/action instruction; each lane has 12 slots |
| SRAM routine | Run a longer instruction sequence on a lane |
| Host | Load firmware and configuration, start/stop lanes, and inspect state over SPI |

The pin units do not run firmware themselves. Firmware configures their timing
and modes, then lanes send commands such as a data word or a scheduled level
change. U0 includes PULSE, carrier and BITSYNC capabilities. U1–U3 retain the
lean serial, clock and event primitives. There is no dedicated UART, SPI or I2C
hardware block.

## A UART echo

1. A pin unit samples the incoming serial signal. Once it has received a byte,
   it makes a DATA token available.
2. A lane subscribed to that producer sees the token. A ready reflex instruction
   forwards the byte to an output channel.
3. A transmitting pin unit takes the token and generates the configured serial
   waveform.

Receiving an entire byte takes the time required by that UART framing and baud
rate. Processing a received token and transmitting the reply add their own
latencies. These are separate quantities.

In the UART multicast example, the receive lane publishes a token to a
channel shared by the host and the echo lane. The host sees both valid
bytes and framing errors. The echo lane only forwards valid bytes.

```mermaid
flowchart LR
    RX["RX pin unit"] --> C["Receive lane"]
    C --> F["Multicast channel"]
    F --> HOST["Host output"]
    F --> E["Echo lane"]
    E --> TX["TX pin unit"]
```

## How a lane chooses work

A lane checks its reflex conditions together each clock. Conditions can inspect
available input tokens, lane state and flags. Priority and readiness determine
which instruction fires. This path does not fetch instructions from memory.

A reflex performs one small action, such as comparing a value, updating a
register or sending a token. Longer work uses a routine in SRAM. Routine
execution shares the lane with reflex work; urgent reflexes can take priority
under the documented arbitration rules. The two lanes and host receive fixed
SRAM access slots.

This gives firmware a way to handle urgent events alongside longer tasks. It
does not make every response a fixed number of clocks: input detection,
competing instructions, output availability, routines and memory access all
matter. The seven-clock reaction target has specific scheduling and free-output
premises. Program-specific timing is checked separately; it is not a universal
wire-to-wire guarantee. See the [verification contract](../design/VERIFICATION.md)
and [compiler evidence](../CLAIMS.md#phase-3-compiler-gate-evidence).

## Why use a channel fabric?

A consumer selects a producer and accepts the token kinds it needs. Several
consumers can subscribe to the same producer, which is the multicast feature.
For example, a received token can be used by a forwarding lane and observed by
another consumer.

A blocking subscriber holds the producer until it has consumed the token. A tap
observes without blocking, but can miss tokens; those drops are reported. A
host-capture path is not automatically an unlimited or nonblocking recorder.
Firmware must account for service rate, storage and backpressure.

## Loading a program

After reset, the host loads reflex slots, routine words, pin settings and
channel bindings, then starts the lanes. Shared SRAM and pin-configuration
writes require all lanes halted. Slot and lane-register writes require their
target lane halted. These write-admission rules are part of the hardware contract.
Programs must be reloaded after the design loses power, including deselection
on the demo board.

The host uses three input pins and two output pins, leaving 19 digital protocol
pads assigned through owner registers. The board still needs the external
components required by each bus, such as I2C pull-ups or suitable transceivers.

## What has actually been checked?

The [v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0) passed the official
GDS flow, precheck and gate-level tests. The [protocol matrix](protocols.md)
identifies which scenarios were exercised on the release and in earlier
extended replays.

Version 1.1 also [runs on a PYNQ-Z2 FPGA board](../../fpga/pynq-z2/RESULTS.md)
with test devices inside the same FPGA. Three real devices worked with it: an audio
chip on the same board, a TV and, for one laptop out of two, the identity of a monitor.
We have no measured TRIPWIRE silicon. Internal 20 ns clocks are not a claim about
external pad delays or universal protocol compatibility.

## Read next

- [Development guide](../DEVELOPMENT.md): compile an example and run checks.
- [Architecture](../design/ARCHITECTURE.md): exact state, channel and timing rules.
- [ISA](../design/ISA.md): instruction encodings and execution semantics.
- [Evidence index](../reports/README.md): accepted results and investigation history.
