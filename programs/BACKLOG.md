# Firmware expansion backlog

This is a list of possible demonstrations for the released TRIPWIRE hardware. The [catalog](README.md) lists firmware we have already written, and the [recipes](RECIPES.md) identify the tests we have run. The backlog records ideas and their first checks.

Count **protocol families**, **firmware profiles**, and **verified scenarios** separately. An SPI flash target and an SPI thermocouple reader are useful profiles of SPI. Changing a baud rate adds a scenario. Ethernet PHY management is a separate interface from Ethernet frame traffic. USB low-speed is still a feasibility study.

## Ready to try on the released chip

The programs here have a clear mapping to a pin unit, lane, or SRAM primitive. Each needs an independent peer or pin decoder before it can move to the catalog as tested.

| # | Candidate | First check |
| --- | --- | --- |
| 1 | [TM1637 display writes](tm1637_display.trw) | Model-tested LSB-first command and digit writes, including ACK and NACK. |
| 2 | [MAX31855 thermocouple reader](max31855_reader.trw) | Model-tested 32-clock SPI reads, retaining signed and fault bits. |
| 3 | [Four-channel RC PPM](rc_ppm4_tx.trw) | Model-tested channel spacing and 20 ms frame timing. |
| 4 | [RC PPM receiver](rc_ppm4_rx.trw) | Model-tested four channels, sync, malformed interval, and recovery. |
| 5 | [Quadrature encoder transmitter](quadrature_tx.trw) | Model-tested forward and reverse Gray-code sequences. |
| 6 | Quadrature decoder | Count transitions and flag an invalid two-bit change. |
| 7 | Tachometer input | Report measured period and timeout at no signal. |
| 8 | [PWM input capture](pwm_capture.trw) | Model-tested high time, period and timestamp wrap. |
| 9 | [Step/direction burst](step_dir_tx.trw) | Model-tested count, reversal, and direction setup. |
| 10 | [Ultrasonic trigger and echo](ultrasonic_echo.trw) | Checks the 10 µs trigger and echo width across timestamp wrap. The host handles missing echoes. |
| 11 | [MDIO Clause 22 write](mdio_clause22_write.trw) | Model-tested register fields, turnaround, and 16-bit payload. |
| 12 | MDIO Clause 45 address/read | Validate two frames and data turnarounds at a synthetic PHY. |
| 13 | [MAX31856 temperature and status](max31856_spi_sample.trw) | Reads the three raw temperature bytes and fault status over mode-3 SPI. |
| 14 | [MCP4921 DAC writer](mcp4921_dac.trw) | Model-tested gain, shutdown and sample framing. |
| 15 | [MCP23S17 GPIO expander write](mcp23s17_write.trw) | Model-tested opcode, register and data. See also the [single-register read](mcp23s17_read.trw). |
| 16 | DS3231 I²C RTC target | Model pointer, register readback, and repeated START. |
| 17 | PCF8574 I²C GPIO target | Exercise its single-byte interface and ACK behavior. |
| 18 | SHT3x I²C sensor target | Respond to a measurement command with data and CRC-8. |
| 19 | BME280 I²C register target | Read chip ID and a small calibration/data window. |
| 20 | ADS1115 I²C target | Write configuration and read signed conversion data. |
| 21 | SSD1306 I²C controller | Write control and data streams and check command boundaries. |
| 22 | AT25 SPI EEPROM target | READ, WRITE ENABLE, status, and scoped volatile write behavior. |
| 23 | SPI FRAM target | Validate read, write, and 16-bit address wrap. |
| 24 | [SD card SPI CMD0](sd_spi_cmd0.trw) | Model-tested mode entry and R1. See also [CMD8](sd_spi_cmd8.trw). ACMD41 remains open. |
| 25 | [Microwire EEPROM read](microwire_93lc46b_read.trw) | Model-tested 93LC46B command and 16-bit response. |
| 26 | Sony SIRC receiver | Recover 12-bit command/address and reject bad mark widths. |
| 27 | Sony SIRC 15-bit transmit | Extend address layout and verify a reference vector. |
| 28 | [Samsung32 infrared transmitter](ir_samsung32_tx.trw) | Model-tested address redundancy, command complement and carrier. Repeat variant remains open. |
| 29 | [JVC IR first-frame transmitter](ir_jvc16_tx.trw) | Model-tested carrier, leader, address and command order, and stop mark. Repeat frames remain open. |
| 30 | [Panasonic/Kaseikyo IR transmitter](ir_kaseikyo_tx.trw) | Model-tested carrier, frame fields and XOR. |
| 31 | [RC-6 mode 0 transmitter](ir_rc6_mode0_tx.trw) | Model-tested leader, mode, both double-width toggle values, payload and carrier. |
| 32 | [DALI backward frame](dali_backward_tx.trw) | Generates one eight-bit Manchester reply. The host schedules it relative to the forward frame. |
| 33 | DALI forward receiver | Decode Manchester timing and report a missing mid-bit transition. |
| 34 | SENT receiver | Recover the tick from calibration and check the CRC. |
| 35 | WS2812 RGBW profile | Check four color bytes and the reset period for the selected part. |
| 36 | SK9822 profile | Check start, color frame, and end sequence against its datasheet. |
| 37 | [TM1638 display writes](tm1638_display.trw) | Model-tested commands and address/data transfers; see entry 107 for key reads. |
| 38 | [HT1621 RAM writes](ht1621_lcd_write.trw) and [commands](ht1621_lcd_command.trw) | Model-tested prefixes, addresses, and data order. |
| 39 | [MIDI Control Change](midi_control_change_tx.trw) | Sends channel status, controller and value at 31,250 baud. |
| 40 | MIDI running-status receiver | Reconstruct messages and handle an interleaved real-time byte. |
| 41 | SLIP streaming loopback | Receive, unescape, and retransmit bytes through two lanes. |
| 42 | [COBS transmit](cobs_tx.trw) and [receive](cobs_rx.trw) | Model-tested framing, empty records, bounds, and error recovery. |
| 43 | [Modbus RTU transmit](modbus_rtu_tx.trw) | Model-tested 8E1 framing, CRC-16 and inter-frame quiet. |
| 44 | Modbus ASCII receive | Parse ASCII hex, check LRC, and recover on the next colon. |
| 45 | [NMEA 0183 receive checksum monitor](nmea0183_rx.trw) | Model-tested checksum, delimiter checks and resynchronization. |
| 46 | [XMODEM-CRC block transmitter](xmodem_crc_tx.trw) | Model-tested block number, complement, CRC and restart. A receive-side checker and transfer negotiation are separate work. |
| 47 | 1-Wire DS18B20 target | Answer READ ROM and READ SCRATCHPAD, with CRC and presence. |
| 48 | SMBus target with PEC | Answer Read Word and check a Write Word PEC. |
| 49 | PMBus READ_VOUT subset | Serve a documented reading and PEC through a reference controller. |
| 50 | JTAG BYPASS demonstrator | Select BYPASS, shift data and verify one-bit latency. |
| 51 | SWD MEM-AP sample | Verify a controlled memory access against a reference target model. |
| 52 | [MCP2515 SPI register read](mcp2515_spi_read.trw) | Exercises the SPI READ command against two register addresses. |

