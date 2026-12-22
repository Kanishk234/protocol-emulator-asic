# Protocol evidence

The same TRIPWIRE design runs each example by loading a different
firmware image. Start with the required protocols below. The linked
reports describe the conditions, checker and exact revision for each
result. [Firmware catalog](../programs/README.md)

| Protocol | Demonstrated behavior | Evidence |
| --- | --- | --- |
| UART | 8N1 transmission at 9600, 115200 and 1 Mbaud in the release top-port test. Separate cases check reception and framing errors. | [Release tests](reports/PHASE6_RELEASE_CANDIDATE.md), [UART multicast](reports/PHASE3_UART_MULTICAST.md) |
| SPI | Controller and target transfers. The later firmware matrix adds controller modes 0–3 and 8- and 16-bit words. | [Firmware matrix](reports/PHASE4_FIRMWARE_MATRIX.md), [SPI flash target](reports/PHASE3_SPI_MEMORY.md) |
| I²C | Controller transactions and target operation. SRAM-backed target cases cover read/write, repeated START and selected recovery scenarios. | [Memory target](reports/PHASE3_I2C_MEMORY.md), [guarded target](reports/PHASE3_I2C_GUARD.md), [program proofs](reports/phase4_l5b_combined_ci_1412f52b.json) |

The [v1.0 ASIC run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987834801)
passed the three official top-port gate-level tests. The extended
22-case and 28-case replays below ran on the earlier netlist identified
by [GDS 47246278170](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278170).
Their receipts retain the tested revision, inputs and decoder checks.
[Protocol replay receipt](reports/phase3_main_protocol_replay_47269784566.json) ·
[Showcase replay receipt](reports/phase3_main_showcase_replay_47269784558.json)

