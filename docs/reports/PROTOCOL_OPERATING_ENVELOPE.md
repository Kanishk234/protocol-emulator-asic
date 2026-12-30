# Issue #12: sampled protocol operating-envelope witnesses (v1)

> **On v1.2** the tests use version 2 of the matrix (`protocol_envelope_matrix_v2.json`). The I2C target is on U1, which has the
> answer fence (P46), and the UART receiver is on U0. The chip's own build must pass a late STOP. A build without the fence is the
> control, and it must still lose the next message. The results below are from version 1 on v1.1.0.

**Status:** all planned runs passed on Linux, in both RTL simulators ([CI run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51873764029)).
The results are below. They hold for the points that were tested, and are no general limits. This is not an electrical, FPGA, gate-level,
CDC, STA, or sustained throughput characterization. No production RTL, firmware,
ISA, host transport, or defaults are changed.

## Reproducibility and boundary

- Source baseline: main commit `c2a8d87c264cfcd5403d1f36ac784d6d35efb132`,
  tree `81cbd21167310863841a1b15fbd2eddbef13a2f7`. The prior fully green baseline
  was `80651da05d15285a573cb6e3f467ad0583177dc0`; the new baseline adds other
  work without changing chip RTL. The new suite does not replace stock CI checks.
- `test_internal/chip/protocol_envelope_matrix_v1.json` freezes all named cases,
  parameters, expected strict/negative/exploratory roles, seed 4194304 and
  selectors. The Python fixtures contain exact expected token and transaction
  ledgers; the manifest records the roster, not an inferred safe limit.
- Core 50 MHz (20 ns). UART phase is an initial whole-clock offset; SPI setup is
  in integer clocks; I2C uses legal sampled digital low/high widths. No analog
  jitter, simultaneous arbitrary transitions, or asynchronous margin is claimed.
- Model service is explicitly different from the host SPI service on native RTL.
  Model P2/P6 behavior is not fabricated. Native default (-1,-1), P6-only
  (-1,0), and split (1,0) elaborations use isolated build directories; existing
  directed selector controls validate the actual parameter effect.
- Unit CI runs a model receipt job, six independently scheduled native jobs
  (Icarus and pinned OSS CAD Suite Verilator, three configurations each), and
  a differential job. Raw logs, XML, versions and commit SHA are artifacts.
  Every expected receipt must be present once; skipped/failed XML is rejected.
  Exact ordered outcome comparisons normalize only SPI event timestamp origins.
  Model/native semantic differences are explicitly recorded for reviewer
  resolution; native/native semantic disagreement fails the comparison.

## Linux results
From the `unit` workflow on `main` ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51873764029)):

| Run | Tests | Result rows |
| --- | --- | --- |
| Software model | 92 of 92 passed | 77 |
| RTL, default settings, Icarus and Verilator | 38 of 38 passed in each | 45 each |
| RTL, `p6` settings, Icarus and Verilator | 2 of 2 passed in each | 4 each |
| RTL, `split` settings, Icarus and Verilator | 6 of 6 passed in each | 4 each |

The two simulators agreed on all 53 rows, and the model did not differ from them. A passed test can also be one that
expects a failure, such as a UART sender that is too fast. The v1.1.0 chip has the default settings.

## Local model evidence (same reconstructed main tree)

All **92 test items passed** (including oracle mutations/invalid-peer controls);
77 distinct row receipts. A test that successfully records an exploratory
protocol failure is not a successful operating-envelope point.

| Lane | Finite result | Negative/observational findings |
| --- | --- | --- |
| UART RX 8N1 | 12/18 exact in each model cadence 1 and 2; all 18 recover | CPB 48--52 exact for the two offsets (within the frozen grid, approximately 961,538--1,041,667 offered baud). CPB 47/53 and wider controls 45/55 fail; faster mismatch can be silent DATA corruption despite zero sticky flags. Nominal malformed-stop cases correctly produce ERR. |
| SPI mode 0 target | 11/13 exact in each model cadence; all 13 recover | 2-clock CS lead fails MISO; 3/4-clock leads pass the slow anchors. Rise-edge update 2/6, 6/2, 3/3 low/high combinations pass the finite one-byte workload; fall-edge 2-low/6-high fails, 6/2 and 4/4 pass. Aborts at 1, 4, 7 sampled bits preserve CS ledger and recovery. |
| I2C target recovery | 9 exact positives, one known negative | Legacy late partial address at Fm+ (50/13 clocks) reproduces stale SDA and verify-address NACK. Guarded and adjacent legal 51/52-clock cases pass the finite model ledger, subsequent wrong-address NACK and clean transfer. P6 is RTL-only. |
| Mixed UART + I2C | Four default positives; 16 UART offers delivered exactly, I2C ledger exact | Deliberate model-only bounded service pause offers 5, accepts/delivers 3, explicitly rejects 2, then recovers; I2C unaffected. Not a native overload measurement. |

UART payload 55/96/00/FF, four idle bits between frames, two known-good recovery
bytes with no reset. SPI offers one byte at a time with prequeued response and
1024-clock CS hold/gap; it does not establish sustained service. I2C checks
exact sampled target ACK/read, resolved START/STOP, open-drain ownership and
sampled ACK setup; controller-transmitted bytes/ACKs are predeclared stimulus,
not an independent electrical bus decoder. Mixed uses U0 EEPROM and raw U1
8N1 direct HOST_OUT, four bytes spaced 1400 clocks, 50/13 or 125/60 SCL clocks,
offset 0/1/17. Model FIFO depth one, drain every 224 clocks, admission-to-delivery
22--207 clocks in positive cases. Host SPI polls are a separate native premise.


## Local native default evidence

The Windows-hosted Verilator 5.049 full-chip behavioral build executed the
unmodified RTL, default selectors -1/-1, seed 4194304: **38/38 cocotb tests passed,
0 skipped, 45 distinct row receipts**. The two directed selector controls also
passed. The source/macro/testbench digest matches the exact reconstructed main
tree (`774c8e4172f8ea7831f754084c0ecc025c36010e15ec74291e95b9e2720ec12b`).
UART 12/18 exact with recovery 18/18; SPI 11/13 exact with recovery 13/13;
I2C 9 exact and one known-negative reproduced; mixed all four exact.
Comparison against both applicable model cadences produced zero semantic
differences, excluding intentional model-only overload and timestamp/service
differences. Native mixed admission-to-delivery 307--666 clocks (6.14--13.32 us)
under stock HOST_OUT SPI polling; max poll transaction 529 clocks. The modeled
direct FIFO service was 22--207 clocks. These are sampled discrete bounds
for the finite fixture, not host throughput or hardware guarantees.
The Linux results above came later.
## Environment and qualification gates

The earlier Windows full Python baseline was 1,489 pass / 22 fail: five missing
pinned real captures and 17 sigrok decoder/annotation failures (old Windows
sigrok). This is not locally green and is not evidence of a new RTL defect.
Windows Icarus full chip elaboration crashed before simulation (0xc0000005).
Use stock hosted Ubuntu CI; do not relax tests, omit the negative controls,
or substitute model evidence for native results.

Qualification requires all six native configurations, exact row receipts, all
strict anchors and selector controls, preserved exploratory failures, and review
of the differential ledger. No maximum or general support claim follows from a
finite passing row. More extensive randomized coverage, simultaneous three
protocols, physical timing, or sustained-throughput limits require separate work.
