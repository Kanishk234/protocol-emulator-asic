# Random draws: protocols we did not pick

Two draws, each with its own pool and results: [first](#first-draw-sigroks-decoders),
[second](#second-draw-modern-widely-used-protocols). Later we [went on](#going-on-in-the-same-order) down both lists.

# First draw: sigrok's decoders

We wrote these rules, and pushed them, before the draw. The hardware is v1.1.0 and stays unchanged.

## Pool

libsigrokdecode 0.5.3 has 59 decoders that read wires directly. We took out:

- 22 that our programs already covered: am230x, can, dali, dmx512, graycode, i2c, i2s, ir_nec, ir_rc5, ir_rc6,
  jtag, mdio, microwire, morse, onewire_link, ps2, pwm, rgb_led_ws281x, spi, stepper_motor, swd, uart
- usb_signalling, which the USB demo covers
- 7 that are measuring tools or displays, not protocols: counter, guess_bitrate, jitter, ook, seven_segment,
  signature, timing
- ieee488, which is the same bus as gpib

The other 28 are in [`scripts/random_draw.py`](../../scripts/random_draw.py). Some of them need more wires
or more speed than the chip has. We left them in.

## Draw

The first 8 are drawn, in the order of `SHA-256(randomness:name)`. The randomness is
[drand](https://drand.love) round **6758002**, which is published on 2026-12-25 03:58:00 UTC. Nobody knows it before.

## What counts

- **Pass:** a program on the unchanged Verilog, loaded through the host pins, does one useful role of the
  protocol at a standard speed. A test peer or decoder written from the protocol's description must agree.
  Sigrok's decoder must agree too.
- **Partial:** it works, but misses a part that the role needs, or one of the two judges is missing.
- **Does not fit:** we say which limit of the chip stops it.
- **Not done:** we did not finish it.

Nothing is redrawn, and every result is listed here.

## Results

Round 6758002 gave `de7e0c5fe816221e1e242ec1c041a44a2981c59e264f101529438cb37420e0dc`. Drawn, in order:
parallel, t55xx, gpib, dsi, wiegand, usb_power_delivery, rc_encode, dcf77.

**Six pass, one is partial, one does not fit.** DCF77 was partial until its real-time run finished, see below.

| Drawn | Result | What it does, and what is missing |
| --- | --- | --- |
| parallel | **Partial** | [Captures](../../programs/parallel4_rx.trw) 768 items at 10 and 12.5 MHz, but only 4 of the usual 8 data lines. Each pin unit samples one line, and there are four |
| t55xx | **Pass** | [Writes](../../programs/t5577_write.trw) two blocks into a tag model, with a 125 kHz field. Reading a tag is not included |
| gpib | **Does not fit** | One transfer needs 8 data lines and 3 handshake lines at the same time. Four pin units cannot drive or watch 11 lines. We wrote no firmware |
| dsi | **Pass** | [Sends](../../programs/dsi_tx.trw) lamp levels. We found no original document that fixes the idle level, so it is a parameter, and both settings were tested |
| wiegand | **Pass** | [Both ends](../../programs/wiegand.trw), 26 bits. The controller refuses cards with wrong parity |
| usb_power_delivery | **Pass** | [A sink](../../programs/usb_pd_sink.trw) that gets 15 V, 2.5 A from a source with five supplies. It answers each message in time, repeats a lost request, and asks for 5 V if nothing matches. Not included: soft reset, role swaps, vendor messages. A real cable needs a level shifter |
| rc_encode | **Pass** | [PT2262 remote](../../programs/pt2262_tx.trw), four code words of 12 digits |
| dcf77 | **Pass** | [Reads](../../programs/dcf77_rx.trw) time and date, and refuses a minute with wrong parity. The test runs time 500 times faster, by changing the one constant for the sample time, because a real minute is 3 billion clocks. One minute also ran at real speed, see below |

The gpib result follows from counting wires, not from a test.

### DCF77 at real speed

On 2026-12-25 one whole minute ran on the Verilog at real speed: 60 seconds of signal, 3 billion clocks at 50 MHz, with
the program exactly as it is in the repository. The chip gave the three words that the test expects, `0x9407`, `0x0626` and
`0x0526`: 14:07 summer time, Friday, 26 June 2026. The bits are those of the second minute in the fast test. That test
gives sigrok the signal with its real times, and sigrok reads the same date.

This run covers one good minute. That the program refuses wrong parity, starts in the middle of a minute and reads
several minutes in a row was tested only with the faster time. The run took hours in Verilator, by hand on one machine, and
CI does not repeat it. We did not run it on the netlist.

# Second draw: modern, widely used protocols

The first pool came from sigrok, which has many old protocols. This one has protocols found in current
phones, computers, cars, buildings, drones and industry. The hardware is still v1.1.0, unchanged. These rules
were pushed before the draw too.

## Pool

We chose this pool ourselves, knowing the chip, so it is less neutral than the first. To limit that, the
role and speed of each protocol are fixed here, before the draw. The rules for the list:

- We have no firmware for it, and it was not drawn the first time.
- It has a definition of its own on the wires. Payloads carried by UART, I²C, SPI or CAN frames do not count,
  unless the wire settings are special.
- New speeds or options of a protocol we already run do not count. That took out USB full speed and bidirectional
  DShot.
- It needs at most 100 Mbit/s per wire, and digital pins or a common transceiver.

| Name | Role and speed we must show |
| --- | --- |
| `camera_dvp` | Receiver: capture one line of 8-bit pixels with PCLK at 10 MHz or more, HREF and VSYNC |
| `can_fd` | Node: receive one CAN FD frame with 16 data bytes, 500 kbit/s and 2 Mbit/s, and acknowledge it |
| `cjtag` | Probe: switch to OScan1 and read IDCODE |
| `dynamixel_2` | Controller: ping one servo on a half-duplex wire at 1 Mbaud, with CRC-16 |
| `espi` | Controller: GET_CONFIGURATION with CRC at 20 MHz, single I/O |
| `ethernet_10base_t1s` | Send one 64-byte frame with 4B/5B and differential Manchester code at 10 Mbit/s |
| `hub75` | Drive one row pair of a 64x32 RGB panel: 6 data lines, clock, latch, enable and address |
| `hyperbus` | Controller: one register read at 10 MHz or more |
| `i3c_sdr` | Controller: broadcast CCC with ACK, then a private write with parity bits, push-pull at 12.5 MHz |
| `io_link` | Master: wake-up pulse and one type 0 M-sequence with checksum at 38.4 kbaud (COM2) |
| `iso7816` | Reader: receive the answer to reset and send one T=0 command header, with parity and error signal |
| `knx_tp` | Bus device: send one telegram at 9600 bit/s with collision detection, and read the acknowledgement |
| `opentherm` | Boiler controller: send a request and check the answer, 1 kbit/s Manchester |
| `profibus_dp` | Station: answer an FDL status request at 1.5 Mbaud, 8E1, with checksum and direction control |
| `qspi_flash` | Controller: fast read quad output (0x6B) from a flash at 10 MHz or more |
| `rffe` | Controller: register write with parity at 1 MHz or more |
| `rmii` | MAC side: send one 64-byte frame at 50 MHz |
| `sbus` | Receiver: one 25-byte frame, 100 kbaud, 8E2, inverted, to 16 channels |
| `soundwire` | Controller: frame sync and one register write |
| `spmi` | Controller: register write and read with parity at 1 MHz or more |
| `swo` | Probe: receive ITM packets in the Manchester format at 1 Mbit/s or more |
| `updi` | Programmer: SYNCH, LDCS and STCS with ACK at 100 kbaud or more |

Some of these may not fit: they need more wires or more speed than the chip has. They stay in.

## Draw

The first 8, in the order of `SHA-256(randomness:name)`, with [drand](https://drand.love) round **6758042**,
published on 2026-12-25 04:18:00 UTC. Run `python scripts/random_draw.py 2`.

## What counts

The same four results as in the first draw: pass, partial, does not fit, not done. Sigrok has no decoder for most of
these protocols. So here a pass needs a test peer written from the public description, not from our firmware,
and sigrok only where it has a decoder. The chip-level Verilog test must do the whole role in the table.

Nothing is redrawn, and every result is listed here.

## Results

Round 6758042 gave `243dd2463f3e9f1a66209fd58cfbb2dabe93d19d7aef83a21010bc3a5fe286ea`. Drawn, in order:
camera_dvp, sbus, dynamixel_2, i3c_sdr, swo, espi, cjtag, profibus_dp.

**Seven pass, one does not fit.** Originally, sigrok had no decoder in Ubuntu's packaged 0.5.3 set for any of these
wires, so the only judge was a test peer written from public descriptions. In Issue #61 we added independent external
judges for **4 of the 7** passes (pinned upstream `libsigrokdecode` decoders for `sbus` and `cjtag`, and 2-stage
`sigrok-cli` UART framing plus upstream Python libraries for `dynamixel_2` and `profibus_dp`). The other **3** remain
**"own test only"**.

| Drawn | Result | External judge (Issue #61) | What it does, and what is missing |
| --- | --- | --- | --- |
| camera_dvp | **Does not fit** | — | Needs 8 pixel lines at one clock. Each pin unit samples one line, and there are four. We wrote no firmware |
| sbus | **Pass** | **Yes** (RX-only wire: `uart` → vendored `sbus_futaba`) | [Receiver](../../programs/sbus_rx.trw), 16 channels, also with a sender that is 1.5% too fast or slow. Damaged frames are dropped |
| dynamixel_2 | **Pass** | **Yes** (2-stage: `uart` + `dynamixel-sdk==4.1.0`) | [Ping](../../programs/dynamixel2_ping.trw) and its answer, with CRC-16 both ways. Reports a wrong CRC and a missing servo |
| i3c_sdr | **Pass** | **own test only** | [Controller](../../programs/i3c_controller.trw): broadcast command, then a private write, 12.5 MHz. It needs a bus without I²C devices. Not included: reads, address assignment with ENTDAA, interrupts. Test corrected, see below |
| swo | **Pass** | **own test only** | [Probe](../../programs/swo_rx.trw) at 1 Mbit/s, also with 1% clock error. Splits the ITM packets |
| espi | **Pass** | **own test only** | [Controller](../../programs/espi_get_config.trw) at 20 MHz with both CRCs and up to 16 wait states. The chip has to run at 40 MHz. Program corrected, see below |
| cjtag | **Pass** | **Yes** (wire: vendored `cjtag`, OScan1) | [Probe](../../programs/cjtag_idcode.trw): switches to OScan1 and reads three IDCODEs. Descriptions differ on the check bits, so both values were tested |
| profibus_dp | **Pass** | **Yes** (2-stage: `uart` + `pyprofibus==1.13`) | [Station](../../programs/profibus_status.trw) that answers the status request at 1.5 Mbaud. This is the link layer only, without process data |

### External judges added for Issue #61

Run on the unchanged `trw_chip` Verilog under Verilator (`5.049`) with `sigrok-cli 0.7.2` (`libsigrokdecode 0.5.3`) via
`.github/workflows/issue61-external-judges.yaml` (`test_internal/chip/test_issue61_external.py` and
`test_internal/issue61/test_external_vectors_local.py`). Each judged protocol includes deliberate mutant negative controls
so the external judge is proven to reject bad frames.

| Protocol | Judge & pinned version | License | Layer checked | Notes / limitations |
| --- | --- | --- | --- | --- |
| `sbus` | `libsigrokdecode` `sbus_futaba` @ `71f45144` (`test_internal/vendor/libsigrokdecode_issue61/`) | GPL-2.0-or-later | Wire (`uart` 100 kbaud 8E2 inverted → `sbus_futaba`) | Receive-only program: judges the wire waveform sent into `sbus_rx.trw` matches all 16 channels, digital bits, flags, header `0x0F`, and footer `0x00`; 4 mutants (bad parity, bad header, bad footer, inverted polarity) rejected |
| `cjtag` | `libsigrokdecode` `cjtag` @ `71f45144` (`test_internal/vendor/libsigrokdecode_issue61/`) | GPL-2.0-or-later | Wire (`TCKC`/`TMSC` → OScan1 → `DR TDO`) | Verifies chip-driven wires enter `OSCAN1` and decode `0x4BA00477` (32 bits) for both `CHECK=0` and `CHECK=4` (other IDCODEs remain in `test_random_draw.py`); single-bit `TDO`-phase mutant keeps `OSCAN1`, emits 32 bits, and flips exactly 1 bit |
| `dynamixel_2` | `sigrok-cli` `uart` (1 Mbaud 8N1) + `dynamixel-sdk==4.1.0` | GPL-3.0+ / Apache-2.0 | 2-stage (wire → bytes → official SDK) | Verifies chip TX matches official ROBOTIS e-Manual Ping (`FF FF FD 00 01 03 00 01 19 4E`) and RX decodes the official XM430-W210 Status packet (`FF FF FD 00 01 07 00 55 00 06 04 26 65 5D`); `build_dynamixel2_tx` also checks Broadcast Ping and Read `0x0084`; CRC and payload mutants rejected by both chip and SDK |
| `profibus_dp` | `sigrok-cli` `uart` (1.5 Mbaud 8E1) + `pyprofibus==1.13` | GPL-3.0+ / GPL-2.0+ | 2-stage (wire → bytes → `FdlTelegram.fromRawData`) | Requests generated by `FdlTelegram_FdlStat_Req`; chip TX (`uo0`) decoded by `sigrok-cli` `uart` (even parity, separate warning pass) matches `FdlTelegram_FdlStat_Con` for masters `1`, `2`, `126`; RS-485 DE (`uo1`) and turnaround timing remain covered in `test_random_draw.py`; bad FCS, bad ED, and bad parity mutants rejected |
| `i3c_sdr` | **own test only** | — | — | No mainline `libsigrokdecode` decoder exists |
| `swo` | **own test only** | — | — | Mainline `libsigrokdecode` `arm_itm` decodes NRZ UART only, not Manchester `TRACESWO` |
| `espi` | **own test only** | — | — | No mainline `libsigrokdecode`, Wireshark, or lightweight PyPI eSPI decoder exists |

The vendored `libsigrokdecode_issue61` directory carries unmodified upstream files plus `common.srdhelper` (required by
`libsigrokdecode 0.5.3` for `bitpack_lsb` and `SrdStrEnum`), `COPYING`, and SHA-256 `PROVENANCE.json` verified before
every subprocess call in `tools/sigrok_support.py`. Separate annotation passes are used for `uart` (`rx-data` vs
`rx-parity-err:rx-warnings:rx-break`) so hex byte `0xFE` cannot collide with frame-error abbreviation `FE`.
Verification commands:

```sh
python -m pytest -v test_internal/issue61/test_external_vectors_local.py
make -C test_internal/chip SIM=verilator COCOTB_TEST_MODULES=test_issue61_external
```

On commit `8d04c3d2` (CI run `53207263776`), `test_external_vectors_local.py` passed `9/9` (`6.74s`, with
`ISSUE61_REQUIRE_EXTERNAL_SDKS=1`) and `test_issue61_external` passed `5/5` (`53.48s`) under Verilator.

### Corrected on 2026-12-25, after the draw

A review found two mistakes in what we had first reported here.

- **eSPI, in the program.** It ran the chip at 50 MHz and made each eSPI clock 2.5 chip clocks long. The periods were
  40 and 60 ns in turn. That is 20 MHz on average, but the specification asks for at least 50 ns every time. Now the
  chip runs at 40 MHz and every period is 50 ns. The rules above fix the speed on the wire, not the clock of the chip,
  so the result stays a pass. The test now measures each time that table 23 of the specification sets for the
  controller's signals, and the old program fails it.
- **I3C, in the test.** It sent RSTDAA, which makes a device forget its address, and then expected an answer at that
  address. The test device now obeys the commands it gets. The program did not change, and it reports the missing
  answer correctly. The test also checks the slow part of an address now, where SCL has to stay low for 200 ns.

One limit of the eSPI program would show only on a real board. With 2 chip clocks per bit, an answer whose edges fall
right on a chip clock edge can be read wrongly. In simulation the program reads answers that come 0 to 22 ns after the
clock falls, with 3 ns of jitter. The specification allows up to 20 ns, but the delays of pads and wires come on top.
With answers at any moment it fails at 20 MHz and passes at 10 MHz. [Report](INPUT_UNCERTAINTY.md)

# How to run them

```sh
make -C test_internal/chip SIM=verilator COCOTB_TEST_MODULES=test_random_draw
```

The tests load the programs through the host pins of the released Verilog. CI runs them in the `random-draw` job of the
`unit` workflow. All 29 cases of these 16 protocols pass under Verilator, and so do the 9 of the ones below.

Eight programs also pass on the submitted netlist, without delays, each with one setting of its test or more: parallel,
usb_power_delivery, dynamixel_2, i3c_sdr, swo, espi, cjtag and profibus_dp. The others are too slow on the wire for a
gate-level simulation, and we did not run them there.

All of this is simulation with digital levels. No real device was connected.

# Going on in the same order

The draw puts the whole pool in an order, and the first 8 were the ones we promised. On 2026-12-26 we took the next ones:
three from the first pool and two from the second, without skipping any. We had not said before how many we would do, so
these do not change the counts above. We stopped there. The next would have been sda2506 and rffe.

**Four pass, one does not fit.**

| Pool, place | Protocol | Result | What it does, and what is missing |
| --- | --- | --- | --- |
| 1, 9 | em4100 | **Pass** | [Reader](../../programs/em4100_reader.trw) for 125 kHz tags: finds the start of a frame, checks all 14 parity bits, gives the 40 data bits. Sigrok reads the same three tags. The test runs the field 10 times faster. One tag also at real speed |
| 1, 10 | lpc | **Does not fit** | LCLK, LFRAME# and four LAD lines work together at 33 MHz. That is six lines for four pin units. We wrote no firmware |
| 1, 11 | sdcard_sd | **Pass** | [Host](../../programs/sd_native_init.trw) for the command line in the card's own mode, 400 kHz: resets a card, reads its CID and CSD, gives it an address, selects it. Makes and checks the CRC-7, reports a missing or damaged answer. Sigrok reads the same commands and CRCs. Data transfer is not included |
| 2, 9 | iso7816 | **Pass** | [Reader](../../programs/iso7816_reader.trw), T=0 at 3.57 MHz, 9,600 bit/s: resets the card, reads its answer in direct or inverse coding, sends a command header and data. Uses the error signal in both directions and gives up after four refusals. Power and time limits are left to the host |
| 2, 10 | rmii | **Pass** | [Sender](../../programs/rmii_tx.trw): one 64-byte frame at 100 Mbit/s, two bits on every clock of 50 MHz, with the CRC-32 made on the chip. Each lane feeds one data line. The chip has to run on the PHY's clock. The delay from that clock to the pads was not measured |

These tests run like the others, on the unchanged Verilog through the host pins, in the same CI job. We did not run them on
the netlist.

# Sources for the peers

- T5577: [Microchip data sheet](https://ww1.microchip.com/downloads/en/DeviceDoc/ATA5577C-Read-Write-LF-RFID-IDIC-100-to-150-kHz-Data-Sheet-DS70005357B.pdf)
- DSI: [Wikipedia](https://en.wikipedia.org/wiki/Digital_Serial_Interface)
- cJTAG: [protocol notes of an open-source adapter](https://github.com/kuopinghsu/cjtag/blob/main/docs/PROTOCOL.md)
- eSPI: Intel eSPI Interface Base Specification, revisions 1.5 and 1.6
- I3C: MIPI's [frequently asked questions](https://mipi.org/resources/I3C-frequently-asked-questions), the
  [commands](https://onlinedocs.microchip.com/oxy/GUID-20DC4AC0-78C3-43D4-B405-15D8B752B254-en-US-5/GUID-2B0570AE-C928-451F-9709-2B2F4B570D1C.html)
  in a Microchip data sheet, ST's application note AN5879, and the bus times in
  [Linux](https://github.com/torvalds/linux/blob/v6.12/include/linux/i3c/master.h)
- SWO and ITM: ARM DDI 0314H, CoreSight Components, tables 11-11 and following
- USB Power Delivery: times from the electrical tables of the TI TUSB422 data sheet, and sigrok's decoder
- SD card, smart card, RMII and EM4100: the commonly published frame formats and times, and sigrok's decoders for the SD
  card and EM4100. We did not have the SD, ISO or RMII documents at hand
- The others follow the commonly published frame formats. We did not have the official I3C, PROFIBUS or USB Power
  Delivery documents.
