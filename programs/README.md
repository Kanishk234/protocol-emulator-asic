# Firmware examples

Start with [UART](uart.trw) for a compact send/receive program. For SPI,
compare the [controller](spi_controller.trw) and [target](spi_target.trw).
The [I²C memory target](i2c_target_eeprom.trw) shows how reactive slots
work alongside SRAM routines. The [quickstart](RECIPES.md#uart)
compiles and checks the UART example. The [protocol recipes](RECIPES.md)
give runnable SPI and I²C checks, plus a quick run for MIDI, DMX and NEC infrared.

The catalog describes firmware roles, resources and model checks. The
[frozen-RTL challenge](../docs/reports/FROZEN_RTL_CHALLENGE.md) covers two
programs added after v1.1.0.
Use the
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
| `ps2_host.trw` | PS/2 host: both directions, parity/framing errors, device ACK check, new start after a pause | 16 | 1 | Reference device and raw-clock framing oracle; [pinned upstream sigrok, unmodified captures](../docs/reports/PHASE3_PS2_FRAMING.md) |
| `onewire.trw` | 1-Wire controller: reset/presence, byte write/read (AN126 standard speed) | 9 | 1 | DS18B20-like device (READ ROM + CRC-8) and sigrok `onewire_link`/`onewire_network` |
| `onewire_master.trw` | Standard / overdrive profiles, with idle host reload after real speed entry | 9 | 1 | Model, both RTL simulators and exact official netlist pass entry, ROM reads, exit, presence corners and absence; independent decode and a specifically audited stock warning; [scope and evidence](../docs/reports/PHASE3_ONEWIRE_OVERDRIVE.md) |
| `swd.trw` | SWD controller: DP/AP reads and writes, WAIT handling, turnarounds | 12 | 3 | ADIv5 target model and sigrok `swd`, SWCLK up to 8.3 MHz |
| `jtag.trw` | JTAG scan engine: TMS/TDI chunks in, TDO chunks out | 8 | — | IEEE 1149.1 TAP model (IDCODE, USER, BYPASS) and sigrok `jtag`, TCK up to 12.5 MHz |
| `can.trw` | CAN 2.0A/B: 11/29-bit IDs, remote frames, arbitration, ACK, error flags, TEC/REC, passive, bus-off | 12 + 12 (2 lanes) | 7 | Reference CAN 2.0 node (error frames, retries) and sigrok `can`, 125 k / 500 k / 1 Mbit/s |
| `dmx.trw` | DMX512-A TX (BREAK, MAB, slots) and RX (break detection) | 5 | 1 | Reference decoder/encoder and sigrok `dmx512` |
| `servo.trw` | RC servo / ESC PWM, 20 ms frames | 2 | 1 | Pulse and period measurement, sigrok `pwm` |
| `ir_nec.trw` | IR NEC TX (38 kHz carrier) and RX (demodulated), repeat codes | 2 + 3 (2 lanes) | 2 | Reference NEC encoder/decoder and sigrok `ir_nec` |
| `smbus.trw` | SMBus controller with PEC computed and checked on chip | 12 | 4 | Reference SMBus device with PEC |
| `lin.trw` | LIN 2.x commander with bus monitor: publish/subscribe, both checksums, slot pacing | 4 + 5 (2 lanes) | 4 | Reference LIN responder and sigrok `lin` |
| `i2s.trw` | I2S controller, 16-bit stereo out and in | 7 | — | Reference I2S receiver/ADC and sigrok `i2s` |
| `hdlc.trw` | HDLC/SDLC framing: flags, zero insertion, FCS-16, aborts | 6 | 2 | Reference ISO/IEC 13239 codec |
| `usb_ls.trw` | USB low-speed control endpoint 0 (**demo, not USB support**) | 6 | 2 | Descriptors, SET_ADDRESS, SET_CONFIGURATION and bad CRCs with a simulated host, on model, RTL and routed netlist; [scope](../docs/reports/LINK_DEMOS.md) |
| `usb_ls_uart.trw` | The same, with a UART echo in the other lane | 6 + 1 (2 lanes) | 2 | Both at once, 460,800 baud, on model, RTL and routed netlist |
| `eth10_rx.trw` | 10BASE-T frame receive (**demo, not Ethernet support**) | 5 | 1 | Simulated frames with random phase and jitter, on model, RTL and routed netlist |
| `eth10_tx.trw` | 10BASE-T frame send at a 40 MHz chip clock (**demo**) | 1 | 1 | Independent Manchester decoder and CRC-32, on model, RTL and routed netlist |
| `eth10_tx_crc.trw` | 10BASE-T send with the padding and CRC-32 made on the chip, 40 MHz clock (**demo**) | 10 | 3 | The same decoder and `zlib`. 0 to 342 bytes on the model, 14 to 342 on the RTL, 14 and 61 on the routed netlist |
| `eth10_rx_crc.trw` | 10BASE-T receive with the decoding and CRC-32 check on the chip (**demo, not Ethernet support**) | 12 | 6 | Random, damaged, short and long frames with jitter on model and RTL, the same without the long ones on the routed netlist |

**Build and run:**
- `cd tools && python -m tripc ../programs/uart.trw -p BAUD=1000000` prints the report (slot/SRAM usage, routine bounds, pre-emption).
- `-o image.json` writes the loadable image.
- In Python, `kernels.load_program(chip, "uart", BAUD=...)` compiles and loads a program into a `tripsim` chip.

**How we know the compiler is right:** `tools/tripc/tests/test_tripc.py` checks that each compiled image is bit-identical to the original hand-assembled kernel (`tools/kernels/*.py`, kept only as a reference), and the protocol tests in `tools/kernels/tests/` run on the compiled programs.

## Added on the frozen v1.1.0 RTL

| Program | Demonstrated role |
| --- | --- |
| [PDM microphone capture](pdm_mic_capture.trw) | Single-channel, 64-clock raw capture at 1.25 and 2.5 MHz. Four words wait for the host after the burst. |
| [BiSS-C encoder reader](biss_c_encoder_read.trw) | 18-bit point-to-point position frames at 250 and 500 kHz with fixed ACK latency, status bits, and firmware CRC-6 validation. |

## Added for the random draws

Public randomness picked these protocols, and the released chip stayed as it was. The
[report](../docs/reports/RANDOM_DRAW.md) has the rules, the tests, and what did not fit.

| Program | Demonstrated role |
| --- | --- |
| [USB Power Delivery sink](usb_pd_sink.trw) | Answers a source, picks a supply, sends the request, repeats it if needed. Not included: VDMs, role swaps, soft reset. |
| [PT2262 remote](pt2262_tx.trw) | Sends 12 three-state digits four times, as cheap radio remotes do. |
| [DSI lighting](dsi_tx.trw) | Sends lamp levels at 1200 baud Manchester. |
| [T5577 tag writer](t5577_write.trw) | Makes a 125 kHz field and writes blocks with field gaps. |
| [Wiegand](wiegand.trw) | 26-bit card reader and controller, with both parity bits. |
| [DCF77 clock](dcf77_rx.trw) | Decodes the German radio time signal and checks its parity bits. |
| [Parallel capture](parallel4_rx.trw) | Four data lines with a clock, 12.5 MHz. |
| [I3C controller](i3c_controller.trw) | Broadcast command and private writes, push-pull at 12.5 MHz, on a bus without I²C devices. |
| [eSPI controller](espi_get_config.trw) | GET_CONFIGURATION at 20 MHz with both CRCs and wait states. The chip runs at 40 MHz. |
| [SWO trace receiver](swo_rx.trw) | Manchester format at 1 Mbit/s, with ITM packet decoding. |
| [cJTAG probe](cjtag_idcode.trw) | Switches a target to OScan1 and reads its IDCODE over two wires. |
| [DYNAMIXEL 2.0 ping](dynamixel2_ping.trw) | Finds a servo on one half-duplex wire at 1 Mbaud, with CRC-16. |
| [PROFIBUS DP station](profibus_status.trw) | Answers the master's status request at 1.5 Mbaud, with driver enable. |
| [SBUS receiver](sbus_rx.trw) | Sixteen channels from inverted 100 kbaud 8E2. |
| [EM4100 tag reader](em4100_reader.trw) | Reads 125 kHz tags and checks their parity bits. |
| [SD card, own mode](sd_native_init.trw) | Commands and answers with CRC-7 at 400 kHz, enough to identify and select a card. |
| [Smart card reader](iso7816_reader.trw) | ISO 7816 T=0, both codings, with the error signal in both directions. |
| [RMII sender](rmii_tx.trw) | One 64-byte Ethernet frame at 100 Mbit/s, with its CRC-32. No receiver. (**demo**) |

## Additional firmware profiles

| Program | Wire behavior checked in the model |
| --- | --- |
| [NMEA 0183 talker](nmea0183_tx.trw) | Writes sentence delimiters and computes the XOR checksum. |
| [Modbus ASCII transmitter](modbus_ascii_tx.trw) | Encodes the address, function and data bytes as hex, computes the LRC, and sends 7E1 frames. |
| [SLIP transmitter](slip_tx.trw) | Delimits packets and escapes END and ESC bytes. |
| [SLIP receiver](slip_rx.trw) | Unescapes a packet and reports a bad escape before recovering on END. |
| [SENT fast-channel transmitter](sent_fast_tx.trw) | Emits calibrated nibble intervals and computes the fast-channel CRC. |
| [MCP3008 controller](mcp3008_controller.trw) | Selects a channel over SPI and returns the ten-bit result. |
| [APA102C transmitter](apa102c_tx.trw) | Sends clocked LED updates with a start frame, brightness and BGR bytes, and trailing clocks. |
| [Passive Classical CAN receiver](can_passive_rx.trw) | Captures and checks standard and extended frames while leaving the bus undriven. |
| [JTAG IDCODE scan](jtag_idcode.trw) | Resets a single TAP and returns its IDCODE from one host command. |
| [Ethernet PHY management](mdio_clause22_read.trw) | Reads Clause 22 registers, releases MDIO during turnaround and detects a missing PHY. |
| [DALI forward transmitter](dali_forward_tx.trw) | Emits 16-bit Manchester-coded lighting control frames. |
| [RC-5 infrared transmitter](ir_rc5_tx.trw) | Emits the remote-control envelope and 36 kHz carrier. |
| [Sony SIRC 12-bit transmitter](ir_sirc12_tx.trw) | Emits a leader, pulse-width-coded command and address, and 40 kHz carrier. |
| [MAX7219 display writer](max7219_display.trw) | Clocks 16-bit register writes and asserts LOAD after each word. |
| [MIDI Note On/Off](midi_note_tx.trw) | Builds channel, note and velocity messages from host words. |
| [TM1637 display controller](tm1637_display.trw) | Transfers LSB-first commands and harvests each ACK or NACK. |
| [MAX31855 thermocouple reader](max31855_reader.trw) | Captures a full 32-bit read including signed fields and fault flags. |
| [Four-channel RC PPM](rc_ppm4_tx.trw) | Sends four channel intervals and a sync marker in a 20 ms frame. |
| [COBS transmitter](cobs_tx.trw) | Frames zero-containing records and reports an oversized packet. |
| [COBS receiver](cobs_rx.trw) | Decodes short and full COBS blocks and recovers after truncated packets or UART errors. |
| [Quadrature stimulus](quadrature_tx.trw) | Drives four Gray-code transitions per command in either direction. |
| [SSI 13-bit reader](ssi13_reader.trw) | Reads position words on falling clock edges and inserts an inter-read idle gap. |
| [JVC infrared first frame](ir_jvc16_tx.trw) | Sends an address and command, with a leader, pulse-distance coding, and a stop mark. |
| [XMODEM-CRC block transmitter](xmodem_crc_tx.trw) | Buffers a complete 128-byte block and emits its number, complement, and CRC. |
| [MCP4921 DAC writer](mcp4921_dac.trw) | Sends 12-bit samples with buffer, gain, and shutdown controls. |
| [Samsung32 infrared](ir_samsung32_tx.trw) | Duplicates the address, complements the command, and generates the carrier envelope. |
| [Morse key output](morse_key_tx.trw) | Encodes uppercase text and digits with dot, dash, letter, and word spacing. |
| [PWM capture](pwm_capture.trw) | Measures high time and period across a timestamp wrap. |
| [STEP/DIR burst](step_dir_tx.trw) | Generates counted step pulses with direction setup. |
| [MAX6675 reader](max6675_reader.trw) | Returns temperature counts or reports an open thermocouple. |
| [MCP23S17 register write](mcp23s17_write.trw) | Encodes the device address and register write under one chip select. |
| [MDIO Clause 22 write](mdio_clause22_write.trw) | Generates preamble, opcode, addresses, turnaround, and data. |
| [Microwire 93LC46B read](microwire_93lc46b_read.trw) | Reads a 16-bit memory word using a nine-bit command. |
| [Four-channel RC PPM receiver](rc_ppm4_rx.trw) | Reports channel intervals and detects an invalid frame. |
| [SK6812 RGBW pixel](sk6812_rgbw_pixel.trw) | Buffers a pixel, then emits GRBW data and a reset gap. |
| [HT1621 commands](ht1621_lcd_command.trw) | Sends a system command with the 12-bit serial command prefix and trailing bit. |
| [HT1621 RAM writes](ht1621_lcd_write.trw) | Sends a RAM address and LSB-first four-bit data. |
| [TM1638 display writes](tm1638_display.trw) | Sends display commands and fixed-address writes under a strobe. |
| [MCP3208 controller](mcp3208_controller.trw) | Selects the channel and assembles the 12-bit ADC result. |
| [ADXL345 SPI read](adxl345_spi_read.trw) | Reads a register using idle-high SPI mode 3. |
| [ADXL345 SPI write](adxl345_spi_write.trw) | Clears the control bits and writes one register in mode 3. |
| [DS1302 RTC read](ds1302_rtc_read.trw) | Sends a clock-register command, turns around the shared data pin, and receives a byte. |
| [SD SPI CMD0](sd_spi_cmd0.trw) | Supplies idle clocks, sends reset with its CRC, and reads the R1 response window. |
| [Modbus RTU transmitter](modbus_rtu_tx.trw) | Emits UART even parity, CRC-16, and quiet time between frames. |
| [RC-6 mode 0 infrared](ir_rc6_mode0_tx.trw) | Emits the mode bits, double-width toggle and payload on a 36 kHz carrier. |
| [DHT11 target](dht11_target.trw) | Recognizes a start pulse and sends configured humidity, temperature, and checksum. |
| [TM1638 key read](tm1638_keys.trw) | Turns DIO around and buffers four keyscan bytes. |
| [DS1302 clock burst](ds1302_rtc_burst.trw) | Reads all eight clock/calendar registers in one CE window. |
| [NMEA 0183 checksum monitor](nmea0183_rx.trw) | Checks incoming sentence framing and checksum, and resynchronizes after errors. |
| [MIDI Program Change](midi_program_change_tx.trw) | Encodes a channel and program number in a two-byte MIDI message. |
| [SSD1306 serial write](ssd1306_spi_write.trw) | Drives the command/data pin and sends one byte under chip select. |
| [SSD1306 three-wire write](ssd1306_spi9_write.trw) | Sends D/C as the first bit of each nine-clock SPI transaction. |
| [MCP23S17 register read](mcp23s17_read.trw) | Sends the addressed read opcode and returns the selected register byte. |
| [SD SPI CMD8](sd_spi_cmd8.trw) | Sends the interface condition query after CMD0 and buffers an eight-byte response window. |
| [W25Q JEDEC ID](w25q_jedec_id.trw) | Clocks the manufacturer, memory type and capacity bytes and buffers the reply. |
| [AM2302/DHT22 target](dht22_target.trw) | Responds on an open-drain line with humidity, signed temperature and checksum. |
| [Panasonic Kaseikyo](ir_kaseikyo_tx.trw) | Sends a 48-bit frame with fixed vendor ID, address, command and XOR at 37 kHz. |
| [u-blox UBX version poll](ubx_mon_ver_poll.trw) | Sends a UBX-MON-VER UART poll with its two-byte checksum. |
| [MAVLink v1 heartbeat](mavlink_v1_heartbeat.trw) | Sends a heartbeat with caller-supplied sequence and an on-chip CRC. |
| [Wired M-Bus REQ_UD2](mbus_req_ud2.trw) | Sends an 8E1 short frame with frame count bit, address and checksum. |
| [Ultrasonic trigger and echo](ultrasonic_echo.trw) | Checks the 10 µs trigger and echo width across timestamp wrap. The host handles missing echoes. |
| [MAX31856 temperature and status](max31856_spi_sample.trw) | Reads the three raw temperature bytes and fault status over mode-3 SPI. |
| [DALI backward frame](dali_backward_tx.trw) | Generates one eight-bit Manchester reply. The host schedules it relative to the forward frame. |
| [MIDI Control Change](midi_control_change_tx.trw) | Sends channel status, controller and value at 31,250 baud. |
| [MCP2515 SPI register read](mcp2515_spi_read.trw) | Exercises the SPI READ command against two register addresses. |
| [Left-justified stereo audio](audio_left_justified_tx.trw) | Checks left/right polarity and first-clock MSB alignment at 48 kHz, 16 bits per channel. |
| [RC-5 with seven-bit commands](ir_rc5_extended_tx.trw) | Checks both values of the inverted field bit and the remaining address and command bits. |
| [IEC 62056-21 sign-on](iec62056_signon_tx.trw) | Generates the unaddressed 7E1 request. The regression checks framing with a shorter bit period. |
| [ADXL345 coherent burst](adxl345_spi_xyz.trw) | Reads all six axis registers under one select and buffers them for delayed host drain. |
| [W25Q status register read](w25q_status_read.trw) | Returns status register 1, including BUSY and WEL. |
| [SD SPI CMD58](sd_spi_cmd58.trw) | Clocks READ_OCR and returns the buffered R3 response window. |
| [Modbus RTU receive monitor](modbus_rtu_rx.trw) | Checks 19200-baud 8E1 frames, intra-frame timing and CRC-16 before returning buffered bytes. |
| [SD SPI v2 initialization](sd_spi_init.trw) | Runs CMD0, CMD8, CMD55/ACMD41 and CMD58 using one firmware image and the host retry helper. |

[Firmware expansion backlog](BACKLOG.md) · [Serial and control recipes](RECIPES.md#serial-peripheral-and-control-profiles) · [Motion, display and bus recipes](RECIPES.md#motion-display-and-bus-profiles) · [Run the additional profiles](RECIPES.md#additional-wire-profiles) or [try the display, MIDI and SIRC examples](RECIPES.md#display-midi-and-sony-infrared).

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
| [can.trw](can.trw) | L0: 12, L1: 12 | 355 | — |
| [cjtag_idcode.trw](cjtag_idcode.trw) | L0: 6, L1: 1 | 145 | — |
| [dcf77_rx.trw](dcf77_rx.trw) | L0: 4, L1: 7 | 140 | 19 clocks |
| [dmx.trw](dmx.trw) | L0: 5 | 45 | — |
| [dshot.trw](dshot.trw) | L0: 2 | 44 | — |
| [dsi_tx.trw](dsi_tx.trw) | L0: 3 | — | — |
| [dynamixel2_ping.trw](dynamixel2_ping.trw) | L0: 5 | 197 | — |
| [edid_monitor.trw](edid_monitor.trw) | L0: 12, L1: 10 | 169 | 31 clocks |
| [em4100_reader.trw](em4100_reader.trw) | L0: 3 | 134 | — |
| [espi_get_config.trw](espi_get_config.trw) | L0: 7, L1: 7 | 176 | — |
| [hdlc.trw](hdlc.trw) | L0: 6 | 50 | — |
| [hdmi_cec.trw](hdmi_cec.trw) | L0: 12, L1: 8 | 155 | — |
| [i2c_capture.trw](i2c_capture.trw) | L0: 1 | — | — |
| [i2c_controller.trw](i2c_controller.trw) | L0: 11 | 62 | — |
| [i2c_controller_arbitration.trw](i2c_controller_arbitration.trw) | L0: 12 | 153 | — |
| [i2c_controller_arbitration_1mhz.trw](i2c_controller_arbitration_1mhz.trw) | L0: 12 | 107 | — |
| [i2c_target.trw](i2c_target.trw) | L0: 12 | — | — |
| [i2c_target_eeprom.trw](i2c_target_eeprom.trw) | L0: 12, L1: 11 | 304 | 51 clocks |
| [i2c_target_eeprom_guard.trw](i2c_target_eeprom_guard.trw) | L0: 12, L1: 11 | 304 | 51 clocks |
| [i2s.trw](i2s.trw) | L0: 7 | — | — |
| [i3c_controller.trw](i3c_controller.trw) | L0: 7, L1: 1 | 149 | — |
| [ir_nec.trw](ir_nec.trw) | L0: 2, L1: 3 | 136 | 47 clocks |
| [iso7816_reader.trw](iso7816_reader.trw) | L0: 10, L1: 2 | 135 | — |
| [jtag.trw](jtag.trw) | L0: 8 | — | — |
| [lin.trw](lin.trw) | L0: 4, L1: 5 | 208 | — |
| [onewire.trw](onewire.trw) | L0: 9 | 51 | — |
| [onewire_master.trw](onewire_master.trw) | L0: 9 | 51 | — |
| [parallel4_rx.trw](parallel4_rx.trw) | L0: 3, L1: 3 | 48 | — |
| [profibus_status.trw](profibus_status.trw) | L0: 4 | 149 | 27 clocks |
| [ps2_host.trw](ps2_host.trw) | L0: 12, L1: 4 | 46 | — |
| [pt2262_tx.trw](pt2262_tx.trw) | L0: 3 | 51 | — |
| [rmii_tx.trw](rmii_tx.trw) | L0: 10, L1: 1 | 352 | — |
| [sbus_rx.trw](sbus_rx.trw) | L0: 4 | 135 | 27 clocks |
| [sd_native_init.trw](sd_native_init.trw) | L0: 5, L1: 12 | 204 | — |
| [servo.trw](servo.trw) | L0: 2 | 55 | — |
| [smbus.trw](smbus.trw) | L0: 12 | 119 | — |
| [spi_capture.trw](spi_capture.trw) | L0: 3 | 99 | 23 clocks |
| [spi_controller.trw](spi_controller.trw) | L0: 4 | — | — |
| [spi_controller_modes.trw](spi_controller_modes.trw) | L0: 5 | — | — |
| [spi_i2s.trw](spi_i2s.trw) | L0: 10, L1: 4 | 95 | — |
| [spi_target.trw](spi_target.trw) | L0: 3 | — | — |
| [spi_target_flash.trw](spi_target_flash.trw) | L0: 12 | 300 | — |
| [swd.trw](swd.trw) | L0: 12 | 103 | — |
| [swo_rx.trw](swo_rx.trw) | L0: 12, L1: 2 | 74 | — |
| [t5577_write.trw](t5577_write.trw) | L0: 6 | 60 | — |
| [uart.trw](uart.trw) | L0: 4 | — | — |
| [uart_bridge_capture.trw](uart_bridge_capture.trw) | L0: 3, L1: 2 | — | — |
| [uart_even_parity.trw](uart_even_parity.trw) | L0: 4, L1: 5 | — | — |
| [uart_spi_i2c.trw](uart_spi_i2c.trw) | L0: 12, L1: 6 | 53 | 31 clocks |
| [usb_ls.trw](usb_ls.trw) | L0: 6 | 380 | 135 clocks |
| [usb_ls_keyboard.trw](usb_ls_keyboard.trw) | L0: 8, L1: 5 | 378 | 155 clocks |
| [usb_ls_uart.trw](usb_ls_uart.trw) | L0: 6, L1: 1 | 380 | 135 clocks |
| [usb_pd_sink.trw](usb_pd_sink.trw) | L0: 8, L1: 12 | 495 | 39 clocks |
| [volume_control.trw](volume_control.trw) | L0: 11, L1: 4 | 215 | — |
| [volume_monitor.trw](volume_monitor.trw) | L0: 12, L1: 12 | 361 | 27 clocks |
| [wiegand.trw](wiegand.trw) | L0: 3, L1: 3 | 144 | — |
| [ws2812.trw](ws2812.trw) | L0: 2 | — | — |
