# Protocol evidence

The same TRIPWIRE design runs each example by loading a different
firmware image. Start with the required protocols below. The linked
reports describe the conditions, checker and exact revision for each
result. [Firmware catalog](../../programs/README.md)

| Protocol | Demonstrated behavior | Evidence |
| --- | --- | --- |
| UART | 8N1 transmission at 9600, 115200 and 1 Mbaud in the release top-port test. Separate cases check reception and framing errors. | [Release tests](../reports/PHASE6_RELEASE_CANDIDATE.md), [UART multicast](../reports/PHASE3_UART_MULTICAST.md) |
| SPI | Controller and target transfers. The later firmware matrix adds controller modes 0–3 and 8- and 16-bit words. | [Firmware matrix](../reports/PHASE4_FIRMWARE_MATRIX.md), [SPI flash target](../reports/PHASE3_SPI_MEMORY.md) |
| I²C | Controller transactions and target operation. SRAM-backed target cases cover read/write, repeated START and selected recovery scenarios. | [Memory target](../reports/PHASE3_I2C_MEMORY.md), [guarded target](../reports/PHASE3_I2C_GUARD.md), [program proofs](../reports/phase4_l5b_combined_ci_1412f52b.json) |

The [v1.1.0 ASIC run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934)
passed the three official top-port gate-level tests. The 22 and 28 cases
below passed on the same netlist, the submitted one, without delays. The
receipts give its SHA-256, the inputs and the decoder checks.
[Protocol replay receipt](../reports/phase3_host_out_protocol_replay_51461985884.json) ·
[Showcase replay receipt](../reports/phase3_host_out_showcase_replay_51461990642.json)

The programs for 10BASE-T frames, PDM and BiSS-C were written after the hardware was
frozen. Low-speed USB is older, and only its version with a UART is new. [USB and Ethernet demos](../reports/LINK_DEMOS.md) ·
[PDM and BiSS-C](../reports/FROZEN_RTL_CHALLENGE.md) ·
[16 protocols picked at random](../reports/RANDOM_DRAW.md)

