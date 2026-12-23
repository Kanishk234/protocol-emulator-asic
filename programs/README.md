# Firmware examples

Start with [UART](uart.trw) for a compact send/receive program. For SPI,
compare the [controller](spi_controller.trw) and [target](spi_target.trw).
The [I²C memory target](i2c_target_eeprom.trw) shows how reactive slots
work alongside SRAM routines. The [quickstart](../README.md#run-uart)
compiles and checks the UART example. The [protocol recipes](RECIPES.md)
also give runnable SPI and I²C checks with expected results.

The catalog describes firmware roles, resources and model checks. Use the
[protocol matrix](../docs/guides/protocols.md) for RTL and routed-netlist
results and the tested conditions. For syntax and loading instructions, see
the [toolchain guide](../docs/guides/toolchain.md).

`analysis/i2c_memory_response.json` holds opt-in conditional lane-token response
queries for the two memory examples at default address 0x50. It is analysis data,
not loaded firmware. See [the 4/2-clock bounds and their assumptions](../docs/reports/PHASE3_ACK_TOKEN_BOUND.md).

`analysis/i2c_memory_linked_budget.json` additionally declares edge-gap and setup
requirements for the opt-in `--linked-budget` analysis at a 20 ns clock. The
[conditional edge budget](../docs/reports/PHASE3_ACK_EDGE_BUDGET.md) composes
RX publication, lane response and linked transmission; it does not prove the
workload's queue/entry invariants or characterize pads.

| Program | Role | Slots | Routines | Verified on the model (simulation) |
|---|---|---|---|---|
| `uart_bridge_capture.trw` | Validated UART RX multicast to host capture and valid-byte echo; host must drain | L0:3, L1:2 | — | [Finite 115200/460800-baud evidence and replay status](../docs/reports/PHASE3_UART_MULTICAST.md); no SRAM recorder |
| `uart.trw` | UART 8N1, TX + RX in one lane, framing errors reported (also MIDI at 31 250 baud) | 4 | — | Reference line model and sigrok, up to 1 Mbaud; 256-byte loopback |
| `i2c_capture.trw` | Passive I2C byte/ACK + START/STOP capture, no bus drive | 1 | — | [Complete real PCA9571 recording replay](../docs/reports/PHASE3_RECORDED_CAPTURES.md); host must drain |
| `spi_capture.trw` | Passive mode-0 MOSI capture into 64 SRAM words; host reads after traffic | 3 | 1 | [Real CC1101 recording, capacity and service controls](../docs/reports/PHASE3_RECORDED_CAPTURES.md); 99 total SRAM words, reload before a fresh capture |
| `spi_controller.trw` | SPI controller, mode 0 | 4 | — | Reference target and sigrok, up to 12.5 MHz |
| `spi_target.trw` | SPI target, mode 0 | 3 | — | Reference controller and sigrok, up to 12.5 MHz |
| `spi_target_flash.trw` | Volatile read-only 256-byte SPI memory window, mode 0, READ/FAST_READ; high address aliasing, eight fast-read dummy clocks | 12 (1 lane, U0 + U1) | 2 | Model, both RTL simulators and exact official netlist pass at 250/333/500 kHz with abort/restart checks and independent spi/spiflash decoding; [scope and evidence](../docs/reports/PHASE3_SPI_MEMORY.md) |
| `i2c_controller.trw` | I2C controller: START/rSTART/STOP, read/write, stretching | 11 | 2 | Reference target and sigrok, 100 kHz / 400 kHz / 1 MHz |
| `i2c_target.trw` | I2C target: address match, read/write | 12 | — | Reference controller and sigrok, 100 kHz / 400 kHz / 1 MHz |
| `i2c_target_eeprom.trw` | Volatile 256-byte I2C memory, eight-byte page wrap and cached SRAM reads; not full EEPROM electrical/write-cycle emulation | 12 + 11 (2 lanes) | 3 | Model: addresses 0x50/0x2A at 100/400/1000 kHz, repeated START, NACK, wrap and sigrok; [Phase 3 evidence](../docs/reports/PHASE3_I2C_MEMORY.md) |
| `i2c_target_eeprom_guard.trw` | Separate memory firmware with existing select/abort primitives; uses U0 + U1 and reserves uo7 | 12 + 11 (2 lanes) | 3 | 190 guarded recovery model cases; RTL/exact official netlist timing/recovery and independent RTL peer; [scope and replay status](../docs/reports/PHASE3_I2C_GUARD.md) |
| `ws2812.trw` | Classic WS2812B timing profile (PULSE mode) | 2 | — | Named Worldsemi timing-table reference decoder and sigrok `rgb_led_ws281x`; other LED variants remain unqualified |
| `dshot.trw` | DShot150–1200 motor ESCs; checksum computed in a routine | 2 | 1 | Reference decoder (frames, checksums, bit timing) |
| `ps2_host.trw` | PS/2 host: both directions, parity/framing errors, device ACK check | 12 | 1 | Reference device and raw-clock framing oracle; [pinned upstream sigrok, unmodified captures](../docs/reports/PHASE3_PS2_FRAMING.md) |
| `onewire.trw` | 1-Wire controller: reset/presence, byte write/read (AN126 standard speed) | 9 | 1 | DS18B20-like device (READ ROM + CRC-8) and sigrok `onewire_link`/`onewire_network` |
| `onewire_master.trw` | Standard / overdrive profiles, with idle host reload after real speed entry | 9 | 1 | Model, both RTL simulators and exact official netlist pass entry, ROM reads, exit, presence corners and absence; independent decode and a specifically audited stock warning; [scope and evidence](../docs/reports/PHASE3_ONEWIRE_OVERDRIVE.md) |
| `swd.trw` | SWD controller: DP/AP reads and writes, WAIT handling, turnarounds | 12 | 3 | ADIv5 target model and sigrok `swd`, SWCLK up to 8.3 MHz |
| `jtag.trw` | JTAG scan engine: TMS/TDI chunks in, TDO chunks out | 8 | — | IEEE 1149.1 TAP model (IDCODE, USER, BYPASS) and sigrok `jtag`, TCK up to 12.5 MHz |
| `can.trw` | CAN 2.0A/B: 11/29-bit IDs, remote frames, arbitration, ACK, error flags, TEC/REC, passive, bus-off | 12 + 12 (2 lanes) | 7 | Reference CAN 2.0 node (error frames, retries) and sigrok `can`, 125 k / 500 k / 1 Mbit/s |
| `dmx.trw` | DMX512-A TX (BREAK, MAB, slots) and RX (break detection) | 5 | 1 | Reference decoder/encoder and sigrok `dmx512` |
| `servo.trw` | RC servo / ESC PWM, 20 ms frames | 2 | 1 | Pulse and period measurement, sigrok `pwm` |
| `ir_nec.trw` | IR NEC TX (38 kHz carrier) and RX (demodulated), repeat codes | 2 + 2 (2 lanes) | 2 | Reference NEC encoder/decoder and sigrok `ir_nec` |
| `smbus.trw` | SMBus controller with PEC computed and checked on chip | 12 | 4 | Reference SMBus device with PEC |
| `lin.trw` | LIN 2.x commander with bus monitor: publish/subscribe, both checksums, slot pacing | 4 + 5 (2 lanes) | 4 | Reference LIN responder and sigrok `lin` |
| `i2s.trw` | I2S controller, 16-bit stereo out and in | 7 | — | Reference I2S receiver/ADC and sigrok `i2s` |
| `hdlc.trw` | HDLC/SDLC framing: flags, zero insertion, FCS-16, aborts | 6 | 2 | Reference ISO/IEC 13239 codec |
| `usb_ls.trw` | USB low-speed device, control endpoint 0 (**feasibility study, not a support claim**) | 6 | 2 | Reference USB 2.0 low-speed host and sigrok `usb_packet` |

**Build and run:**
- `cd tools && python -m tripc ../programs/uart.trw -p BAUD=1000000` prints the report (slot/SRAM usage, routine bounds, pre-emption).
- `-o image.json` writes the loadable image.
- In Python, `kernels.load_program(chip, "uart", BAUD=...)` compiles and loads a program into a `tripsim` chip.

**How we know the compiler is right:** `tools/tripc/tests/test_tripc.py` checks that each compiled image is bit-identical to the original hand-assembled kernel (`tools/kernels/*.py`, kept only as a reference), and the protocol tests in `tools/kernels/tests/` run on the compiled programs.

## Default compiler resource and routine bounds

Each row comes from a fresh `tripc -r` report at the default parameters.
Slot counts follow lane order. SRAM usage includes the entry table and
data tables when the report lists them. The maximum conditional routine
service value is the largest finite bound printed for that example.
Output waits, indefinite control flow, competing reflex actions and
external timing sit outside this value. Read the complete per-routine
report before applying any bound.

```sh
source .venv/bin/activate
mkdir -p build
PYTHONPATH=tools python -m tripc programs/i2c_target_eeprom.trw \
  -o build/i2c_target_eeprom.json -r build/i2c_target_eeprom.md
```

See the [toolchain reference](../docs/guides/toolchain.md) for model execution and
host SPI loading.

| Firmware | Active slots by lane | SRAM words reported | Largest printed routine service bound |
| --- | --- | --- | --- |
| [can.trw](can.trw) | L0: 12, L1: 12 | 354 | — |
| [dmx.trw](dmx.trw) | L0: 5 | 45 | — |
| [dshot.trw](dshot.trw) | L0: 2 | 44 | — |
| [hdlc.trw](hdlc.trw) | L0: 6 | 50 | — |
| [i2c_capture.trw](i2c_capture.trw) | L0: 1 | — | — |
| [i2c_controller.trw](i2c_controller.trw) | L0: 11 | 62 | — |
| [i2c_controller_arbitration.trw](i2c_controller_arbitration.trw) | L0: 12 | 153 | — |
| [i2c_controller_arbitration_1mhz.trw](i2c_controller_arbitration_1mhz.trw) | L0: 12 | 107 | — |
| [i2c_target.trw](i2c_target.trw) | L0: 12 | — | — |
| [i2c_target_eeprom.trw](i2c_target_eeprom.trw) | L0: 12, L1: 11 | 304 | 51 clocks |
| [i2c_target_eeprom_guard.trw](i2c_target_eeprom_guard.trw) | L0: 12, L1: 11 | 304 | 51 clocks |
| [i2s.trw](i2s.trw) | L0: 7 | — | — |
| [ir_nec.trw](ir_nec.trw) | L0: 2, L1: 3 | 136 | 47 clocks |
| [jtag.trw](jtag.trw) | L0: 8 | — | — |
| [lin.trw](lin.trw) | L0: 4, L1: 5 | 208 | — |
| [onewire.trw](onewire.trw) | L0: 9 | 51 | — |
| [onewire_master.trw](onewire_master.trw) | L0: 9 | 51 | — |
| [ps2_host.trw](ps2_host.trw) | L0: 12 | 49 | — |
| [servo.trw](servo.trw) | L0: 2 | 55 | — |
| [smbus.trw](smbus.trw) | L0: 12 | 119 | — |
| [spi_capture.trw](spi_capture.trw) | L0: 3 | 99 | 23 clocks |
| [spi_controller.trw](spi_controller.trw) | L0: 4 | — | — |
| [spi_controller_modes.trw](spi_controller_modes.trw) | L0: 5 | — | — |
| [spi_target.trw](spi_target.trw) | L0: 3 | — | — |
| [spi_target_flash.trw](spi_target_flash.trw) | L0: 12 | 300 | — |
| [swd.trw](swd.trw) | L0: 12 | 103 | — |
| [uart.trw](uart.trw) | L0: 4 | — | — |
| [uart_bridge_capture.trw](uart_bridge_capture.trw) | L0: 3, L1: 2 | — | — |
| [uart_even_parity.trw](uart_even_parity.trw) | L0: 4, L1: 5 | — | — |
| [usb_ls.trw](usb_ls.trw) | L0: 6 | 336 | 135 clocks |
| [ws2812.trw](ws2812.trw) | L0: 2 | — | — |