## Needs a timing or resource experiment first

| # | Candidate | Question to resolve |
| --- | --- | --- |
| 53 | I²C-to-UART event bridge | Can replies and the host copy coexist within lane and pin-unit budgets? |
| 54 | UART-to-APA102C autonomous bridge | Can both personalities share the existing ports and still handle packet boundaries? |
| 55 | [BiSS-C single-axis reader](biss_c_encoder_read.trw) | Fixed-latency 18-bit position profile with framing and CRC checks. |
| 56 | [SSI encoder reader](ssi13_reader.trw) | Model-tested 13-bit position words and idle delay. Larger per-device formats remain candidates. |
| 57 | S/PDIF test transmitter | Can output timing, biphase marks and parity fit a useful sample rate? |
| 58 | [Left-justified stereo audio](audio_left_justified_tx.trw) | Checks left/right polarity and first-clock MSB alignment at 48 kHz, 16 bits per channel. |
| 59 | PDM bitstream source | Transmit remains open. [Single-channel microphone capture](pdm_mic_capture.trw) covers the receive role. |
| 60 | RS-485 multidrop frame demo | Can the digital direction-enable schedule be checked before trying a transceiver? |
| 61 | RDM responder subset | Can DMX timing, direction reversal and the reply fit the available resources? |
| 62 | CAN higher-layer request and reply | Can the released CAN program share its occupied lanes with a small in-chip response? |
| 63 | USB low-speed additional EP0 requests | Can the existing firmware satisfy the turnaround on every new tested request? |
| 64 | DALI Manchester receive with variable peer timing | Can the edge decoder recover timing within the accepted variation? |
| 65 | Differential Manchester token stream | Can the firmware sustain the transition and framing rules for a concrete protocol? |
| 66 | UART RS-232, RS-422 and RS-485 board profiles | Validate separate interface hardware, but count the UART wire framing only once. |

