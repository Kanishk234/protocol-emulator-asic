# FPGA results

The v1.1 TRIPWIRE RTL, main at `cfcc3a00`, running on a PYNQ-Z2 at 50 MHz on
2026-12-23. All tests in the first table ran inside the FPGA, with no wires and no outside devices. On 2026-12-25 it
also [talked to a real chip](#a-real-device-the-audio-chip). The next chip, v1.2, has [its own results](#the-v12-chip).

The bitstream was built before this work was committed: the test hardware now in
`57b5bede` (only a comment has changed since) and the v1.1 `src/trw_host.v` fix. Every file in its `src/` and `programs/` is identical
to `cfcc3a00`. Bitstream SHA-256: `a1fb8ef4bb132cab8ef7098ac4a695554eec8655498e3c0c61f0a1506cc4c163`.
Timing is met with 1.585 ns setup and 0.042 ns hold slack.

## Results

| Test | Result |
| --- | --- |
| Chip ID | 2000 of 2000 reads correct |
| Recordings from the v1.1 RTL | 146 of 146 match on all 24 output signals, about 51 million clocks |
| HOST_OUT bug, 720-byte sweep | 0 lost. The RTL before the fix loses 1 |
| Old recording with the bug | Differs, as it must. This shows the player catches the bug |
| Chip checking itself: UART, SPI, I²C | 10 of 10 rounds |
| Separate UART, SPI and I²C partners, chip as controller and target | 10 of 10 rounds |
| UART and I²C at the same time | 10 of 10 rounds |
| UART bursts of 8192 bytes | 50 of 50 |
| Demo notebook | 10 of 10 cells ran |
| Stress test, 1 hour, random protocol order | 24,326 rounds, 0 failed |
| Stress test, 4 hours, on an earlier trial version of the fix | 102,228 rounds, 0 failed |

Changing between UART and I²C takes about 90 ms, including the firmware load,
without reprogramming the FPGA. Speed limits are in [TEST_PLAN.md](TEST_PLAN.md).

## The v1.2 chip

On 2026-12-28 and 29 the chip of step 5 of [the plan for v1.2](../../docs/design/V1_2_PLAN.md) (`63d29c70`) ran the full check
(`tools/host/full_check.py`) on the same board at 50 MHz. All other results on this page are from v1.1.0. The real devices below were not
connected again.

| Test | Result |
| --- | --- |
| Chip ID | 2,000 of 2,000 reads correct, over 20 resets |
| Chip checking itself: UART, SPI, I²C | 10 of 10 rounds |
| Separate UART, SPI and I²C partners inside the FPGA, also two and three at once | All pass |
| UART bursts of 8,192 bytes | 50 of 50 |
| Recordings of simulations of this chip, 67 of them with random programs | 213 of 213 match on all 24 output signals |
| A new program loaded over the old one, without a reset | 300 of 300 rounds. 917 loads, 137 different programs |
| Random tests for one hour | 12,904 rounds, 0 failed. Each of the nine kinds ran 1,376 to 1,482 times |

**The first run had one wrong recording.** 185 of 186 matched, and `random.clear_89005` differed in one clock while a program was loaded. The
board was right. The simulator that made the recording let a new setting through one clock early (BUGS #216). We made this recording again
from a build with flip-flops in place of the latches, and added 27 new ones. We stopped the first run in its random hour, where the wrong
recording had failed twice more. The table is the second run, from start to end.

The programs are those of `63d29c70`. `can` changed right after it and `ps2_host` a day later (BUGS #217 and #219).

**What the recordings would not notice.** We put the faults of v1.1.0 back into this chip, one at a time, and played 173 of the recordings in
simulation. They notice six of them (#157, #159, #162, #163, #164 and #167), but not #158, #160, #161, #165, #166, #172, #173, #182 and #185 to
#190. Those need rare moments, and the tests of the pin units and the proofs cover them. We did not try #210. It has its own test at the
pins (`test_hdlc_fill.py`).

Bitstream SHA-256: `b5a3b91f88ae24c577c34d9953ff982483f64a5d6d10b9a940d7afc384d5aa8a`. Timing is met with 1.080 ns setup and
0.022 ns hold slack.

## A real device: the audio chip

On 2026-12-25 TRIPWIRE set up the board's ADAU1761 audio chip over I²C and read it back. It ran the shipped
`i2c_controller` program, and nothing in `src/` or `programs/` was changed for it. The expected start values come from
the Linux driver.

| Test | Result |
| --- | --- |
| All 112 usual I²C addresses | Only `0x3b` answers, as it should |
| Four registers with known start values | Correct at 100 and 385 kHz |
| Random bytes written to volume registers and read back | 4,000 at 100 kHz and 84,000 at 385 kHz, 0 wrong |
| The audio chip's clock circuit (PLL) | Goes from unlocked to locked within 3.1 ms |
| Control: its input clock stopped | No new lock. It locks again when the clock returns |

**The first run failed.** Our test expected the lock bit to clear when the PLL is switched off. The real chip freezes
that bit instead. It also mixes the last volume byte it read into its clock registers while its core clock is off.
Linux's own I²C driver, on the same board, read the same in both cases. So we corrected the test and our model of the
audio chip. The design and the firmware stayed as they were.

The bitstream was built from `28da6caa` plus the audio wiring, which was not committed yet. SHA-256:
`02301d2d7f2f3a0d1077ebe4a1bf1f54f65333aa896920c8b39e047e6dcb9dfc`. Timing is met with 1.003 ns setup and 0.022 ns
hold slack.

This is one device on short board wires at 3.3 V. The FPGA drove the pins, not our chip. We
have not measured the wires with a scope or a logic analyzer.

## Sound in headphones

On 2026-12-25 TRIPWIRE also played sound. The shipped `i2c_controller` sets the audio chip up, and then the shipped `i2s`
sends it 16,276 samples per second for each ear. Every sample left in time, in every run:

| Sound | Length | 16-bit words sent |
| --- | --- | --- |
| Armstrong on the Moon, then a US Marine Band march | 49.9 s | 1,624,756 of 1,624,756 |
| Kennedy's speech of 1962, then the march (the video) | 46.0 s | 1,497,392 of 1,497,392 |
| A US Air Force band | 60.0 s | 1,953,124 of 1,953,124 |

A team member listened with wired headphones. In a test tune they heard the first tone only on the left and the second
only on the right, recognized the *Ode to Joy*, and heard no crackling or gaps. The tune ends with a random number of
beeps, from 3 to 9, which nobody knew before. They counted 4, and 4 was right. The recordings played at full volume, with
the headphones on a table, and the march sounded clean.

**A faster version did not work out.** At 24,414 samples per second `i2s` stalled, because our link from the FPGA to the
processor could not carry the samples that the audio chip sends back. A program that only plays kept up. At full volume its
sound cut out in the headphones, although every sample was sent in time, so we went back to `i2s`. A fault in how we read WAV
files, found two days later, would explain it (BUGS #195).

This was one listener. We did not measure the sound. It used the build described in the next section.

## The audio chip over SPI, while it plays

On 2026-12-27 `spi_i2s` played music over I²S and changed the volume over SPI at the same time. The audio chip made the sound clocks.

| Test | Result |
| --- | --- |
| Random bytes written and read back with `spi_controller`, no music | 10,000 at 1 MHz and 10,000 at 5 MHz, 20,048 messages, 0 errors |
| Volume settings during and around the filmed run, SPI at 1 MHz | 54 of 54 read back right |
| The video's sound against the original march, in pieces of 1 s | Found in all 54 pieces, but only weakly in the two quietest, at −12 dB. The two stay together within about 1 ms |
| Pieces with only one ear on | 24 of 24 match that ear's half of the stereo better than the other's |

The last two rows compare the sound of a phone with the song, by cross-correlation from 400 Hz to 5 kHz. The phone was far from the
headphones, so this says nothing about how good the music sounds. Before this, the first video had gaps of 2.75 s. The script that reads
the song had put silence there, and the chip played it (BUGS #195).

The build is the one of [the terminal](#a-linux-terminal-over-uart).

## A laptop finds a monitor

On 2026-12-25 a Windows laptop was connected to the board's HDMI input with a cable. `edid_monitor` ran on TRIPWIRE and
answered over the cable's I²C wires (DDC). Nothing on the board receives a picture.

| Test | Result |
| --- | --- |
| First, the board's own I²C controller reads all 128 bytes, inside the FPGA | 20 of 20 right, and no answer to any other address from 0x08 to 0x77 |
| Laptop A, name `TRIPWIRE` | Windows listed the monitor by name and used it at 1280 × 720, 60 Hz. The 128 bytes in its registry were all right |
| Laptop A again, name `HELLO JUDGES` | Windows listed the new name. The 128 bytes were all right |
| Laptop A on 2026-12-26, both names, for the [video](https://drive.google.com/file/d/1Pdlkvn2VYd4HAeKQOiE3znd-_1z_dJYg/view) | Windows listed both. Before each, the board's own controller read the bytes right 20 of 20 times |
| Laptop B, same cable and port | Windows noticed a screen ("wired display") but got no name |

With laptop B, clock ticks arrived on SCL each time the board announced a screen, but SDA almost never went low. TRIPWIRE saw
no START, so it had nothing to answer. We do not know why. One theory is the laptop's own port. We have not tried a third
computer.

## A TV obeys

On 2026-12-26 an LG TV was connected to the board's HDMI output, input 1 of the TV, with HDMI-CEC (SIMPLINK) turned on.
`hdmi_cec` ran on TRIPWIRE. It made and checked every bit on the control wire, and the board's processor chose the messages.
This first build had no picture.

| Test | Result |
| --- | --- |
| Nothing plugged in: 20 messages of 10 bytes to everyone | TRIPWIRE read all 20 back right, 24.0 ms per byte. A message to a TV got no confirmation |
| "Who made you?" and "are you on?" | The TV answered LG and on. It asked for our name and got it |
| Off | The TV went to standby and said so |
| On | The TV woke up and said so |
| Volume up, volume down (also held for 2 s) and mute | The TV confirmed every message, and nothing happened |
| A text for the screen (Set OSD String) | The TV confirmed every message, and no text appeared |

One person watched the TV. We do not know why it ignores the volume keys and the text. One TV, and we have not tried another.

Build SHA-256: `0ebe432663a21a6219535d6e3bc563567a925bbf5e09c0af84aa801e7d0316bd`. Timing is met with 0.825 ns setup and 0.035 ns
hold slack.

**Text on the screen.** A later build the same day adds a picture. TRIPWIRE sent HELLO JUDGES over its UART to a separate
circuit in the FPGA, which drew it. The circuit returned every letter right, and the person saw the words on the TV. Then the
whole demo was filmed in one take: the TV answered our questions, went off and on, and showed TRIPWIRE and HELLO JUDGES. In
simulation, all 921,600 pixels of one frame were right. SHA-256:
`14d774046606b6ba90efd56585b547ca62f1dea56181decbe79bc709381747f5`. Timing is met with 1.050 ns setup and 0.027 ns hold slack.

## A Linux terminal over UART

On 2026-12-27 `uart` carried a login to the board's own Linux at 115200 baud. A page on a laptop took the keys. Each one went through
TRIPWIRE to a separate Xilinx UART in the FPGA, and a script passed it on to the login. What Linux printed took the same way back.

| Test | Result |
| --- | --- |
| 10,000 random bytes each way at once, 7 times | 0 errors, 1.44 to 1.50 s each. The wire alone needs 0.87 s |
| Log in, `uname -a`, `ls` | Worked. One answer, timed from the laptop, was back in 0.06 s |
| TRIPWIRE held in reset | A typed line did not arrive, and nothing was printed |
| Started again | The same login went on |

One of the seven runs is in a video, filmed in one take together with the login and the reset. The UART wires stay inside the FPGA.
TRIPWIRE runs at 50 MHz and the other UART at 47.6 MHz, from the same source.

SHA-256: `4899cb89ab0f0e701b78ebb5f51a22c3f71218b3d4d7cbfaae7a16a0366e07ad`. Timing is met with 1.521 ns setup and 0.038 ns hold
slack.

## Three protocols at once

On 2026-12-25 `uart_spi_i2c` ran a UART, an SPI target and an I²C target at the same time, against three separate partners
inside the FPGA. 141 of 141 runs passed. In all 2,256 rounds the three were active together, and every byte was right
in both directions. I²C ran at 100 kHz. [What went wrong first, and the limit at 400 kHz](../../docs/reports/THREE_AT_ONCE.md#on-the-fpga).

This used a later build, with the HDMI and USB plugs, the audio chip and a faster host link. The audio test passed on it
again. SHA-256: `35ffee4edb601483e6d61755a4663938a6b911f66a3a8ceee12bb8bce79099c5`. Timing is met with 1.481 ns setup and
0.012 ns hold slack. The USB plug has not been tested with a computer.

## UART, SPI and I²C at once, with an audio chip and a laptop

On 2026-12-28 `volume_monitor` took keys over UART, set the volume of the board's audio chip over SPI, and gave a Windows laptop the
volume as the name of a monitor, over I²C (DDC, HDMI input). SPI ran at 5 MHz and UART at 115200 baud.

| Test | Result |
| --- | --- |
| Without the laptop and the audio chip: the board's own I²C controller reads the second half of the EDID 200 times, while 16,000 random letters arrive | 12,800 bytes, 0 errors |
| 20,000 random letters with the audio chip, no laptop | 40,002 SPI messages, 0 errors. The audio chip then had the right volume in both ears |
| A first run with the laptop and music | 18,809 letters, 37,620 SPI messages, 17 full reads by the laptop, 0 errors |
| The filmed run | 14,219 letters, 28,440 SPI messages, 13 full reads by the laptop, 0 errors |
| Names in the Windows settings in the video | `VOLUME` 14, 24, 25, 18, 17, 15 and 20. All 7 match the page |

An error means a report from TRIPWIRE that is missing or not the expected one, or a wrong byte over I²C. For SPI, TRIPWIRE reports what it
sent. It does not read the audio chip back while it runs. The music got louder and quieter with the keys, for one listener and in the
video. It goes through the audio chip and not through TRIPWIRE. The other end of UART is a Xilinx block in the same FPGA, and it only
sends. A laptop reads the name only when a monitor is announced, so the board's processor drops and raises the hot plug wire after
the last key.

This is a new build. SHA-256: `a95f876365cc154db8557a40fb22d5ced508d3f409bb876a8507658541adb4bf`. Timing is met with 1.444 ns setup and 0.019 ns hold slack.

## What a recording is

A chip-level simulation test that passed, saved as every input and output pin on
every clock. The FPGA plays the inputs into the design and compares its outputs.
A match means the hardware behaves like the RTL. It does not show that the
simulated test itself was right, and it is not a test with a real device.

## Limits

- Three kinds of real device were tested: the audio chip on the same board, and two laptops and a TV on an HDMI cable. One laptop got no name. No boards were wired to the pins.
- The FPGA uses block RAM and flip-flops in place of some chip memory. It says
  nothing about the chip's power, analog behavior, maximum clock or manufacturing.
- UART with a separate partner was tested only at 115200 baud.

## Repeat it

```sh
scripts/check_pynq_partners.sh
python scripts/record_replays.py build/replays
python scripts/build_pynq_z2.py
python scripts/package_pynq_z2.py build/pynq-z2-vivado-XXXX --replays build/replays
```

Set `HOST_POLL_FIXED=1` when recording RTL with the fix. Unzip `tripwire_pynq.zip`
on the board and run `tripwire_bringup.ipynb`, `tripwire_demo.ipynb` and `tripwire_audio.ipynb`. For the
stress test, run `python3 tools/host/stress.py HOURS` in the `tripwire` folder.

## Programs covered

99 of the 105 programs in `programs/` have at least one recording. The match
between programs and chip tests was read from the test sources.

Not covered:

| Program | Why |
| --- | --- |
| `xmodem_crc_tx` | The test window ends early. All 182 bytes sent before that were correct |
| `audio_left_justified_tx`, `ultrasonic_echo` | The tests assume a faster host link than the recorder's |
| `i2c_capture`, `spi_capture`, `usb_ls` | No test that can be recorded |

| Program | Recordings |
| --- | --- |
| `adxl345_spi_read` | `profile.adxl345_spi_read`, `serial_peripheral_firmware.adxl345_spi_mode3_register_read` |
| `adxl345_spi_write` | `profile.adxl345_spi_write` |
| `adxl345_spi_xyz` | `profile.adxl345_spi_xyz`, `serial_peripheral_firmware.backlog_adxl345_burst_with_late_drain` |
| `apa102c_tx` | `profile.apa102c_tx` |
| `can` | `l3.l3_can_standard_frame_and_ack` |
| `can_passive_rx` | `profile.can_passive_rx` |
| `cobs_rx` | `profile.cobs_rx` |
| `cobs_tx` | `profile.cobs_tx` |
| `dali_backward_tx` | `profile.dali_backward_tx` |
| `dali_forward_tx` | `profile.dali_forward_tx` |
| `dht11_target` | `profile.dht11_target` |
| `dht22_target` | `profile.dht22_target` |
| `dmx` | `profile.dmx`, `l3.l3_dmx_tx` |
| `ds1302_rtc_burst` | `profile.ds1302_rtc_burst` |
| `ds1302_rtc_read` | `profile.ds1302_rtc_read` |
| `dshot` | `profile.dshot`, `l3.l3_dshot_tx` |
| `hdlc` | `l3.l3_hdlc_tx_loopback` |
| `ht1621_lcd_command` | `profile.ht1621_lcd_command` |
| `ht1621_lcd_write` | `profile.ht1621_lcd_write`, `serial_peripheral_firmware.ht1621_register_prefix_and_lsb_nibble` |
| `i2c_controller` | `l3.l3_i2c_controller`, `metamorphic_timing.native_routine_permutation_with_matched_phase` |
| `i2c_controller_arbitration` | `i2c_arbitration.arbitration_release_and_recovery`, `i2c_arbitration_normal.normal_write_nack_and_stretch` |
| `i2c_controller_arbitration_1mhz` | `i2c_arbitration_1mhz.arbitration_release_and_recovery` |
| `i2c_target` | `l3.l3_i2c_target` |
| `i2c_target_eeprom` | `phase3.i2c_memory_eeprom`, `phase3.i2c_memory_recovery` |
| `i2c_target_eeprom_guard` | `phase3.i2c_memory_guard` |
| `i2s` | `l3.l3_i2s` |
| `iec62056_signon_tx` | `profile.iec62056_signon_tx` |
| `ir_jvc16_tx` | `profile.ir_jvc16_tx` |
| `ir_kaseikyo_tx` | `profile.ir_kaseikyo_tx` |
| `ir_nec` | `l3.l3_ir_nec_repeat_rx` |
| `ir_rc5_extended_tx` | `profile.ir_rc5_extended_tx` |
| `ir_rc5_tx` | `profile.ir_rc5_tx` |
| `ir_rc6_mode0_tx` | `profile.ir_rc6_mode0_tx` |
| `ir_samsung32_tx` | `profile.ir_samsung32_tx` |
| `ir_sirc12_tx` | `profile.ir_sirc12_tx` |
| `jtag` | `l3.l3_jtag_idcode` |
| `jtag_idcode` | `profile.jtag_idcode` |
| `lin` | `l3.l3_lin_commander_publish_response` |
| `mavlink_v1_heartbeat` | `profile.mavlink_v1_heartbeat` |
| `max31855_reader` | `profile.max31855_reader` |
| `max31856_spi_sample` | `profile.max31856_spi_sample` |
| `max6675_reader` | `profile.max6675_reader` |
| `max7219_display` | `profile.max7219_display`, `peripheral_firmware.max7219_register_latch` |
| `mbus_req_ud2` | `profile.mbus_req_ud2` |
| `mcp23s17_read` | `profile.mcp23s17_read` |
| `mcp23s17_write` | `profile.mcp23s17_write`, `extended_firmware.mcp23s17_register_write` |
| `mcp2515_spi_read` | `profile.mcp2515_spi_read` |
| `mcp3008_controller` | `profile.mcp3008_controller` |
| `mcp3208_controller` | `profile.mcp3208_controller` |
| `mcp4921_dac` | `profile.mcp4921_dac` |
| `mdio_clause22_read` | `profile.mdio_clause22_read` |
| `mdio_clause22_write` | `profile.mdio_clause22_write`, `extended_firmware.mdio_clause22_write` |
| `microwire_93lc46b_read` | `profile.microwire_93lc46b_read` |
| `midi_control_change_tx` | `profile.midi_control_change_tx` |
| `midi_note_tx` | `profile.midi_note_tx`, `peripheral_firmware.midi_note_commands` |
| `midi_program_change_tx` | `profile.midi_program_change_tx` |
| `modbus_ascii_tx` | `profile.modbus_ascii_tx` |
| `modbus_rtu_rx` | `protocol_completion.modbus_rtu_rejects_crc_then_releases_good_frame` |
| `modbus_rtu_tx` | `profile.modbus_rtu_tx` |
| `morse_key_tx` | `profile.morse_key_tx` |
| `nmea0183_rx` | `profile.nmea0183_rx` |
| `nmea0183_tx` | `profile.nmea0183_tx` |
| `onewire` | `l3.l3_onewire_read_rom` |
| `onewire_master` | `onewire_overdrive.onewire_entry_required_and_presence_corners`, `onewire_overdrive.onewire_speed_entry_read_and_exit` |
| `ps2_host` | `l3.l3_ps2_host_to_device`, `l3.l3_ps2_device_to_host` |
| `pwm_capture` | `profile.pwm_capture` |
| `quadrature_tx` | `profile.quadrature_tx` |
| `rc_ppm4_rx` | `profile.rc_ppm4_rx` |
| `rc_ppm4_tx` | `profile.rc_ppm4_tx` |
| `sd_spi_cmd0` | `profile.sd_spi_cmd0`, `serial_peripheral_firmware.sd_cmd0_high_clocks_header_and_r1` |
| `sd_spi_cmd58` | `profile.sd_spi_cmd58` |
| `sd_spi_cmd8` | `profile.sd_spi_cmd8`, `serial_peripheral_firmware.expansion_sd_cmd8_r7_window_and_release_clocks` |
| `sd_spi_init` | `protocol_completion.sd_spi_init_cmd55_acmd41_and_cmd58` |
| `sent_fast_tx` | `profile.sent_fast_tx` |
| `servo` | `l3.l3_servo_pwm` |
| `sk6812_rgbw_pixel` | `extended_firmware.sk6812_full_pixel_after_two_host_writes` |
| `slip_rx` | `profile.slip_rx` |
| `slip_tx` | `profile.slip_tx` |
| `smbus` | `l3.l3_smbus_word_pec` |
| `spi_controller` | `l3.l3_spi_controller` |
| `spi_controller_modes` | `spi_modes.native_spi_modes` |
| `spi_target` | `l3.l3_spi_target` |
| `spi_target_flash` | `spi_flash_rate.spi_781250_hz`, `spi_flash.spi_memory_reads`, `spi_flash.spi_memory_abort_recovery` |
| `ssd1306_spi9_write` | `profile.ssd1306_spi9_write`, `serial_peripheral_firmware.expansion_ssd1306_three_wire_command_and_data` |
| `ssd1306_spi_write` | `profile.ssd1306_spi_write` |
| `ssi13_reader` | `profile.ssi13_reader` |
| `step_dir_tx` | `profile.step_dir_tx` |
| `swd` | `l3.l3_swd_dpidr_read_with_wait_retry` |
| `tm1637_display` | `profile.tm1637_display` |
| `tm1638_display` | `profile.tm1638_display` |
| `tm1638_keys` | `profile.tm1638_keys` |
| `uart` | `l3.l3_uart_rx_framing`, `l3.l3_uart_tx`, `l3.l3_midi_tx`, `metamorphic_timing.uart_programmed_scale`, `uart_rates.legacy_uart_rx_endpoints` |
| `uart_bridge_capture` | `uart_bridge.uart_multicast_echo_capture_and_framing` |
| `uart_even_parity` | `uart_parity.native_uart_even_parity` |
| `uart_rolling_capture` | `uart_rolling_capture.rolling_wrap_under_concurrent_reads`, `uart_rolling_capture.full_never_overwrites_and_invalid_release`, `uart_rolling_capture.quiet_reset_and_rearm_new_epoch` |
| `ubx_mon_ver_poll` | `profile.ubx_mon_ver_poll` |
| `w25q_jedec_id` | `profile.w25q_jedec_id` |
| `w25q_status_read` | `profile.w25q_status_read` |
| `ws2812` | `l3.l3_ws2812_tx` |
