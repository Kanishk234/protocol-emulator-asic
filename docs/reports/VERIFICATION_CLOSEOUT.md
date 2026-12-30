# Verification of the v1.2 chip, claim by claim

One page for the chip on the branch `v1.2-asic`: what we say about it, how we know, what that does not cover, and the command that checks
it again. State of December 29, 2026, for the source of step 5 (`63d29c70`). **The submitted chip is v1.1.0.** Its page is the one on `main`.

Some rows also give results of v1.1.0. They say so. [The plan](../design/V1_2_PLAN.md) lists what is still open before this chip can replace
v1.1.0.

"Proven" means that a solver found no counterexample for any input, for any length of time after a reset, under the
conditions in the third column. "Tested" covers the cases that ran. Every proof here also has planted mistakes that the solver
had to find, and it found all of them. (The last row of the second table is a check of the proofs and has none.) Each proof also checks what the others take from its part.
The lane, the pin units, the host link and the wiring are proven with Bitwuzla, and again with a solver from another group: Z3 for
the lane, Yices for the rest (`scripts/formal_second_solver.sh`, last run on December 29 with this source).

Commands run from the top of the repository, in the project venv, with the OSS CAD suite.

## Is it the chip that we tested?

The gates are those of the layout of step 5 ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845945)). The rows of v1.1.0 are on the page of `main`.

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| The gates that go to the factory are the same design as our Verilog | **Proven** at all 9,443 flip-flops, latches, memory pins and outputs. 13 of 13 changed netlists were refused | Delays, what storage holds at power-on (next row), and the insides of the clock gates and the SRAM | `python scripts/formal_netlist_equivalence.py NETLIST LIBERTY` |
| Whole programs run on these gates, whatever storage holds at power-on | **Tested**: 213 recordings of chip simulations, 204.8 million clocks, all 24 outputs on every clock. Each ran five times: all storage starts at 0, at 1, and three times at random. 212 match every time. The other, `random.clear_89005`, differs in one clock while a program is loaded. That is the simulator, Verilator: in Icarus the same gates match (BUGS #216) | No delays | `STARTS='0 1 2 3 4' scripts/gl_replay.sh NETLIST LIBERTY`. `RECORDINGS` names the folder with the new recordings (`scripts/record_replays.py`, `scripts/random_replays.sh`) |
| The gates work with their real delays | **Tested** with seven short programs, 14 runs. UART, SPI and I²C at the slow, typical and fast corner. [Report](GATE_DELAYS.md) | Setup and hold, which static timing covers. CAN, SWD, JTAG and HDLC ran at fewer corners | `scripts/gl_timing.sh NETLIST SDF_DIR` |
| It runs at 50 MHz | **Calculated**: static timing, no violation at three corners. The slowest path has 1.48 ns to spare at the slow corner, v1.1.0 has 0.57 ns. [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845945), [audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52474547861) | Real silicon | the `gds` workflow |

NETLIST is `tt_um_tripwire.v` from a release or from the files of a `gds` run. LIBERTY is a corner of the IHP standard cells.

## Does each part follow the specification?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| Every lane instruction does what [ISA.md](../design/ISA.md) says, in every program | **Proven** against a second lane written from the document. 34 of 34 planted mistakes found | A mistake in the document, or one that we read the same way twice | `python scripts/formal_lane_reference.py` |
| A channel never loses, repeats or changes a word, a tap never holds up the sender, and lost words are counted | **Proven** for all nine senders and all nine receivers. A receiver that is off is offered nothing. 17 of 17 planted mistakes found | The connections stay as they were set | `python scripts/formal_channel_all.py` |
| A changed input changes an output within 7 clocks (140 ns) | **Proven** for an urgent rule at the top of its lane, with any other rules, routines, second lane and host traffic | Another rule or lane that writes to the same output. A rule further down can wait longer. A change right at a clock edge can be seen one clock later | `python scripts/formal_pin_reaction_busy.py` |
| The host link turns SPI bits into the right words, and all 65,536 addresses do what the table says, the memory and `HOST_OUT` too. The host may have a clock of its own, up to SCK = clk/8 | **Proven**. 22 of 22 planted mistakes found | The delays of pads and wires. At clk/8 they have 20 ns on MISO | `python scripts/formal_host_link.py` |
| The parts are wired as the specification says: what the host writes arrives in the right place, settings stay as written, each unit and lane gets the words of the sender it is connected to, each pad shows its owner | **Proven** on the whole chip, with stand-ins for the lanes, the pin units, the SPI receiver and the memory macro that may do anything. 58 of 58 planted mistakes found | The insides of these four, which have their own proofs. The proof also shows what those proofs take for granted | `python scripts/formal_proof_conditions.py` |
| Around its engines, a pin unit does what the specification says: pins, edges, open drain, LATE, OVERRUN, who sends to whom, and the answer fence of U1 | **Proven** for all three kinds of unit. 35 of 35 planted mistakes found | A mistake in the document, or one that we read the same way twice. #210 was one | `python scripts/formal_pin_unit_reference.py` |
| Lanes and host take turns at the memory, a pin has one owner, open-drain pins are never driven high | **Proven** | — | [Formal guide](../../formal/README.md), `python scripts/formal_controls.py` |
| The receiver of a pin unit does what [ARCHITECTURE.md](../design/ARCHITECTURE.md) says: events, sample times, words, overrun | **Proven** for both kinds of unit, against a second receiver written from the document. 34 of 34 planted mistakes found | A mistake in the document, or one that we read the same way twice. #210 was one | `python scripts/formal_pin_rx_reference.py` |
| So does the sender of an SPI or I²C target: bits, word lengths, preload, return to idle, open drain | **Proven** for both kinds of unit, 24 of 24 planted mistakes found | A mistake in the document, or one that we read the same way twice. #210 was one | `python scripts/formal_pin_linked_tx_reference.py` |
| So does the bit-sync mode of U0 (CAN, USB, HDLC): bit clock, frames, stuff bits, CRC, readback, JAM, SE0 | **Proven** in three parts, with any allowed settings and any CRC up to 16 bits. 52, 49 and 19 planted mistakes, all found | A mistake in the document, or one that we read the same way twice. #210 was one | `python scripts/formal_bitsync_rx_reference.py`, `..._tx_reference.py`, `..._clock_reference.py` |
| So does the sender with timed commands: levels, UART shifts, clocks for SPI and I²C, pulses, carrier, late reports. In SPI and I²C targets too: when each command is taken and acts | **Proven** for both kinds of unit, 48 of 48 planted mistakes found | A mistake in the document, or one that we read the same way twice. #210 was one | `python scripts/formal_pin_timed_tx_reference.py` |
| Whatever the chip holds when the power comes on, two clocks of reset and a load give the same chip. The pads are quiet until the load gives them to a unit | **Proven** on the whole chip, with stand-ins for the memory and the two stores that have no reset: two chips with any two contents do the same at all pads, at the memory and for the host, for any program and any length of time. The load writes all that has no reset, checked for all 137 programs. | How the supply comes up. This is a proof about the Verilog | `python scripts/formal_clear.py` |
| After a clear without a reset, nothing of the old program is left (not in v1.1.0, [H2a](../design/ARCHITECTURE.md)) | **Proven** on the whole chip, with stand-ins for the host link, the memory and the settings: two chips with any two pasts do the same from RUN on, at all pads and at the memory, for any program. The order of the host's writes is checked for all 137 programs | Memory that a program reads although nobody wrote it. A host can still read the last words of the channels | `python scripts/formal_clear.py` |
| The proofs of the blocks look at every output of every block, and nothing is assumed that nobody checks | **Shown** by a solver for all 99 outputs, and with a list of all 45 assumptions | The clock in which a setting of an active unit is written | `python scripts/formal_proof_coverage.py` |

These proofs have no exceptions on this branch. v1.1.0 has 21 known faults, and 19 of them are in the pin units.
In all, 19 of the 21 are planted mistakes now: the proof puts the fault back, and the solver has to find it. #158 and #189 show only
after thousands of clocks, so they have tests instead. #185 to #190 were found by writing these proofs.

**What the proofs missed.** They did not show #210, an HDLC receiver that hears nothing until the line was idle once, because the second
receiver, which we wrote for the proof, waited for an idle line as well. A reviewer found it with the shipped `hdlc.trw`. Another
reviewer planted 76 new mistakes, and 14 of them got past the proofs. All 14 are found now, and the counts above include them.

The proofs of the pin units ask three things of a program: PERIOD is at least one clock, two for clock bursts, and a bit in
bit-sync mode is sampled at least one clock after it starts and before it ends. All 137 programs keep to that, and none sends commands to a pin
unit over a tap (`tools/tripc/tests/test_proof_conditions.py`).

## Do model and chip agree?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| They agree on random programs | **Tested**: 1,200 programs on this source, with random rules, routines, wiring and traffic, 2.9 million clocks. A third of them are loaded without a reset, after a clear. Every register, channel and pad is compared after every clock. Two differed at first: a mistake in the model and one in the test, none in the chip. Before that, 4,360 on earlier steps and 1,930 on v1.1.0. [Report](RANDOM_LOCKSTEP.md) | Mistakes that model and chip share | see the report |
| They agree on our own programs | **Tested**: the tests of 106 of the 137 programs run on both at once, 137.2 million clocks. Pads are compared after every clock, registers and channels after every sixteenth ([CI run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52475193020)) | The SPI link, which this run leaves out. The tests of the other 31 are slow or do not fit this way of running | `scripts/programs_on_rtl.sh` |

## Would the tests notice a mistake?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| Yes: a changed wire anywhere in our Verilog gets noticed, if the change can do anything | **Tested** with 2,000 faults that a computer drew from 388,421 possible ones. The random programs caught 1,290, the chip tests 53 more and the proofs the other 480. 177 have no effect. A second draw of 500, with nothing changed, gave 450 of 450. Both are from v1.1.0. A third draw of 500 on this branch (step 4 before D-221) gave 451 of 451, and a fourth on the last source (step 5) 442 of 442. [Report](PLANTED_FAULTS.md) | More than one wire at a time, and mistakes in the specification. The proofs were improved with some of the first 2,000 | `scripts/planted_faults.py`, then `scripts/faults_against_proofs.py` |

## Does it speak the protocols?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| UART, SPI and I²C, controller and target | **Tested** on the Verilog and the FPGA, and on the gates, against separate test devices, sigrok's decoders, and an I²C controller by another author. [Matrix](../guides/protocols.md) | Most of the devices are simulated or in the same FPGA | `make -C test` |
| Protocols that we did not choose | **Tested**: public randomness picked 16 for v1.1.0. On this chip, too, 13 pass, 1 is partial, 2 do not fit. Of the next five on the lists 4 pass. [Rules and results](RANDOM_DRAW.md) | One role each, in simulation. We wrote the test devices | `make -C test_internal/chip SIM=verilator COCOTB_TEST_MODULES=test_random_draw` |
| A receiver works when the chip starts in the middle of traffic | **Tested** for 15 protocols, on the model and on the Verilog: UART, SPI, I²C, CAN, HDLC, USB, Ethernet, PS/2, DMX, Modbus, NMEA 0183, SBUS, SLIP, COBS and servo pulses. On v1.1.0 HDLC fails, which is #210. It also showed a mistake in `ps2_host.trw` (#219) | Other protocols, and other roles: SPI and I²C are targets here, USB is a device | `scripts/programs_on_rtl.sh tools/kernels/tests -k "start_in_traffic or ps2"` |
| After a message that is cut off or disturbed, the next one works. A broken CAN, HDLC or Ethernet frame was never reported as good | **Tested** for CAN, HDLC and SPI at every bit, and at many places for USB, UART and Ethernet, on the model and on the Verilog. I²C and PS/2 have their own tests. One mistake in `can.trw` was found on the way (#217) | One disturbance per message | `scripts/programs_on_rtl.sh tools/kernels/tests/test_cut_anywhere.py` |
| They work when the inputs do not keep to the chip's clock | **Tested** with every input change up to a clock late at random. 276 test cases ran: 252 pass as they are, 18 count one clock more or less, and 6 show a limit. SWD works up to 7.1 MHz and eSPI up to 10 MHz then. [Report](INPUT_UNCERTAINTY.md) | Analog effects. Ethernet, which passes with 5 ns of jitter but not with a clock, and tests that compare two runs clock by clock | `scripts/input_jitter.sh` |
| It works as hardware | **Tested** on a PYNQ-Z2 at 50 MHz: 213 recordings, 300 rounds of programs loaded one over the other without a reset, and one hour of mixed traffic, 0 failures. With v1.1.0 also an audio chip, a TV, and one laptop out of two. [Results](../../fpga/pynq-z2/RESULTS.md) | The finished chip, long cables, most real devices | [Board guide](../../fpga/pynq-z2/README.md) |

## What is still open

- There is no silicon. Nothing here says how the finished chip behaves.
- v1.1.0 has [21 known faults](../guides/verification.md#known-faults-of-version-11). One of them stops a protocol: an HDLC receiver
  hears nothing if the other side already sends flags when the chip starts (#210). The others stop none that we tested. This branch fixes
  all of them.
- A mistake in the specification itself would be in the model, the Verilog and the proofs alike. Only the outside judges can
  find that: sigrok, recordings of real devices, other people's controllers, and the board.
