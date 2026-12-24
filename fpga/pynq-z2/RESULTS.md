# FPGA results

The v1.1 TRIPWIRE RTL, main at `cfcc3a00`, running on a PYNQ-Z2 at 50 MHz on
2026-12-23. All tests ran inside the FPGA, with no wires and no outside devices.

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

## What a recording is

A chip-level simulation test that passed, saved as every input and output pin on
every clock. The FPGA plays the inputs into the design and compares its outputs.
A match means the hardware behaves like the RTL. It does not show that the
simulated test itself was right, and it is not a test with a real device.

## Limits

- No real devices or real pins were tested.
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
on the board and run `tripwire_bringup.ipynb` and `tripwire_demo.ipynb`. For the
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
