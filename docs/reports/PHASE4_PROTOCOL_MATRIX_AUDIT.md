# Phase 4 protocol matrix audit

The passing full-chip baseline is 55/55 cases, with no failures or skips.
The protocol rows below identify what those tests exercise. This is an evidence
review, not a runtime functional-bin collector or a claim that the entire
VERIFICATION section 6 matrix is complete.

| Matrix row | Passing cases and exercised settings | Remaining listed scope |
|---|---|---|
| UART | `test_l3_uart_tx`: 9600, 115200 and 1 Mbaud 8N1 TX; `test_l3_uart_rx_framing`: 115200/460800 RX, good and bad stop; multicast bridge echoes/captures framing results | Additional 8E1 TX/RX and legacy RX rate endpoint witnesses now pass; see the separate matrix below. Continuous host-drained RX above the documented throughput limit remains unclaimed |
| SPI controller | `test_l3_spi_controller`: mode 0, 8-bit, periods 6/10/50 clocks; full-duplex payload and CS checked against peer and sigrok | Additional modes 0–3 and 8/16-bit firmware now passes; see the separate matrix below |
| I2C controller | `test_l3_i2c_controller`: nominal 400 kHz, 100 kHz and 1 MHz recipes; NACK, repeated START, reads/writes and stretching including longer than one period. Separate write-side loss/recovery passes at PERIOD=500/124; sampled Standard/Fast timing passes at PERIOD=500/130 | No accepted 1 MHz arbitration case. The explicit PERIOD=124 baseline is functional stress evidence, not Fast-mode timing compliance; rate/error cross-coverage still needs review |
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

## Exact remaining matrix obligations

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

## PERIOD50 arbitration negative probe

A source-bound [negative probe](phase4_i2c_arbitration_period50_probe.json)
invokes the unchanged independent model arbitration/recovery oracle atPERIOD50
for all eight loss positions. All eight fail: bit0 reaches the retry-data
assertion without receiving5A; bits1–7 do not report the required ERR1 at the
loss assertion. Raw tracebacks remain ignored in build/arbitration-period50-probe.log.
This does not establish actual1MHz SCL operation or an RTL defect. It confirms
that changing the parameter is insufficient to close the existing rate/error
gap. Firmware timing and peer interaction require diagnosis, followed by model,
both RTL simulators and matching qualified-netlist validation. The accepted
PERIOD500/124 settings and their oracles are unchanged; no requirement is waived.

The [new source-bound trace](phase4_arbitration_wait_diagnostic.json) localizes
the loss-bit1 stall: raw SCL rises at149, then U1 arms WAIT_RISE at160 when
its previous synchronized SCL is already high. It remains waiting with just
one falling edge through the1600-clock diagnostic horizon. The accepted124
control arms170 before rise171 and reports ERR1 after the second fall.
Original all-eight-bit failure evidence remains separate and unchanged.

The compiled `bit` routine contains26 instructions; ISA routine service is one
instruction per four clocks before any stalls. This routine-per-bit structure
cannot sustain a50-clock bit period. Closing1MHz arbitration needs a faster
firmware path with actual measured bus timing, loss/release/recovery oracles,
both RTL simulators and matching qualified replay. No RTL defect or physical
change is established by this unsupported firmware parameter trial.

## Candidate protocol job review

Ten completed jobs of [49139185949](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/49139185949)
at `3b13f17e` had matching Icarus and Verilator case inventories and emitted
JSON. Each simulator passed 17 SPI mode, nine UART parity, three UART rate,
four default firmware and 35 I2C cases. The model jobs repeated the same 58
cases in both simulator groups. XML contained no failures, errors or skips.
The [partial receipt](phase4_protocol_jobs_49139185949.json) binds 164 distinct
recorded inputs and the raw artifact hashes. The SPI controller covered modes
0–3 with both word sizes. I2C loss covered bits 0–7 at PERIOD 124 and 500.
The 1 MHz loss and SPI target maximum-rate questions remain open.

## Arbitration scheduling probe

A [scratch model experiment](phase4_arbitration_52_probe.json) replaced
each occurrence of `LEVEL1 | PERIOD // 2` with `LEVEL1 | 52` in a copy of the
arbitration image while keeping PERIOD=50. All eight existing loss and retry
oracles passed. Counting cycles between consecutive falling SCL edges before
loss gave 116 clocks in all 28 intervals, about 431 kHz at 50 MHz. Loss at
bit zero provides no complete pre-loss interval. The 1 MHz cell stays open.

### Fast write-side loss experiment

The separate [50-clock fixture](../../test_internal/chip/fixtures/i2c_fast_loss.trw)
uses linked one-bit transmit and receive with a falling-edge shift and rising-edge
echo. A scheduled low after ACK prevents a 44-clock retry interval observed
during development. The shipped image is unchanged. From the project venv run

```sh
dest=$(mktemp -d)
python scripts/ci/phase4_fast_loss.py "$dest"
python -m pytest -qs "$dest/test_internal/chip/test_i2c_arbitration_model.py"
```

All eight model cases passed on 7c75db9e with the fixture overlay. All 28
complete pre-loss intervals and both seven-interval retry data groups per
case measured 50 clocks. Loss on bit zero provides no full interval. The
other four retry intervals measured 58, 50, 60 and 56 clocks in order.
Unit flags remained clear at the final check. Native results follow below. Qualified replay remains open. This excludes stretching and general clock synchronization.

### SPI flash target at 781.25 kHz

[Run 49174635547](phase4_spi_rate_49174635547.json) passed Icarus and
Verilator on 7c75db9e at 32 clocks per half-period. Each of four delays
exercised READ and FAST_READ from 0xFE for four bytes each. The observed
setup lower bounds were 19, 20, 21 and 22 clocks on both simulators.
This finite RTL result leaves the exact maximum and gate replay open.

### December 16 RTL review

[Results and hashes](phase4_dec16_checks.json) cover both simulators.
Run 49175830543 passed all eight loss positions and the matrix check on
each simulator. Each measured 28 pre-loss periods of 50 clocks and two
seven-period groups at 50 clocks on every retry. The remaining intervals
were 58, 976–979, 58–59 and 457–458 clocks. This demonstrates 1 MHz within
data bytes on the experimental fixture. It does not demonstrate sustained
1 MHz throughput or qualified netlist operation.

Run 49175968963 passed the short and long SPI reads on both simulators.
Each long case transferred 384 data bits in four reads. Setup lower bounds
were 19–22 clocks across four delays. Exact maximum SCK remains open.
