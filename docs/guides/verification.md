# Verification

We check how released firmware behaves at TRIPWIRE's pins, then use internal
tests and formal properties to check why it behaves that way. The model and
RTL are separate implementations of the architecture. Protocol peers and
sigrok decoders provide independent checks on selected waveforms.

| Check | What it covers | Where to start |
| --- | --- | --- |
| Model and compiler | Program behavior, encodings and compiler diagnostics | [Development guide](../DEVELOPMENT.md#choose-the-right-check) |
| Top-port simulation | Firmware load over host SPI and UART, SPI and I²C traffic at the chip pins | [test/](../../test/README.md) |
| Internal simulation | Individual blocks, SRAM scheduling, recovery and extended whole-chip traffic | [test_internal/](../../test_internal/README.md) |
| Formal | Stated scheduling, isolation and program-specific properties under documented premises | [Verification plan](../design/VERIFICATION.md), [program proof receipt](../reports/phase4_l5b_combined_ci_1412f52b.json), [formal source map](../../formal/README.md) |
| Coverage and mutation | Which code directions were exercised or explained and which injected faults the tests detected | [Coverage receipt](../reports/phase4_coverage_closure.json), [mutation report](../reports/PHASE5_MUTATION.md) |
| Proofs against the specification | Every lane instruction, the channels, the host link, the pin units and the wiring, for any input, and that the finished gates are the same design as the Verilog | [Claim by claim](../reports/VERIFICATION_CLOSEOUT.md) |
| Planted faults | Would we notice a mistake? 3,500 random changes of the Verilog, 500 of them in the final one | [Report](../reports/PLANTED_FAULTS.md) |
| Hardened ASIC | Top-port tests on the routed netlist and static timing checks on the extracted design | [v1.2 official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52488838736), [v1.1.0 official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934), [v1.0 qualification](../reports/PHASE6_RELEASE_CANDIDATE.md) |

The [protocol limits report](../reports/PROTOCOL_OPERATING_ENVELOPE.md) tests
UART, SPI target and I²C target timing at and beyond the edge.
[Verification of the v1.2 chip, claim by claim](../reports/VERIFICATION_CLOSEOUT.md) has the
numbers, the limits and the commands. The [protocol matrix](protocols.md) records the
behavior and configuration behind each demo. The [evidence index](../reports/README.md)
links to exact inputs and receipts.

## Known faults of version 1.1

Version 1.2 has none that we know of. These are all 21 faults that we know of in v1.1.0. Version 1.2 fixes them, and each
has a test that fails on v1.1.0. Those that a normal program is most likely to
meet come first.

| What goes wrong | When | Does a normal program meet it? | [BUGS.md](../BUGS.md#bugs-in-the-released-chip) |
| --- | --- | --- | --- |
| Old state of the lanes survives and can break the new program | A second program is loaded without a reset | Yes. Pulse `rst_n` before every load | #157 |
| One extra clock (20 ns) between two words of pulses | Pulse output with a time step of one clock | Yes, in the programs for WS2812 and SK6812 lamps. The limits of the lamps allow it | #159 |
| A received word is lost, and the overrun flag is set. The specification lets one word wait | Bit-sync mode (CAN, HDLC, USB), and the word before it is still unread | Only if the reader is too slow. In simulation the host link kept up with HDLC at 500 kbit/s, but not at 1 Mbit/s | #164 |
| An HDLC frame gets no end marker. It and the next arrive as one good frame | The frame has 256 bytes with its checksum, or a multiple of that | Only if such a frame arrives. Avoid these lengths | #158 |
| An HDLC receiver hears nothing | The other side already sends flags without a pause when the chip starts, or when the setting is written | Yes, if such a sender runs first. Start the chip first, or leave the line idle for 8 bits once | #210 |
| An SPI target starts its answer one bit late | The controller breaks off in the last bit of a byte, and the answer arrives in that very clock | No, if the controller finishes its bytes. To be safe, answer only after the end of the transfer is reported | #165 |
| Stray bits count as a short bad frame, or one timing correction is skipped. Error reports count bits from 0, not from 1 | Bit-sync mode, with noise just before a frame, or a damaged frame | Only on a noisy wire, and the checksum rejects the bad frame. No program of ours uses the bit number | #161, #162, #163 |
| All bits of a frame come up to 20 ns later than the specification says, all by the same amount | Bit-sync mode, in a frame that the chip starts itself | Yes, in every such frame. It has no effect on a receiver | #182 |
| A wrong, missing or extra bit | A new word length inside a word, two samples in one clock, stuffed bits with nothing after them, or a forbidden setting of `JAM` | No program of ours does this. The compiler does not warn about it | #160, #166, #172, #173 |
| A `FRAME` command is lost, an abort is not reported, or an armed `JAM` is one bit too long | Bit-sync mode. The command arrives in the very clock (20 ns) in which a frame starts or its last bit is sampled, or IDLE_BITS or SAMPLEOFS is at the edge of what is allowed | No. Our CAN programs send the length again, or 15 bits early, and no program uses such settings | #185, #186, #187, #188 |
| A timed output comes a few clocks early, less than one tick | A pause of more than 32,767 ticks, and then eight or more long `GAP` commands before anything else | No. Our programs send a `LEVEL` or `SYNC` first | #189 |
| Two bursts of clock pulses join, without the pause between them | A lane drives a pin unit over a tap, and the command for the pause comes 20 ns before the end of a burst | No. All our programs use a blocking connection there | #190 |
| The host reads the tag of one token with the data of another | The host's output is connected as a tap | No. All our programs use a blocking connection | #167 |

[Random programs](../reports/RANDOM_LOCKSTEP.md) found eight of them, a review of the Verilog five, running all our
programs on the model and the Verilog together one (#182), and the [proofs of the pin units](../reports/VERIFICATION_CLOSEOUT.md)
six more, #185 to #190. The last one, #210, came out of a review on December 28. The proofs had missed it, because the second
receiver that we wrote for them waits for an idle line too. Only this last one stops a protocol that we tested, HDLC, and there is a way
around it. We first left all of them in, because a new layout takes hours and may fail ([D-214](../DECISIONS.md)). Version 1.2 was then made
in five steps, with a layout for each ([plan and results](../design/V1_2_PLAN.md)).

## Limits

- The gates were simulated with their real delays only for [seven short programs](../reports/GATE_DELAYS.md). Static timing
  covers all paths.
- Most tests change the inputs in step with the chip's clock. With uncertain inputs an I²C device has to change SDA after SCL
  falls, as the chip sees them, and SWD needs 7 clocks per bit instead of 6. [Report](../reports/INPUT_UNCERTAINTY.md)
- v1.1.0 includes the correction for the BITSYNC flag and abort priority
  issue reproduced at `STUFF_N=15`. The directed regression covers both
  bit orders and valid frames after flag or abort handling. The specification of v1.2 allows at most 14 with flags (P27). [Directed regression and scope](../reports/BITSYNC_FLAG_PRIORITY_CURRENT_MAIN.md) ·
  [v1.1.0 qualification](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0)
- The PYNQ-Z2 ran 213 pin replays of version 1.2 and exercised on-FPGA protocol partners. The only real devices so far are an audio chip
  on the same board, a TV, and two laptops, of which one read our monitor's name. All of them ran with version 1.1. There is no silicon to measure.
  [Board results and limits](../../fpga/pynq-z2/RESULTS.md)