## Additional families and device workloads

Start with the shortest independent digital transaction. Where a device profile shares SPI, I²C, or UART, count it as a profile of that transport and describe its application framing separately.

| # | Candidate | First check |
| --- | --- | --- |
| 67 | [International Morse keying](morse_key_tx.trw) | Model-tested dot, dash, letter and word timing. |
| 68 | [MAX6675 thermocouple read](max6675_reader.trw) | Model-tested temperature fields and an open-probe fault. |
| 69 | [SK6812 RGBW pixel](sk6812_rgbw_pixel.trw) | Model-tested full GRBW buffer, waveform, and reset spacing. |
| 70 | [Panasonic/Kaseikyo transmit](ir_kaseikyo_tx.trw) | The same tested profile as entry 30. |
| 71 | NEC short-repeat profile | Test repeat spacing and distinguish repeats from new frames. |
| 72 | [RC-5 with seven-bit commands](ir_rc5_extended_tx.trw) | Checks both values of the inverted field bit and the remaining address and command bits. |
| 73 | [AM2302/DHT22 sensor target](dht22_target.trw) | Model-tested start timing, humidity, negative temperature and checksum. |
| 74 | AM2302 host profile | Distinguish response and data timing, timeout on an absent peer. |
| 75 | 1-Wire temperature display fixture | Read a scratchpad, check CRC, and report a named sample. |
| 76 | [DS1302 three-wire RTC read](ds1302_rtc_read.trw) | Model-tested register selection, shared-data turnarounds, and BCD byte readback. |
| 77 | PCF8563 RTC target | Return BCD register data and preserve a pointer across repeated START. |
| 78 | INA219 sensor target | Return big-endian bus voltage and shunt register words. |
| 79 | [MCP3208 SPI controller](mcp3208_controller.trw) | Model-tested channel selection and 12-bit result assembly. |
| 80 | [ADXL345 SPI register read](adxl345_spi_read.trw) and [write](adxl345_spi_write.trw) | Model-tested mode-3 transactions. A six-byte acceleration burst remains open. |
| 81 | Bosch SPI sensor register target | Send a known chip ID and verify direction and read timing. |
| 82 | MAX7219 daisy-chain write | Shift two register words under one LOAD pulse and check each latched image. |
| 83 | PCD8544 display controller | Set command/data direction and check a short RAM write. |
| 84 | I²C address-only probe profile | Report ACK and ensure STOP or release after no response. |
| 85 | DALI response timing fixture | On a documented command, start a backward frame at a known delay. |
| 86 | SENT pause-time profile | Check successive fixed-period fast-channel frames across varying data. |
| 87 | Step/direction pulse monitor | Report count, direction changes and deliberately short setup. |
| 88 | RC PWM multi-channel capture | Check two separate pin inputs with overlapping pulses. |
| 89 | MIDI program-change receiver | Recover short messages with interleaved real-time bytes. |
| 90 | XMODEM-CRC receiver | Check a full block, reject a damaged block, then accept a retry. |
| 91 | PPP asynchronous framing subset | Validate escaped delimiters and FCS on an isolated reference link. |
| 92 | Modbus RTU function-03 request | Emit a complete read request and check its CRC and quiet interval. |
| 93 | HD44780 4-bit LCD writer | Check nibble ordering, RS, enable, and command spacing. |
| 94 | MIPI I3C basic experiment | Check an agreed, narrowly scoped controller or target sequence before making a support claim. |
| 95 | [Wired M-Bus REQ_UD2](mbus_req_ud2.trw) | Model-tested short frame, even parity and checksum. A transceiver provides electrical signaling. |
| 96 | [IEC 62056-21 sign-on](iec62056_signon_tx.trw) | Generates the unaddressed 7E1 request. The regression checks framing with a shorter bit period. |
| 97 | NMEA 0183 extended fixture | Send contrasting GGA and VTG sentences and independently verify checksum and field boundaries. |
| 98 | HT16K33 LED controller | Send an I²C setup sequence and fixed display RAM write. |
| 99 | [SSD1306 SPI display controller](ssd1306_spi_write.trw) | Model-tested command/data select and byte order. |
| 100 | [SD SPI CMD8](sd_spi_cmd8.trw) | Tested argument, command CRC byte, buffered R7 and deselected trailing clocks. |
| 101 | [SD SPI v2 initialization](sd_spi_init.trw) | Tests CMD55/ACMD41 busy-to-ready polling, retry exhaustion and OCR using the host helper. |
| 102 | SMBus Alert Response | Verify the scoped response address and bus ownership against a peer. |
| 103 | SHT4x sensor test target | Respond to a documented measurement command with two CRC-protected fields. |
| 104 | RC-6 receiver | Check mode 0 Manchester symbols and reject an invalid trailer width. |
| 105 | Samsung32 receiver | Verify address agreement and command complement on captured digital envelopes. |
| 106 | HT1621 RAM read | Turn the data line around and return one nibble on the read clock. |
| 107 | [TM1638 key read](tm1638_keys.trw) | Model-tested shared-data turnaround and buffered scan data. |
| 108 | [DS1302 clock burst](ds1302_rtc_burst.trw) | Model-tested eight snapshot bytes under one CE pulse. |
| 109 | [ADXL345 coherent burst](adxl345_spi_xyz.trw) | Reads all six axis registers under one select and buffers them for delayed host drain. |
| 110 | [Modbus RTU receiver](modbus_rtu_rx.trw) | Checks 19200-baud framing, parity, CRC, inter-character timing and recovery for frames up to 256 bytes. |
| 111 | [DHT11 sensor target](dht11_target.trw) | Model-tested pulse qualification, response delay, data and checksum. |
| 112 | [MIDI Program Change transmit](midi_program_change_tx.trw) | Model-tested channel status and program values. |

