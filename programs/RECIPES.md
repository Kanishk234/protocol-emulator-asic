# Run a protocol example

These recipes run released firmware against peers and checkers in the
independent digital model. The commands assume you have followed the
[development setup](../docs/DEVELOPMENT.md#environment) and activated
the project venv. Run them from the repository root.

## UART

[`uart.trw`](uart.trw) sends and receives 8N1 frames. The default image
uses `uo[0]` for TX and `ui[0]` for RX, at 115200 baud.

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
python -m pytest -q tools/kernels/tests/test_uart.py
```

Expect eight passing tests. The suite checks transmitted bytes, receives
a frame with a deliberately broken stop bit, and checks a loopback of
all 256 byte values. The [UART multicast demo](../docs/reports/demo/README.md)
uses two lanes so the host can capture received tokens while the echo
path sends valid bytes back.

The transmit path takes a byte from `HOST_IN` through `L0.I0`.
This reflex shifts the byte left, sets the stop bit from `r1`, and
sends the 10-bit word to `L0.O0`. U0 takes the word from that channel
and clocks it out least-significant bit first.

```text
slot: when I0 is DATA do SHOR O0 <- I0, f=0x11, deq
```

UART timing comes from the pin unit's configured bit period. The
lane handles the frame word without issuing an instruction for
each bit.

## SPI controller

[`spi_controller.trw`](spi_controller.trw) generates the clock and
chip select and exchanges bytes with a target. The example uses
`uo[0]` for SCK, `uo[1]` for MOSI, `uo[2]` for CS and `ui[0]` for MISO.

```sh
python -m pytest -q tools/kernels/tests/test_spi_controller.py -k 'mode0 or sigrok'
```

Expect four passing tests with sigrok installed. A reference target
checks the sent bytes and returns a known first byte followed by
the previous transmitted byte. The sigrok check decodes both
directions at 5 MHz.

## I²C memory target

[`i2c_target_eeprom.trw`](i2c_target_eeprom.trw) implements a volatile
256-byte memory with eight-byte page wrap. It uses SDA on `uio[0]`
and SCL on `uio[1]`. The model resolves both lines as open-drain
signals, and a reference controller initiates transfers.

```sh
python -m pytest -q tools/kernels/tests/test_i2c_target_eeprom.py -k memory_transactions
```

Expect eight passing tests across two addresses and four clock
profiles. The tests check address and data acknowledgement,
write/readback, repeated START and page wrap. The
[1 MHz ACK capture](../docs/reports/demo/i2c-ack.png) shows SDA low at
the ninth clock. [Memory target evidence](../docs/reports/PHASE3_I2C_MEMORY.md)

See the [protocol matrix](../docs/guides/protocols.md) for top-port RTL,
routed-netlist and other scenario evidence.

## MIDI, DMX and infrared

These profiles use the same pin units and lanes as UART, SPI and I²C.
The table lists the firmware and what the selected model check observes.

| Profile | Firmware | Check |
| --- | --- | --- |
| MIDI receive | [UART](uart.trw), with `BAUD=31250` | Feeds note-on, note-off, control-change and program-change bytes into the input and checks the same bytes at the host. |
| DMX receive | [DMX](dmx.trw) | Drives a BREAK followed by slots and checks the received data. |
| NEC infrared receive | [NEC](ir_nec.trw) | Feeds demodulated pulses and checks the decoded frame and repeat events. |

From the project venv at the repository root:

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw -p BAUD=31250 \
  -o build/midi.json -r build/midi-report.md
python -m pytest -q tools/kernels/tests/test_simple_protocols.py \
  -k 'midi_rx or dmx_rx'
```

Expect two model tests to pass. For NEC, run
`python -m pytest -q tools/kernels/tests/test_simple_protocols.py -k ir_nec_rx`
separately. This check simulates whole frames and gaps and takes a few minutes.
The MIDI command creates a loadable
image and a compiler report. The DMX and NEC tests compile their default
programs as part of the run. See [routed test coverage](../docs/guides/protocols.md#the-22-routed-protocol-cases)
for the separate MIDI TX, DMX TX and NEC repeat results.

## Additional wire profiles

Run the independent model checks from the project venv.

```sh
python -m pytest -q tools/kernels/tests/test_serial_profiles.py \
  tools/kernels/tests/test_apa102c.py \
  tools/kernels/tests/test_sensor_profiles.py
```

| Firmware | Host input | Output |
| --- | --- | --- |
| [NMEA 0183](nmea0183_tx.trw) | One DATA token per sentence body byte, then EVENT. Supply printable ASCII without the framing characters or checksum. | Default 4,800 baud, 8N1. The firmware inserts the dollar sign, XOR checksum, and CRLF. [Trimble message format](https://receiverhelp.trimble.com/alloy-gnss/en-us/NMEA-0183messages_MessageOverview.html) |
| [Modbus ASCII](modbus_ascii_tx.trw) | One DATA token per binary address, function, or data byte, then EVENT. | Default 19,200 baud, 7E1. The firmware emits colon, uppercase hex, LRC, and CRLF. [Modbus serial guide](https://www.modbus.org/docs/Modbus_over_serial_line_V1.pdf) |
| [SLIP](slip_tx.trw) | One DATA token per packet byte, then EVENT. | Default 115,200 baud, 8N1. The firmware adds END delimiters and escapes reserved bytes. [RFC 1055](https://www.rfc-editor.org/rfc/rfc1055.html) |
| [SLIP receiver](slip_rx.trw) | 115,200 baud 8N1 on ui0. Drain HOST_OUT and stage DATA until EVENT. Discard staged bytes on ERR. | Decodes END and ESC sequences, ignores empty packet boundaries, and recovers at the next valid END after an invalid escape or UART framing error. [RFC 1055](https://www.rfc-editor.org/rfc/rfc1055.html) |
| [SENT fast-channel transmitter](sent_fast_tx.trw) | One DATA word: high nibble is status, lower three nibbles are transmitted from least to most significant. Three zero data nibbles follow. | uo0 emits 3 µs ticks, calibration, status and six data nibbles, CRC and a pause pulse. This example covers fast-channel output. [SENT timing](https://www.tek.com/en/documents/application-note/debugging-sent-automotive-buses-oscilloscope) · [CRC calculation](https://onlinedocs.microchip.com/oxy/GUID-04B5982F-17EC-4A6E-B7FE-72DF0A5463B9-en-US-3/GUID-23F22D39-15E3-4B81-A752-CC095EE469F1.html) |
| [MCP3008 controller](mcp3008_controller.trw) | One DATA token selects channel 0–7. Read the ten-bit result from HOST_OUT. | Three SPI mode 0 bytes under one chip select. SCK, MOSI and CS are on uo0, uo1 and uo2, with MISO on ui0. The default SCK is 500 kHz during the bursts. [ADC datasheet, section 6.1](https://ww1.microchip.com/downloads/aemDocuments/documents/MSLD/ProductDocuments/DataSheets/MCP3004-MCP3008-Data-Sheet-DS20001295.pdf#page=21) |
| [APA102C](apa102c_tx.trw) | Two DATA words per pixel, then EVENT after 1–64 pixels. The words hold brightness and blue, then green and red. | MSB-first data on uo1 and a nominal 500 kHz clock on uo0 during each burst. [APA102C framing](https://www.pololu.com/product/2552) |

The model tests check transmitted framing, received bytes, pulse timing,
and SPI transactions at the simulated pins. The ADC peer supplies synthetic
conversion data. Electrical interfaces, device interoperability, and FPGA
measurements remain open.


## Bus management, CAN, USB and Manchester examples

| Firmware | Host or peer input | Demonstrated model scope |
| --- | --- | --- |
| [Passive CAN](can_passive_rx.trw) | Connect the model's CAN RXD to ui0 and drain HOST_OUT. The final word is tagged EVENT or ERR. | Classical CAN standard, extended, and remote frames, CRC errors, and recovery. The firmware owns no output pads. |
| [JTAG IDCODE](jtag_idcode.trw) | Send EVENT. Read the low 16 bits, then the high 16 bits, from HOST_OUT. | One TAP with IDCODE selected on reset. TCK, TMS and TDI are uo0–2, with TDO on ui0. Reset and scan run entirely in firmware. [TAP signal reference](https://docs.amd.com/r/en-US/am011-versal-acap-trm/JTAG-Controller-Interface-Pins) |
| [Ethernet PHY register read](mdio_clause22_read.trw) | Send DATA with PHY address in bits 9:5 and register address in bits 4:0. | Clause 22 MDIO reads on uio0 with MDC on uo0. The firmware checks the turnaround and reports missing PHYs. This exercises the management bus. Ethernet MAC packet traffic is outside this example. [Clause 22 frame reference](https://docs.amd.com/r/en-US/pg051-tri-mode-eth-mac/MDIO-Transactions) |
| [USB low-speed](usb_ls.trw) | The model host sends endpoint-0 control transfers. | Device and configuration descriptors, short and full requests, SET_ADDRESS, SET_CONFIGURATION, and invalid CRC handling. It also passes on the RTL and the routed netlist with a simulated host. It is a demo, not USB support. [Scope](../docs/reports/LINK_DEMOS.md). [Descriptor reference](https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/usb-configuration-descriptors) |
| [DALI forward](dali_forward_tx.trw) | Send a DATA word containing the address and command bytes. | 1200-bit/s digital 16-bit forward output on uo0. This profile generates the start bit, Manchester data and frame spacing. Bus drive and backward replies remain untested. [DALI frame reference](https://onlinedocs.microchip.com/oxy/GUID-0CDBB4BA-5972-4F58-98B2-3F0408F3E10B-en-US-1/GUID-910C4B97-3A38-4F04-A78A-DF74EE1A3612.html) |
| [RC-5 infrared](ir_rc5_tx.trw) | Send DATA with toggle in bit 11, address in bits 10:6 and command in bits 5:0. The host spaces repeats. | 14-bit classic RC-5 envelope and modulated carrier on uo0. [RC-5 frame reference](https://www.ti.com/lit/an/slaa644b/slaa644b.pdf#page=11) |

Run the independent model peers and pin checks from the project venv:

```sh
python -m pytest -q tools/kernels/tests/test_management_profiles.py \
  tools/kernels/tests/test_can_passive.py tools/kernels/tests/test_dali.py \
  tools/kernels/tests/test_rc5.py
python -m pytest -q tools/kernels/tests/test_usb_ls.py \
  -k 'configuration_descriptor or bad_crcs'
```

DALI and RC-5 checks run at their wire rates and take longer than the
other examples. The built-in reference USB host checks packet data,
CRC handling, turnaround, and lack of drive contention. The original
USB test can also check the resulting capture with sigrok.

## Display, MIDI and Sony infrared

| Firmware | Host input | Checked output |
| --- | --- | --- |
| [MAX7219 display](max7219_display.trw) | One DATA word packs the register address in bits 11:8 and data in bits 7:0. Example sequence: `0x0F00`, `0x090F`, `0x0B03`, `0x0C01`, `0x0107`. | DIN on uo1 sends 16 bits MSB first, with clock on uo0 and a LOAD rising edge on uo2 after the word. [MAX7219 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX7219-MAX7221.pdf#page=6) |
| [MIDI Note On/Off](midi_note_tx.trw) | Set `CHANNEL` from 1 to 16. Send DATA with the note in bits 6:0, velocity in bits 13:7, and bit 15 set for Note Off. | 31,250-baud 8N1 on uo0. Firmware emits an explicit status byte, note, and velocity for each message. [MIDI message definitions](https://midi.org/expanded-midi-1-0-messages-list) |
| [Sony SIRC](ir_sirc12_tx.trw) | Send DATA with the 7-bit command in bits 6:0 and the 5-bit device address in bits 11:7. Space repeat requests at the host. | 12-bit, LSB-first pulse-width coding on uo0, with a 2.4 ms leader burst and 40 kHz carrier. [SIRC waveform reference](https://www.nxp.com/docs/en/application-note/AN3053.pdf#page=16) |

From the project venv:

```sh
python -m pytest -q tools/kernels/tests/test_peripheral_profiles.py
make -C test_internal/chip COCOTB_TEST_MODULES=test_peripheral_firmware
```

The model checks cover all three programs. The chip-level tests load MIDI
and MAX7219 firmware over host SPI and check the output pins. Board
interoperability remains open.

## Two-wire display, thermocouple and RC PPM

| Firmware | Host input | Checked output |
| --- | --- | --- |
| [TM1637](tm1637_display.trw) | EVENT 0 starts a transaction, DATA sends a byte, and EVENT `0x8000` stops. Read each ACK bit from HOST_OUT. | DIO on uio0 and CLK on uio1 carry LSB-first display commands. The receiver drives the ACK bit. [Device timing](https://cdn.velleman.eu/downloads/29/infosheets/tm1637_datasheet.pdf#page=4) |
| [MAX31855](max31855_reader.trw) | Send EVENT and read two DATA words, high first. | SCK on uo0 and CS on uo1 read 32 bits from ui0. The model check retains negative temperature fields and fault bits. [Device datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX31855.pdf#page=5) |
| [Four-channel RC PPM](rc_ppm4_tx.trw) | Compile with `CH1_US` through `CH4_US` between 1000 and 2000. Each EVENT emits a frame. | uo0 produces five 300 µs markers. The first four rising-edge intervals carry channel widths, and the last interval completes the 20 ms period. [PPM timing reference](https://uwarg-docs.atlassian.net/wiki/spaces/efs/pages/2174746687/PPM) |

```sh
python -m pytest -q tools/kernels/tests/test_device_protocols.py
```

These checks use the model at the pins. The PPM check runs two full frames.

## COBS streams and encoder interfaces

| Firmware | Host or peer input | Checked output |
| --- | --- | --- |
| [COBS transmitter](cobs_tx.trw) | Send DATA bytes, then EVENT for a record of 0–32 bytes. | 8N1 on uo0 with COBS code bytes and a zero delimiter. Oversized records report ERR with no partial transmission. [COBS paper](https://stuartcheshire.org/papers/COBSforToN/) |
| [COBS receiver](cobs_rx.trw) | Drive the encoded UART stream on ui0. Drain HOST_OUT and stage DATA until EVENT. | Correct implicit zeros, empty records, and 254-byte blocks. ERR discards a partial record after truncation or bad UART framing. [COBS paper](https://stuartcheshire.org/papers/COBSforToN/) |
| [Quadrature stimulus](quadrature_tx.trw) | Send DATA. Bit 0 selects A-leading (0) or B-leading (1). | uo1 and uo2 drive A and B through all four phases, returning to 00. uo0 exposes the step clock. [Quadrature state reference](https://onlinedocs.microchip.com/oxy/GUID-D6315DA4-4399-4D39-80F4-F1F66A173640-en-US-4/GUID-4959DB5B-88A1-4173-9E00-11A0F33DC51A.html) |
| [SSI 13-bit reader](ssi13_reader.trw) | Send EVENT. An encoder peer updates ui0 on rising edges of uo0. | The firmware returns the raw 13-bit position, MSB first on the wire, and inserts at least 50 µs of clock idle between reads. The test covers a binary frame with no parity or alarm field. [SSI timing](https://www.posital.com/en/ssi-encoder) |

```sh
python -m pytest -q tools/kernels/tests/test_framing_and_motion.py
```

The quadrature and SSI tests use digital pins at the model boundary.
External encoder interface hardware and electrical timing remain outside
these checks.

## JVC remote, XMODEM-CRC and SPI DAC

| Firmware | Host input | Checked output |
| --- | --- | --- |
| [JVC infrared](ir_jvc16_tx.trw) | DATA carries the address in bits 7:0 and command in bits 15:8. The host spaces full-frame requests. | uo0 emits the 37.9 kHz carrier, 8.4 ms leader, 4.2 ms space, 16 LSB-first bits, and stop mark. The headerless repeat profile is outside this example. [JVC physical specification](https://support.jvc.com/consumer/support/documents/RemoteCodes.pdf#page=2) · [JVC timing implementation](https://github.com/Arduino-IRremote/Arduino-IRremote/blob/master/src/ir_JVC.hpp) |
| [XMODEM-CRC](xmodem_crc_tx.trw) | Send EVENT with the block number followed by 128 DATA bytes. An EVENT replaces a partial block. The host handles ACK, retry and EOT. | uo0 emits SOH, number, complement, payload, and the two CRC bytes. Incomplete blocks produce no wire traffic. [XMODEM framing](https://onlinedocs.microchip.com/oxy/GUID-174CB4CE-C435-49E8-BF01-3B8ABC11F056-en-US-8/GUID-EB6C61F9-3885-4D9A-B624-F4FD70745F5B.html) |
| [MCP4921](mcp4921_dac.trw) | DATA carries a 12-bit sample and an optional shutdown flag in bit 15. Select gain and reference buffering at compile time. | One 16-bit mode-0 write, clock on uo0, data on uo1, and CS on uo2. The test checks serial fields and CS timing. [DAC datasheet](https://ww1.microchip.com/downloads/en/devicedoc/21897b.pdf#page=18) |

```sh
python -m pytest -q tools/kernels/tests/test_transfer_and_control_profiles.py
```

The checks exercise digital signals in the model. The DAC voltage and IR
receiver interoperability remain untested.

## Motion, display and bus profiles

All profiles below have independent pin checks in the model. Supply only
logic-level inputs to the simulation. An FPGA or ASIC bench needs the
electrical interface appropriate to each device.

| Firmware | Host or peer input | Checked output |
| --- | --- | --- |
| [Samsung32 IR](ir_samsung32_tx.trw) | DATA packs the address in bits 7:0 and command in bits 15:8. | uo0 sends a full leader, repeated address, command and inverse command. [Samsung format reference](https://github.com/Arduino-IRremote/Arduino-IRremote/blob/master/src/ir_Samsung.hpp) |
| [Morse keyer](morse_key_tx.trw) | DATA holds uppercase ASCII, a digit, or space. | uo0 emits marks and spaces. Test checks dot/dash lengths and letter/word spacing. [ITU Morse specification](https://www.itu.int/rec/R-REC-M.1677-1-200910-I) |
| [PWM capture](pwm_capture.trw) | Input logic pulses on ui0. | HOST_OUT returns high time and period in microseconds, including across timestamp wrap. |
| [STEP/DIR](step_dir_tx.trw) | DATA holds count in bits 7:0 and direction in bit 15. | uo0 emits STEP pulses after uo1 settles to DIR. Zero count has no effect. [Driver interface example](https://www.ti.com/lit/ds/symlink/drv8825.pdf) |
| [MAX6675](max6675_reader.trw) | EVENT starts a read. The peer drives SO on ui0. | SCK on uo0 and CS on uo1 capture 16 bits. Host sees temperature counts or raw fault data. [MAX6675 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/max6675.pdf#page=5) |
| [MCP23S17 write](mcp23s17_write.trw) | DATA contains register address and value. Set the hardware address with `ADDRESS` after the external device is configured for address matching. | uo0/1/2 carry SCK, MOSI, and CS. The model checks the three serial bytes under one CS. [MCP23S17 datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/20001952C.pdf#page=15) |
| [MDIO Clause 22 write](mdio_clause22_write.trw) | EVENT holds PHY and register, then DATA carries the register value. | MDC on uo0 and open-drain MDIO on uio0 carry the full management frame. [MDIO frame reference](https://docs.amd.com/r/en-US/pg051-tri-mode-eth-mac/MDIO-Transactions) |
| [93LC46B Microwire read](microwire_93lc46b_read.trw) | DATA holds a six-bit address. A memory peer drives DO on ui0. | CLK, DI and active-high CS use uo0–2. The host receives one 16-bit word. [Microwire device reference](https://www.microchip.com/en-us/product/93LC46B) |
| [PPM receive](rc_ppm4_rx.trw) | Positive PPM markers on ui0. | HOST_OUT streams four widths and an EVENT at sync. An ERR discards an incomplete or invalid frame. [PPM timing](https://uwarg-docs.atlassian.net/wiki/spaces/efs/pages/2174746687/PPM) |
| [SK6812 RGBW pixel](sk6812_rgbw_pixel.trw) | DATA words contain green:red, then blue:white. | uo0 remains idle until both words arrive, then emits all 32 bits and reset low. [SK6812 RGBW datasheet](https://www.szledcolor.com/download/SK6812RGBW.pdf#page=5) |

```sh
python -m pytest -q tools/kernels/tests/test_additional_bus_profiles.py \
  tools/kernels/tests/test_additional_timing_profiles.py
```

The MCP23S17, MDIO write and SK6812 examples also have chip-level checks
that load firmware over host SPI and observe the protocol pins:

```sh
make -C test_internal/chip COCOTB_TEST_MODULES=test_extended_firmware
```

## Serial peripheral and control profiles

| Firmware | Host or peer input | Checked wire behavior |
| --- | --- | --- |
| [HT1621 system commands](ht1621_lcd_command.trw) and [RAM writes](ht1621_lcd_write.trw) | Send DATA with an eight-bit system command, or use the RAM profile with address in bits 12:8 and nibble in bits 3:0. | WR, DATA and CS on uo0–2. The command profile sends a 12-bit frame. The RAM profile sends the write prefix, address and an LSB-first nibble. [HT1621 datasheet](https://www.holtek.com.tw/webapi/11842/HT1621_21Gv340.pdf#page=14) |
| [TM1638 display](tm1638_display.trw) | EVENT sends a control byte such as `0x44` for fixed addressing. DATA packs display address in bits 11:8 and value in bits 7:0. | uo0–2 carry clock, data and strobe. Bytes travel LSB first. [TM1638 command reference](https://www.edn.com/tm1638/) |
| [MCP3208 ADC](mcp3208_controller.trw) | DATA selects single-ended input 0–7. | SCK, MOSI and CS use uo0–2, with MISO on ui0. HOST_OUT returns the decoded 12-bit conversion code. [MCP3208 reference](https://www.microchip.com/en-us/product/MCP3208) |
| [ADXL345 SPI read](adxl345_spi_read.trw) and [write](adxl345_spi_write.trw) | Read DATA selects a six-bit register. Write DATA packs register then value. | Mode 3 on SCK/MOSI/CS uo0–2 and MISO ui0. The read profile returns a byte. [ADXL345 SPI interface](https://www.analog.com/media/en/technical-documentation/data-sheets/adxl345.pdf#page=14) |
| [DS1302 RTC read](ds1302_rtc_read.trw) | DATA selects clock register 0–7. | SCLK on uo0 and CE on uo1. The station sends the command LSB first and releases pulled-up I/O on uio0 for the reply. HOST_OUT returns the raw register byte. [DS1302 timing](https://www.analog.com/media/en/technical-documentation/data-sheets/DS1302.pdf#page=8) |
| [SD SPI CMD0](sd_spi_cmd0.trw) | Send EVENT after the card's power-up delay. | 80 clocks with CS and MOSI high, followed by CMD0 and an eight-byte response window. HOST_OUT returns four buffered words. Drain them before the next request. The example checks mode entry against a model peer. Filesystem access and the remaining card-init commands are separate. [SD SPI initialization](https://users.ece.utexas.edu/~valvano/EE345M/SD_Physical_Layer_Spec.pdf#page=103) |
| [Modbus RTU transmit](modbus_rtu_tx.trw) | Send DATA bytes for address, function and payload, then EVENT. Set BAUD from 9600 to 115200. | uo0 emits 8E1 frames, the CRC low byte first, and an inter-frame quiet interval. Receivers and transceiver direction are separate. [Modbus serial line guide](https://www.modbus.org/file/secure/modbusoverseriallegacy.pdf) |
| [RC-6 mode 0](ir_rc6_mode0_tx.trw) | EVENT bit 0 sets toggle. DATA holds address in bits 15:8 and command in bits 7:0. | uo0 emits the leader, Manchester envelope, double-width toggle, payload and inter-frame gap on a 36 kHz carrier. [RC-6 timing reference](https://www.renesas.com/en/document/apn/rl78g23-remote-control-signal-reception-rc-6-format?r=1496646#page=4) |

```sh
python -m pytest -q tools/kernels/tests/test_more_serial_peripherals.py \
  tools/kernels/tests/test_rtu_and_rc6.py
make -C test_internal/chip COCOTB_TEST_MODULES=test_serial_peripheral_firmware
```

The model tests run all ten profiles. The chip-level tests cover an
HT1621 RAM write, ADXL345 read, and SD CMD0 through host SPI. Electrical
interface validation and physical peripherals remain open.

### Sensor replies, keyscan and serial monitoring

| Firmware | Host or peer input | Checked behavior |
| --- | --- | --- |
| [DHT11 target](dht11_target.trw) | The peer pulls uio0 low for the start pulse and releases it. Compile with integer `HUMIDITY` and `TEMPERATURE`. | After a valid start, uio0 sends the response pulses, 40 data bits, and checksum. The test rejects a short pulse and checks the response delay. [DHT11 manual](https://www.haoyuelectronics.com/Attachment/DHT11/DHT11.pdf#page=6) |
| [TM1638 keyscan](tm1638_keys.trw) | Send EVENT. The peer responds on uio0 using clock uo0 and strobe uo2. | The firmware emits command `0x42`, releases DIO, and buffers four LSB-first response bytes. [TM1638 key read](https://www.edn.com/tm1638/) |
| [DS1302 burst read](ds1302_rtc_burst.trw) | Send EVENT. The peer responds on uio0 under a single CE window. | Command `0xBF` followed by eight raw bytes buffered for the host. [DS1302 burst reference](https://www.analog.com/media/en/technical-documentation/data-sheets/DS1302.pdf#page=8) |
| [NMEA checksum monitor](nmea0183_rx.trw) | Feed an 8N1 sentence on ui0 at the configured rate. | HOST_OUT returns EVENT for a valid checksum and terminator, or ERR for bad syntax, framing or checksum. [NMEA format reference](https://receiverhelp.trimble.com/alloy-gnss/en-us/NMEA-0183messages_MessageOverview.html) |
| [MIDI Program Change](midi_program_change_tx.trw) | DATA holds program 0–127. Set the MIDI channel with `CHANNEL`. | uo0 sends two bytes at 31,250 baud, with the selected channel in the status byte. [MIDI messages](https://midi.org/expanded-midi-1-0-messages-list) |
| [SSD1306 four-wire serial](ssd1306_spi_write.trw) | DATA carries a byte and command/data selection in bit 15. | uo0, uo1, uo2 and uo4 carry SCK, SDIN, CS and D/C. The model checks the phase of D/C relative to select and clock. [SSD1306 serial format](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf#page=17) |

```sh
python -m pytest -q tools/kernels/tests/test_dht11_target.py \
  tools/kernels/tests/test_sentence_midi_oled.py \
  tools/kernels/tests/test_more_serial_peripherals.py
```

### Firmware queries and instrument responses

| Firmware | Input and observable behavior |
| --- | --- |
| [SSD1306 three-wire serial](ssd1306_spi9_write.trw) | DATA bit 15 is D/C. The low byte follows it MSB first under one chip select. SCK, SDIN and CS use uo0–2. [SSD1306 serial interface](https://cdn-shop.adafruit.com/datasheets/SSD1306.pdf#page=18) |
| [MCP23S17 read](mcp23s17_read.trw) | Send the register number as DATA. SCK, MOSI and CS use uo0–2, and MISO uses ui0. HOST_OUT contains the returned byte. Nonzero device addresses require prior HAEN configuration. [MCP23S17 SPI read](https://ww1.microchip.com/downloads/en/DeviceDoc/20001952C.pdf#page=15) |
| [Winbond W25Q JEDEC ID](w25q_jedec_id.trw) | Send EVENT. On the same SPI pins the firmware sends `0x9F` and reads three bytes. Drain two DATA words before issuing another request. The first is the manufacturer and the second packs the memory type and capacity. [W25Q64JV JEDEC ID](https://media.digikey.com/pdf/Data%20Sheets/Winbond%20PDFs/W25Q64JV_RevK_3-10-21.pdf#page=50) |
| [SD SPI CMD8](sd_spi_cmd8.trw) | Send EVENT after CMD0 with the card in SPI mode. The firmware clocks the CMD8 request for `0x1AA`, reads an eight-byte window, then clocks eight deselected bits. Drain four DATA words before issuing another command. The host interprets R1 and any complete R7 in the window. [SD Physical Layer Simplified Specification](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver7.10.pdf#page=101) |
| [AM2302/DHT22 target](dht22_target.trw) | Pull uio0 low for 1–20 ms then release it with a pull-up. Compile with humidity and temperature magnitude in tenths, and set `NEGATIVE=1` for a negative temperature. The target sends the fixed sample and checksum. [AM2302 manual](https://www.aosong.com/uploadfiles/2025/04/20250417105409216.pdf#page=5) |
| [Panasonic Kaseikyo](ir_kaseikyo_tx.trw) | Send DATA with a 12-bit address, then DATA with an eight-bit command. The 37 kHz carrier on uo0 carries a fixed Panasonic vendor ID, the address and command, and their integrity fields. Space requests at the host. [Kaseikyo frame reference](https://github.com/Arduino-IRremote/Arduino-IRremote/blob/master/src/ir_Kaseikyo.hpp) |
| [u-blox UBX-MON-VER](ubx_mon_ver_poll.trw) | Send EVENT to transmit an eight-byte version query on uo0 at 9600 baud by default. The firmware demonstrates sending the request. A separate receiver handles the response. [u-blox UBX interface description](https://content.u-blox.com/sites/default/files/u-blox-D9-PMP-1.04_InterfaceDescription_UBX-21040023.pdf#page=32) |
| [MAVLink v1 heartbeat](mavlink_v1_heartbeat.trw) | Send EVENT with the sequence in bits 7:0. Compile with the desired system and component IDs. uo0 sends the generic standby heartbeat and calculated CRC at 57600 baud by default. [MAVLink v1 packet serialization](https://mavlink.io/en/guide/serialization) |
| [Wired M-Bus REQ_UD2](mbus_req_ud2.trw) | Send DATA with the primary address in bits 7:0 and the frame count bit in bit 15. uo0 emits a short request at 2400 baud 8E1 by default. The model checks parity, checksum and byte spacing at 9600 baud. An M-Bus transceiver provides electrical signaling. [Wired M-Bus data link layer](https://m-bus.com/documentation-wired/05-data-link-layer) |

```sh
python -m pytest -q tools/kernels/tests/test_expansion_profiles.py
make -C test_internal/chip COCOTB_TEST_MODULES=test_serial_peripheral_firmware \
  COCOTB_TEST_FILTER=test_expansion
```

The whole-chip tests load CMD8 and the three-wire OLED writer over host SPI
and check traffic at the pads. The firmware examples here use simulated
peers and line decoders.

### Buffered SPI reads and additional wire formats

| Firmware | Input and observable behavior |
| --- | --- |
| [ADXL345 axis burst](adxl345_spi_xyz.trw) | Send EVENT to read six bytes starting at DATAX0 under one chip select. Drain all six DATA bytes before another request. The payload is X, Y and Z, low byte first for each. [ADXL345 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/adxl345.pdf#page=18) |
| [MAX31856 conversion and fault read](max31856_spi_sample.trw) | Send EVENT to read 0x0C–0x0F over mode-3 SPI. Drain four DATA bytes before another request. Apply temperature scaling and interpret the fault byte on the host. [MAX31856 datasheet](https://www.analog.com/media/en/technical-documentation/data-sheets/MAX31856.pdf#page=18) |
| [W25Q status read](w25q_status_read.trw) | Send EVENT. The controller transmits `0x05` and returns status register 1, including BUSY and WEL. [W25Q64JV datasheet](https://www.mouser.com/datasheet/2/949/w25q64jv_revj_03272018_plus-1489671.pdf#page=26) |
| [MCP2515 SPI register read](mcp2515_spi_read.trw) | Send DATA with a register number. The controller sends `0x03`, the register number, and eight read clocks. HOST_OUT returns one byte. The device interface is SPI. [MCP2515 datasheet](https://ww1.microchip.com/downloads/en/DeviceDoc/MCP2515-Stand-Alone-CAN-Controller-with-SPI-20001801J.pdf) |
| [SD SPI CMD58](sd_spi_cmd58.trw) | Send EVENT with the card in SPI mode. Drain four DATA words before another command. The host locates R1 and decodes any complete 32-bit OCR in the eight-byte window. [SD Physical Layer Simplified Specification](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver7.10.pdf) |
| [DALI backward frame](dali_backward_tx.trw) | DATA supplies the low-byte reply. The logic-level output on uo0 sends a start, eight Manchester data bits and high idle. Schedule the response from the host and connect through a DALI interface. [Microchip application note](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ApplicationNotes/ApplicationNotes/90003200A.pdf#page=7) |
| [MIDI Control Change](midi_control_change_tx.trw) | DATA packs the controller number in the high byte and value in the low byte. Uo0 sends three 8N1 bytes at 31,250 baud. [MIDI Control Change reference](https://midi.org/midi-1-0-control-change-messages) |
| [RC-5 extended command](ir_rc5_extended_tx.trw) | DATA carries toggle in bit 12, address in bits 11:7 and command in bits 6:0. The second wire bit carries the inverse of the command's high bit. [RC-5 encoder reference](https://github.com/Arduino-IRremote/Arduino-IRremote/blob/master/src/ir_RC5_RC6.hpp) |
| [IEC 62056-21 sign-on](iec62056_signon_tx.trw) | Send EVENT. Uo0 outputs `/?!` plus CR and LF in 7E1 at a nominal 300 baud. The model checks framing at a shortened bit period. Meter replies and optical signaling are separate. [Iskra MT174 meter documentation](https://electricmeters.co.uk/documents/iskra-mt174-td-spec-sheet.pdf#page=21) |
| [Ultrasonic echo](ultrasonic_echo.trw) | Send EVENT with ECHO low. Uo0 supplies a 10 µs trigger. Drive the reply on ui0 and read its width in microseconds. The host times out and reloads if the echo never arrives. [HC-SR04 module timing](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf) |
| [Left-justified stereo audio](audio_left_justified_tx.trw) | Queue alternating 16-bit samples for the left and right channels. Uo0–2 carry BCLK, data and word select. The MSB coincides with the first sampled BCLK edge of the channel. [TI PCM5102A audio formats](https://www.ti.com/lit/ds/symlink/pcm5102a.pdf#page=15) |

```sh
python -m pytest -q tools/kernels/tests/test_backlog_profiles.py
make -C test_internal/chip COCOTB_TEST_MODULES=test_serial_peripheral_firmware \
  COCOTB_TEST_FILTER=test_backlog
```

The whole-chip test loads the ADXL345 burst reader over host SPI and
checks all six returned bytes after the simulated transfer. The other
profiles here have model pin checks.

### Modbus RTU receive and SD card initialization

[Modbus RTU receive](modbus_rtu_rx.trw) monitors logic-level UART on ui0
at 19200 baud, 8E1, with a 50 MHz chip clock. Begin on an idle line.
The receiver buffers up to 256 wire bytes and publishes an EVENT with
their count, then DATA bytes in wire order including the CRC. A rejected
frame publishes only ERR. Codes 1, 2 and 3 cover a UART or inter-character
error, buffer capacity, and a short frame or CRC error, respectively.
Keep the host draining during traffic. If the host stalls on a valid
frame's export, allow it to drain before sending the next frame.
Tests exercise 1.49 and 1.51 character times around t1.5 and 3.49 and
3.51 around t3.5. The polling path has finite service latency, and the
tests leave the exact threshold clocks unqualified. An external
transceiver handles RS-485 signaling. [Modbus serial line specification](https://www.modbus.org/docs/Modbus_over_serial_line_V1.pdf#page=13)

[SD SPI v2 initialization](sd_spi_init.trw) uses uo0, uo1 and uo2 for SCK,
MOSI and CS, with MISO on ui0. With a powered v2-capable card, load this
single image and use the host helper. The transport supplies the 80
deselected clocks, sends the command and returns a 14-byte window in
seven DATA words. The helper drains the window, verifies the CMD8 echo,
retries CMD55/ACMD41 until the card leaves idle, and checks the CMD58 OCR.
It returns the OCR and addressing mode. Reload the firmware after a host
transport timeout to clear any partially drained window. Legacy-card fallback, block I/O,
and the physical connection are outside this example. [SD SPI initialization flow](https://www.sdcard.org/cms/wp-content/themes/sdcard-org/dl.php?f=Part1_Physical_Layer_Simplified_Specification_Ver5.10.pdf#page=197)

```python
from functools import partial

import tripc
from host import Host
from host.sd_spi_init import exchange_window, initialize_sd_spi

# xfer exchanges host SPI bytes through a connection to TRIPWIRE.
host = Host(xfer)
image, _ = tripc.compile_file("programs/sd_spi_init.trw")
host.load(image)
ocr, block_addressed = initialize_sd_spi(partial(exchange_window, host))
```

Run the independent pad-model tests and the whole-chip directed cases
from the project venv.

```sh
PYTHONPATH=tools python -m pytest -q tools/kernels/tests/test_modbus_rtu_rx.py \
  tools/kernels/tests/test_sd_spi_init.py
make -C test_internal/chip WAVES=0 COCOTB_TEST_MODULES=test_protocol_completion
```