These are digital simulation results for named scenarios. See the
[verification limits](VERIFICATION.md#limits) for SDF, BITSYNC and hardware scope.

## The 22 routed protocol cases

The identifiers below omit the common `test_l3_` prefix in
`test_internal/chip/test_l3.py`. Use the source and detailed reports for rates,
mode choices and stimulus, rather than treating these labels as complete specs.

| Demonstrated behavior | Case identifier |
|---|---|
| UART transmission | `uart_tx` |
| UART reception and framing errors | `uart_rx_framing` |
| MIDI transmission | `midi_tx` |
| DMX transmission | `dmx_tx` |
| WS2812 transmission | `ws2812_tx` |
| DShot transmission | `dshot_tx` |
| Servo pulse generation | `servo_pwm` |
| I2S transfer | `i2s` |
| SPI controller | `spi_controller` |
| I2C controller | `i2c_controller` |
| SPI target | `spi_target` |
| I2C target | `i2c_target` |
| PS/2 device-to-host | `ps2_device_to_host` |
| PS/2 host-to-device | `ps2_host_to_device` |
| 1-Wire ROM read | `onewire_read_rom` |
| JTAG IDCODE | `jtag_idcode` |
| SMBus word transfer with PEC | `smbus_word_pec` |
| SWD identification read with WAIT/retry | `swd_dpidr_read_with_wait_retry` |
| HDLC transmit loopback | `hdlc_tx_loopback` |
| LIN commander publish/response | `lin_commander_publish_response` |
| CAN standard frame and ACK | `can_standard_frame_and_ack` |
| NEC infrared repeat reception | `ir_nec_repeat_rx` |

A scenario passing here does not promote every model-only feature or example
program to routed ASIC support. The [old September roadmap](reports/PROTOCOL_SUPPORT.md)
retains those exploration claims separately.

## The 28 additional cases

| Group | Cases | Scope |
|---|---:|---|
| Memory | 4 | Volatile I2C memory, guarded recovery and port-level ACK timing |
| Personalities | 6 | SPI memory subset, UART bridge, 1-Wire overdrive and PS/2 framing |
| Recordings | 3 | Third-party UART, I2C and SPI captures replayed digitally |
| Metamorphic relations | 13 | UART/SPI/I2C LOOP, IDLE, TAP, PERM and SCALE under D-191 premises |
| Independent peer | 2 | I2C memory target driven by the pinned third-party controller |

RTL-internal monitors are not relabeled as routed tests. The port-level ACK
case is included; the ACK-entry monitor and SRAM rotation internals retain their
separate RTL/formal evidence. The receipt lists the exact selected cases.

## Additional Phase 3 showcase

The SRAM-backed I2C memory personality is verified separately from the historical 22-case run. It passes the independent model, chip RTL and the exact official final netlist at 400 kHz and 1 MHz, including the short-high waveform, with required sigrok decoding. See [its scope and hashed evidence](reports/PHASE3_I2C_MEMORY.md). This is volatile immediate-write memory, not full EEPROM conformance; the [independent RTL peer](reports/PHASE3_I2C_PEER.md) passes. The [guarded deadline evidence](reports/PHASE3_I2C_DEADLINE_EVIDENCE.md) now combines conditional compiler bounds and observed workload premises for the finite I2C showcase checkpoint. Generalized arrival/deadlock certificates remain open.

A separate [guarded memory personality](reports/PHASE3_I2C_GUARD.md) uses existing U1 and reserved output uo7 for select/abort recovery. Its finite recovery tests and replay status are recorded separately; the original one-unit example retains its documented late-ACK limitation. No hardware or full protocol-conformance claim is added.

The [SPI memory personality](reports/PHASE3_SPI_MEMORY.md) serves READ/FAST_READ
from a host-loaded 256-byte volatile window using one lane and two existing
units. Model, both RTL simulators and the exact official final netlist pass at
250/333/500 kHz, including dummy/address/wrap checks and tested abort recovery.
Independent spi/spiflash decoding validates complete captures. Mode, CS timing,
address aliasing and unspecified header output are explicit in the report; this
is a read-only command subset with no program/erase or nonvolatile behavior.

The [1-Wire master profiles](reports/PHASE3_ONEWIRE_OVERDRIVE.md) pass genuine
standard-speed overdrive entry, idle host reload, overdrive reset/ROM read and
standard reset/exit on model, both RTL simulators and the exact official netlist.
The ROM-layer peer, presence/absence cases and independent unmodified decoding
are documented separately from the retained standard-only example. One stock
decoder recovery warning has a reproduced timestamp-bookkeeping cause and
explicit edge evidence; analog bus behavior and other device functions remain
outside the claim.

PS/2 now has [explicit framing-fault and raw-capture evidence](reports/PHASE3_PS2_FRAMING.md): 144 model scenarios plus three focused tests passing on both RTL simulators and the exact official netlist. The recorder-only clock workaround is removed; an unmodified pinned upstream sigrok decoder checks actual captures. The raw-clock oracle covers malformed starts separately. Retained WS2812 evidence applies to the classic WS2812B table, and DShot to the named rates/checker tolerances; neither establishes universal device compatibility. The all-L3-sigrok checkpoint is complete for its declared coverage; see the [decoder coverage report](reports/PHASE3_L3_DECODER_COVERAGE.md).

The [UART multicast showcase](reports/PHASE3_UART_MULTICAST.md) passes both 115200/460800 profiles on both RTL simulators and the exact official netlist: validated bytes and raw framing-error tokens go to the host, while a second lane echoes only valid bytes. Host capture is blocking and needs servicing; it is not an SRAM recorder or unbounded buffering. Six output captures independently decode.

[Three complete real-device recordings](reports/PHASE3_RECORDED_CAPTURES.md) now replay at their source rate through the model, both RTL simulators and exact official netlist: STM32 UART, PCA9571 I2C and CC1101 SPI. Results match independent sigrok decoding of the original SR files. SPI stores up to64bytes using existing SRAM before host readback; its former live-forwarding failure is preserved as a negative control. These are simulations with third-party hardware captures, not measurements of TRIPWIRE silicon or coverage of the entire archive.
