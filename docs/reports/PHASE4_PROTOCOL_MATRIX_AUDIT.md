# Phase 4 protocol matrix audit

The passing full-chip baseline is 55/55 cases, with no failures or skips.
The protocol rows below identify what those tests exercise. This is an evidence
review, not a runtime functional-bin collector or a claim that the entire
VERIFICATION section 6 matrix is complete.

| Matrix row | Passing cases and exercised settings | Remaining listed scope |
|---|---|---|
| UART | `test_l3_uart_tx`: 9600, 115200 and 1 Mbaud 8N1 TX; `test_l3_uart_rx_framing`: 115200/460800 RX, good and bad stop; multicast bridge echoes/captures framing results | Additional 8E1 TX/RX and legacy RX rate endpoint witnesses now pass; see the separate matrix below. Continuous host-drained RX above the documented throughput limit remains unclaimed |
| SPI controller | `test_l3_spi_controller`: mode 0, 8-bit, periods 6/10/50 clocks; full-duplex payload and CS checked against peer and sigrok | Additional modes 0–3 and 8/16-bit firmware now passes; see the separate matrix below |
| I2C controller | `test_l3_i2c_controller`: approximately 400 kHz, 100 kHz and 1 MHz; NACK, repeated START, reads/writes and stretching including longer than one period | Arbitration-loss handling and its firmware/test |
| I2C memory target | `test_i2c_memory_eeprom`, recovery/guard cases and ACK edge-budget checks: three clock profiles including asymmetric 1 MHz; address/pointer/page/wrap, reads/writes, NACK and recovery; independent controller and sigrok evidence retained | Unbounded program-specific L5b composition remains separate from these finite tests |
| SPI flash target | `test_spi_memory_reads`: READ/FAST_READ, dummy/address/wrap at half-periods 50/75/100; `test_spi_memory_abort_recovery`: command aborts at eleven bit positions followed by a clean transaction | These are tested speeds, not a universal maximum-rate proof; the L5b sample-validity composition is separate |
| 1-Wire | Standard Read ROM plus overdrive entry/read/exit, missing entry, absent device and four presence timing corners | No additional ROM commands or devices are implied |
| PS/2 | Device-to-host and host-to-device cases; all eight start/parity/stop fault combinations followed by recovery frames in the framing case | No arbitrary lost/extra clock recovery claim |
| PULSE | WS2812 packed frames and timing checks; DShot 150/300/600/1200 with lane-computed checksum; servo PWM examples | No analog output characterization |
| CAN stretch | Existing 125 kbit/s standard frame/ACK and CRC-valid self-monitoring case retained | Expanded CAN is explicitly deferred by D-197; no OpenCores/two-node arbitration completion claim |

The additional firmware matrix is recorded separately in
[the SPI/UART report](PHASE4_FIRMWARE_MATRIX.md). SPI modes 0–3 with 8/16-bit
words, UART 8E1 TX/RX at four baud settings, the actual default images and
legacy 8N1 RX endpoint bursts pass both RTL simulators and the qualified
netlist. These additions do not alter the original 55-case baseline inventory.

A separate [write-side arbitration prototype](PHASE4_I2C_ARBITRATION.md) now
passes model, both RTL simulators and the exact qualified official netlist.
The expanded finite matrix includes normal traffic, NACK, stretching and sampled
Standard/Fast timing. Review against the wider controller matrix remains open. D-048's proposed
scope change is not treated as an approved removal of that requirement. The
wider functional matrix and combined coverage gate remain open. New UART 8E1
simulation results do not extend the default 8N1 formal theorem. No RTL change
is inferred by these firmware/test gaps.

The exact passing baseline inventory, XML/log hashes and historical software
bindings are in [the matrix receipt](phase4_protocol_matrix_audit.json) and
[the source-line coverage receipt](phase4_chip_coverage.json). Rows can contain
loops over several speeds inside one testcase; their listed settings come from
review of the source assertions. This is distinct from instrumented runtime-bin
hits. Existing native model/oracle and decoder limitations remain in CLAIMS and
the Phase 3 reports.