These are digital simulation results for named scenarios. See the
[verification limits](verification.md#limits) for SDF, BITSYNC and hardware scope.

## The 22 routed protocol cases

Each row lists a scenario in the recorded routed suite. The test
source gives the exact settings, reference peer and assertions.
For executable model examples, use the [firmware recipes](../../programs/RECIPES.md).

| Protocol | Role | Checked behavior | Test |
| --- | --- | --- | --- |
| UART | TX | 8N1 at 9600, 115200 and 1 Mbaud | [`uart_tx`](../../test_internal/chip/test_l3.py#L96) |
| UART | RX | Framing error reporting at 115200 and 460800 baud | [`uart_rx_framing`](../../test_internal/chip/test_l3.py#L118) |
| SPI | Controller | Mode 0 transfers at three clock periods | [`spi_controller`](../../test_internal/chip/test_l3.py#L411) |
| SPI | Target | Mode 0 byte exchange and chip-select events, about 400 kHz | [`spi_target`](../../test_internal/chip/test_l3.py#L498) |
| I²C | Controller | Transactions with and without clock stretching | [`i2c_controller`](../../test_internal/chip/test_l3.py#L443) |
| I²C | Target | Addressed transfer at 400 kHz and 1 MHz | [`i2c_target`](../../test_internal/chip/test_l3.py#L536) |
| MIDI | TX | Note and control messages at 31,250 baud | [`midi_tx`](../../test_internal/chip/test_l3.py#L145) |
| DMX | TX | 250 kbaud slot data, BREAK and mark-after-break | [`dmx_tx`](../../test_internal/chip/test_l3.py#L169) |
| WS2812 | TX | Two GRB frames with checked pulse lengths | [`ws2812_tx`](../../test_internal/chip/test_l3.py#L198) |
| DShot | TX | Packets and checksums at rates 150, 300, 600 and 1200 | [`dshot_tx`](../../test_internal/chip/test_l3.py#L244) |
| Servo PWM | TX | 20 ms frames and host-controlled pulse width | [`servo_pwm`](../../test_internal/chip/test_l3.py#L323) |
| I²S | TX/RX | 16-bit stereo at 48, 96 and 192 kHz | [`i2s`](../../test_internal/chip/test_l3.py#L355) |
| PS/2 | Host | Receives a device frame | [`ps2_device_to_host`](../../test_internal/chip/test_l3.py#L596) |
| PS/2 | Host | Sends a frame and checks the device response | [`ps2_host_to_device`](../../test_internal/chip/test_l3.py#L631) |
| 1-Wire | Controller | Reads a device ROM | [`onewire_read_rom`](../../test_internal/chip/test_l3.py#L655) |
| JTAG | Controller | Reads IDCODE | [`jtag_idcode`](../../test_internal/chip/test_l3.py#L695) |
| SMBus | Controller | Writes and reads a word with packet error checking | [`smbus_word_pec`](../../test_internal/chip/test_l3.py#L739) |
| SWD | Controller | Reads DPIDR with WAIT and retry handling | [`swd_dpidr_read_with_wait_retry`](../../test_internal/chip/test_l3.py#L796) |
| HDLC | Loopback | Frame flags, stuffing and FCS at 100 kbit/s | [`hdlc_tx_loopback`](../../test_internal/chip/test_l3.py#L853) |
| LIN | Commander | Protected-ID header and responder checksum in a 100 kbaud digital test profile | [`lin_commander_publish_response`](../../test_internal/chip/test_l3.py#L921) |
| CAN | Node | Standard data frame, ACK and CRC at 125 kbit/s | [`can_standard_frame_and_ack`](../../test_internal/chip/test_l3.py#L965) |
| NEC infrared | RX | Recognizes the repeat pulse sequence | [`ir_nec_repeat_rx`](../../test_internal/chip/test_l3.py#L1015) |

In these tests the other device changes its lines in step with the chip's clock. A real one does not. We ran the same tests with
uncertain inputs too: SWD then works up to 7.1 MHz and eSPI up to 10 MHz, an SPI controller has to pull chip select low 80 ns before its first clock
edge, and SDA has to change after SCL falls. [Report](../reports/INPUT_UNCERTAINTY.md)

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

## I²C on v1.2: targets on U1, controllers elsewhere

A controller can stop, or start again, while the target's ACK for the last byte still waits in the pin unit. On v1.1.0 that ACK
goes out in the next message, and the target misses it. On v1.2, U1 drops such an answer at START and STOP (rule P46 in
[ARCHITECTURE.md](../design/ARCHITECTURE.md)). So:

- **An I²C target goes on U1.** `i2c_target`, `i2c_target_eeprom`, `edid_monitor` and `uart_spi_i2c` do that. On another unit it
  works as on v1.1.0.
- **An I²C controller stays off U1.** Its own START and STOP would drop its next byte. `i2c_controller`, `smbus`, `tm1637_display`
  and `volume_control` use U0.

## Extended protocol demonstrations

The SRAM-backed I2C memory personality is verified separately from the historical 22-case run. It passes the independent model, chip RTL and the exact official final netlist at 400 kHz and 1 MHz, including the short-high waveform, with required sigrok decoding. See [its scope and hashed evidence](../reports/PHASE3_I2C_MEMORY.md). This is volatile immediate-write memory, not full EEPROM conformance; the [independent RTL peer](../reports/PHASE3_I2C_PEER.md) passes. The [guarded deadline evidence](../reports/PHASE3_I2C_DEADLINE_EVIDENCE.md) now combines conditional compiler bounds and observed workload premises for the finite I2C showcase checkpoint. Generalized arrival/deadlock certificates remain open.

A separate [guarded memory personality](../reports/PHASE3_I2C_GUARD.md) uses existing U1 and reserved output uo7 for select/abort recovery. Its finite recovery tests and replay status are recorded separately; the original one-unit example retains its documented late-ACK limitation. No hardware or full protocol-conformance claim is added.

The [SPI memory personality](../reports/PHASE3_SPI_MEMORY.md) serves READ/FAST_READ
from a host-loaded 256-byte volatile window using one lane and two existing
units. Model, both RTL simulators and the exact official final netlist pass at
250/333/500 kHz, including dummy/address/wrap checks and tested abort recovery.
Independent spi/spiflash decoding validates complete captures. Mode, CS timing,
address aliasing and unspecified header output are explicit in the report; this
is a read-only command subset with no program/erase or nonvolatile behavior.

The [1-Wire master profiles](../reports/PHASE3_ONEWIRE_OVERDRIVE.md) pass genuine
standard-speed overdrive entry, idle host reload, overdrive reset/ROM read and
standard reset/exit on model, both RTL simulators and the exact official netlist.
The ROM-layer peer, presence/absence cases and independent unmodified decoding
are documented separately from the retained standard-only example. One stock
decoder recovery warning has a reproduced timestamp-bookkeeping cause and
explicit edge evidence; analog bus behavior and other device functions remain
outside the claim.

PS/2 now has [explicit framing-fault and raw-capture evidence](../reports/PHASE3_PS2_FRAMING.md): 144 model scenarios plus three focused tests passing on both RTL simulators and the exact official netlist. The recorder-only clock workaround is removed; an unmodified pinned upstream sigrok decoder checks actual captures. The raw-clock oracle covers malformed starts separately. Retained WS2812 evidence applies to the classic WS2812B table, and DShot to the named rates/checker tolerances; neither establishes universal device compatibility. The all-L3-sigrok checkpoint is complete for its declared coverage; see the [decoder coverage report](../reports/PHASE3_L3_DECODER_COVERAGE.md).

The [UART multicast showcase](../reports/PHASE3_UART_MULTICAST.md) passes both 115200/460800 profiles on both RTL simulators and the exact official netlist: validated bytes and raw framing-error tokens go to the host, while a second lane echoes only valid bytes. Host capture is blocking and needs servicing; it is not an SRAM recorder or unbounded buffering. Six output captures independently decode.

[Three complete real-device recordings](../reports/PHASE3_RECORDED_CAPTURES.md) now replay at their source rate through the model, both RTL simulators and exact official netlist: STM32 UART, PCA9571 I2C and CC1101 SPI. Results match independent sigrok decoding of the original SR files. SPI stores up to64bytes using existing SRAM before host readback; its former live-forwarding failure is preserved as a negative control. These are simulations with third-party hardware captures, not measurements of TRIPWIRE silicon or coverage of the entire archive.