| 113 | [W25Q SPI JEDEC ID](w25q_jedec_id.trw) | Model-tested ID opcode and buffered manufacturer, memory type and capacity. |
| 114 | [SSD1306 three-wire serial](ssd1306_spi9_write.trw) | Tested D/C prefix, byte order and nine clocks per select. |
| 115 | [u-blox UBX version poll](ubx_mon_ver_poll.trw) | Model-tested MON-VER query and both checksum bytes over UART. |
| 116 | [MAVLink v1 heartbeat](mavlink_v1_heartbeat.trw) | Model-tested payload, changing sequence numbers and generated CRC. |
| 117 | UBX MON-VER receiver | Check the response header, variable-length payload and checksum, with explicit buffering limits. |
| 118 | MAVLink v1 heartbeat receiver | Parse one message type, including an invalid checksum and recovery at the next frame. |
| 119 | [W25Q status register read](w25q_status_read.trw) | Returns status register 1, including BUSY and WEL. |
| 120 | [SD SPI CMD58](sd_spi_cmd58.trw) | Clocks READ_OCR and returns the buffered R3 response window. |

Ethernet frame traffic, USB full speed, CAN FD data phases, SDIO four-bit mode, and high-speed one-lane or multi-lane physical interfaces need separate feasibility evidence. Leave them out of a support count until the frozen chip demonstrates the actual interface at its required rate.

## Batch checklist

- Verify the frame format against a datasheet or standard.
- Write the `.trw` example and document its host input, pins, and expected output.
- Use a peer or decoder independent of the firmware. Exercise the next frame and a meaningful error or boundary where applicable.
- Record the check level in the catalog. Prefer physical tests for a representative mix of asynchronous, clocked, open-drain, pulse, and half-duplex profiles.
- Count an application/device profile separately from the shared interface. Report the exact count at the end of each batch.
