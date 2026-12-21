# Phase 4 protocol matrix audit

The final matrix review combines the baseline and the extended UART/SPI
controller cases with the exact 400 kHz and 1 MHz I2C arbitration profiles
and the SPI flash 781.25 kHz endpoint. The I2C target evidence includes the
[pinned third-party controller](PHASE3_I2C_PEER.md); the
[1-Wire](PHASE3_ONEWIRE_OVERDRIVE.md) and [PS/2](PHASE3_PS2_FRAMING.md) reports
cover their listed waveform and recovery cases. The baseline supplies the
PULSE timing checks and D-197 defines the retained CAN scope. The
[coverage receipt](phase4_coverage_closure.json) binds the final I2C/SPI
checks. The earlier baseline observations below retain their original scope.

The passing full-chip baseline is 55/55 cases, with no failures or skips.
The protocol rows below identify what those tests exercise. This is an evidence
review, not a runtime functional-bin collector or a claim that the entire
VERIFICATION section 6 matrix is complete.

| Matrix row | Passing cases and exercised settings | Remaining listed scope |
|---|---|---|
| UART | `test_l3_uart_tx`: 9600, 115200 and 1 Mbaud 8N1 TX; `test_l3_uart_rx_framing`: 115200/460800 RX, good and bad stop; multicast bridge echoes/captures framing results | Additional 8E1 TX/RX and legacy RX rate endpoint witnesses now pass; see the separate matrix below. Continuous host-drained RX above the documented throughput limit remains unclaimed |
| SPI controller | `test_l3_spi_controller`: mode 0, 8-bit, periods 6/10/50 clocks; full-duplex payload and CS checked against peer and sigrok | Additional modes 0–3 and 8/16-bit firmware now passes; see the separate matrix below |
| I2C controller | `test_l3_i2c_controller`: nominal 400 kHz, 100 kHz and 1 MHz recipes; NACK, repeated START, reads/writes and stretching including longer than one period. Separate write-side loss/recovery passes at PERIOD=500/124 and [measured 1 MHz](PHASE4_I2C_ARBITRATION.md#1-mhz-write-side-arbitration); sampled Standard/Fast timing passes at PERIOD=500/130 | PERIOD=124 remains functional stress evidence. Sampled Fast-mode timing is covered by the separate PERIOD=130 test |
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

## Controller arbitration and remaining matrix obligations

The 1 MHz write-side loss and recovery row now has a separate
[source-bound check](PHASE4_I2C_ARBITRATION.md#1-mhz-write-side-arbitration).
The earlier rows below explain the limits of the original two-rate collector.

`VERIFICATION.md` section 6 lists I2C controller 100k/400k/1M together with
arbitration loss; section 7 requires each listed protocol/speed/error cell.
The maintained loss collector enumerates only PERIOD=500/124 and all eight
loss-bit positions (`test_internal/chip/test_i2c_arbitration.py`,
`test_arbitration_release_and_recovery`). Normal ACK/NACK/stretch cases use the
same two settings (`test_i2c_arbitration_normal.py`); the sampled timing collector
uses PERIOD=500/130 (`test_i2c_standard_timing.py`). The final qualified receipt
contains exactly those settings. The original full controller's PERIOD=50
read/write/repeated-START/stretch case in `test_l3.py::test_l3_i2c_controller`
does not establish arbitration loss at that speed. No approved exception is
inferred from using separate firmware images. A PERIOD label alone also does
not establish the sampled bus rate when routines add clocks.

The SPI target row separately asks for `max SCK`. READ/FAST_READ and dummy,
address/wrap and abort recovery have native/qualified evidence at
250/333/500 kHz. The model-only experiment in
[the SPI memory report](PHASE3_SPI_MEMORY.md) passes half-periods 32–50 and
finds counterexamples at 20/25/30, but explicitly does not establish the exact
maximum or extend the qualified 500 kHz operating domain. Native/qualified
maximum-rate characterization remains to be reconciled with that listed item;
model results cannot fill it.

The additional UART and SPI controller receipts enumerate their tested finite
matrices and required decoder checks. They retain separate TX/RX and finite
high-rate UART burst limits; continuous host-drained 1 Mbaud or simultaneous
full-duplex operation is not inferred. The remaining review must map those
executed cells and the earlier target/1-Wire/PS2/PULSE evidence explicitly to
the listed matrix, preserving each source binding and scope. Expanded CAN is
deferred by approved D-197. The combined coverage gate stays open; neither this
inventory nor passing L5b lemmas waive its rate/error requirements.

### SPI flash rate diagnostic

Using the existing READ/FAST_READ fixture, 32 chip clocks per half-period
(781.25 kHz at 50 MHz) passed at all four tested SRAM rotation offsets on the
model, Icarus, Verilator and the matching official netlist from run 49947863209.
The official netlist replay checked 16 complete transfers and measured a
minimum of 19 chip clocks of data setup across the four offsets. Sigrok
independently decoded MOSI and MISO. The model found a failing phase at every
integer half-period from 1 through 31 clocks. Verilator independently reproduced
a data mismatch at 31 clocks. These results characterize the finite fixture
with its documented CS gaps, payload and address cases.

Reproduce the SPI endpoint with
`make -C test_internal/chip COCOTB_TEST_MODULES=test_spi_flash_rate`
in the project venv. The project functional workflow also runs that test.
Diagnostic captures and logs are under
`build/phase4-arbitration-1mhz/spi-*-diagnostic/`.

### Exact Fast-mode controller arbitration

The previous PERIOD=124 loss collector measured 144-clock ordinary bit
intervals. The edge-linked controller image now also supports a 125-clock
profile with 65-clock lows and 60-clock highs. The new model and Verilator
results pass all eight loss positions and verify the 400 kHz waveform.
The pin check measures the complete in-byte clock pattern including ACK,
release through the winner's STOP, queued retry and correct payload, plus
Fast-mode START hold, STOP setup, low time and retry data setup. Icarus and Verilator each passed 17/17 locally. The qualified official netlist
passed all eight 400 kHz positions, with captures identical to CI and both RTL
simulators. The matching functional CI run passed all 58 jobs.
