# Verification of v1.1.0, claim by claim

One page for the submitted chip: what we say about it, how we know, what that does not cover, and the command that checks it
again. State of December 26, 2026. The chip did not change for any of this.

"Proven" means that a solver found no counterexample for any input, for any length of time after a reset, under the
conditions in the third column. "Tested" covers the cases that ran. Every proof here also has planted mistakes that the solver
had to find, and it found all of them. Each proof also checks what the others take from its part.
The lane, the pin units, the host link and the wiring are proven with Bitwuzla, and again with a solver from another group: Z3 for
the lane, Yices for the rest (`scripts/formal_second_solver.sh`).

Commands run from the top of the repository, in the project venv, with the OSS CAD suite.

## Is it the chip that we tested?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| The gates that go to the factory are the same design as our Verilog | **Proven** at all 9,453 flip-flops, latches, memory pins and outputs. 13 of 13 changed netlists were refused | Delays, what storage holds at power-on (next row), and the insides of the clock gates and the SRAM | `python scripts/formal_netlist_equivalence.py NETLIST LIBERTY` |
| Whole programs run on these gates, whatever storage holds at power-on | **Tested**: the 146 recordings of chip tests, 50.9 million clocks, all 24 outputs on every clock. Each ran five times: all storage starts at 0, at 1, and three times at random. 50 protocol cases before that | No delays | `STARTS='0 1 2 3 4' scripts/gl_replay.sh NETLIST LIBERTY` |
| The gates work with their real delays | **Tested** with six short programs. UART, SPI and I²C at the slow, typical and fast corner. [Report](GATE_DELAYS.md) | Setup and hold, which static timing covers. CAN, SWD and JTAG ran at fewer corners | `scripts/gl_timing.sh NETLIST SDF_DIR` |
| It runs at 50 MHz | **Calculated**: static timing, no violation at three corners. [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934) | Real silicon | the `gds` workflow |

NETLIST is `tt_um_tripwire.v` from the v1.1.0 release. LIBERTY is a corner of the IHP standard cells.

## Does each part follow the specification?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| Every lane instruction does what [ISA.md](../design/ISA.md) says, in every program | **Proven** against a second lane written from the document. 34 of 34 planted mistakes found | A mistake in the document, or one that we read the same way twice | `python scripts/formal_lane_reference.py` |
| A channel never loses, repeats or changes a word, a tap never holds up the sender, and lost words are counted | **Proven** for all nine senders and all nine receivers. A receiver that is off is offered nothing. 17 of 17 planted mistakes found | The connections stay as they were set | `python scripts/formal_channel_all.py` |
| A changed input changes an output within 7 clocks (140 ns) | **Proven** for an urgent rule at the top of its lane, with any other rules, routines, second lane and host traffic | Another rule or lane that writes to the same output. A rule further down can wait longer. A change right at a clock edge can be seen one clock later | `python scripts/formal_pin_reaction_busy.py` |
| The host link turns SPI bits into the right words, and all 65,536 addresses do what the table says, the memory and `HOST_OUT` too. The host may have a clock of its own, up to SCK = clk/8 | **Proven**. 22 of 22 planted mistakes found | The delays of pads and wires. At clk/8 they have 20 ns on MISO | `python scripts/formal_host_link.py` |
| The parts are wired as the specification says: what the host writes arrives in the right place, settings stay as written, each unit and lane gets the words of the sender it is connected to, each pad shows its owner | **Proven** on the whole chip, with stand-ins for the lanes, the pin units, the SPI receiver and the memory macro that may do anything. 47 of 47 planted mistakes found | The insides of these four, which have their own proofs. The proof also shows what those proofs take for granted | `python scripts/formal_proof_conditions.py` |
| Around its engines, a pin unit does what the specification says: pins, edges, open drain, LATE, OVERRUN, who sends to whom, and the answer fence of U1 | **Proven** for all three kinds of unit. 33 of 33 planted mistakes found | — | `python scripts/formal_pin_unit_reference.py` |
| Lanes and host take turns at the memory, a pin has one owner, open-drain pins are never driven high | **Proven** | — | [Formal guide](../../formal/README.md), `python scripts/formal_controls.py` |
| The receiver of a pin unit does what [ARCHITECTURE.md](../design/ARCHITECTURE.md) says: events, sample times, words, overrun | **Proven** for both kinds of unit, against a second receiver written from the document. 34 of 34 planted mistakes found | — | `python scripts/formal_pin_rx_reference.py` |
| So does the sender of an SPI or I²C target: bits, word lengths, preload, return to idle, open drain | **Proven** for both kinds of unit, 24 of 24 planted mistakes found | — | `python scripts/formal_pin_linked_tx_reference.py` |
| So does the bit-sync mode of U0 (CAN, USB, HDLC): bit clock, frames, stuff bits, CRC, readback, JAM, SE0 | **Proven** in three parts, with any allowed settings and any CRC up to 16 bits. 48, 48 and 19 planted mistakes, all found | — | `python scripts/formal_bitsync_rx_reference.py`, `..._tx_reference.py`, `..._clock_reference.py` |
| So does the sender with timed commands: levels, UART shifts, clocks for SPI and I²C, pulses, carrier, late reports. In SPI and I²C targets too: when each command is taken and acts | **Proven** for both kinds of unit, 48 of 48 planted mistakes found | — | `python scripts/formal_pin_timed_tx_reference.py` |
| Whatever the chip holds when the power comes on, two clocks of reset and a load give the same chip. The pads are quiet until the load gives them to a unit | **Proven** on the whole chip, with stand-ins for the memory and the two stores that have no reset: two chips with any two contents do the same at all pads, at the memory and for the host, for any program and any length of time. The load writes all that has no reset, checked for all 136 programs. It is a proof about the Verilog: it does not cover how the supply comes up |
| After a clear without a reset, nothing of the old program is left (not in v1.1.0, [H2a](../design/ARCHITECTURE.md)) | **Proven** on the whole chip, with stand-ins for the host link, the memory and the settings: two chips with any two pasts do the same from RUN on, at all pads and at the memory, for any program. The order of the host's writes is checked for all 136 programs | Memory that a program reads although nobody wrote it. A host can still read the last words of the channels | `python scripts/formal_clear.py` |
| The proofs of the blocks look at every output of every block, and nothing is assumed that nobody checks | **Shown** by a solver for all 99 outputs, and with a list of all 43 assumptions | The clock in which a setting of an active unit is written | `python scripts/formal_proof_coverage.py` |

These proofs have no exceptions on this branch. v1.1.0 has 20 known faults, and 18 of them are in the pin units.
Of these, 16 are planted mistakes now: the proof puts the fault back, and the solver has to find it. #158 and #189 show only
after thousands of clocks, so they have tests instead. #185 to #190 were found by writing these proofs.

The proofs of the pin units ask three things of a program: PERIOD is at least one clock, two for clock bursts, and a bit in
bit-sync mode is sampled at least one clock after it starts. All 136 programs keep to that, and none sends commands to a pin
unit over a tap (`tools/tripc/tests/test_proof_conditions.py`).

## Do model and chip agree?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| They agree on random programs | **Tested**: 1,930 programs with random rules, routines, wiring and traffic, 4.7 million clocks. Every register, channel and pad is compared after every clock, in the last 880 also what the host reads. [Report](RANDOM_LOCKSTEP.md) | — | see the report |
| They agree on our own programs | **Tested**: the tests of 110 programs run on both at once, 121.8 million clocks. The other 23 programs have tests on the Verilog chip. This run found two mistakes in the model (BUGS #181, #183) and one small fault of the chip (#182) | The SPI link, which this run leaves out | `scripts/programs_on_rtl.sh` |

## Would the tests notice a mistake?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| Yes: a changed wire anywhere in our Verilog gets noticed, if the change can do anything | **Tested** with 2,000 faults that a computer drew from 388,421 possible ones. The random programs caught 1,290, the chip tests 53 more and the proofs the other 480. 177 have no effect. A second draw of 500, with nothing changed, gave 450 of 450. [Report](PLANTED_FAULTS.md) | More than one wire at a time, and mistakes in the specification. The proofs were improved with some of the first 2,000 | `scripts/planted_faults.py`, then `scripts/faults_against_proofs.py` |

## Does it speak the protocols?

| Claim | How we know | What it does not cover | Check it |
| --- | --- | --- | --- |
| UART, SPI and I²C, controller and target | **Tested** on the Verilog, the gates and the FPGA, against separate test devices, sigrok's decoders, and an I²C controller by another author. [Matrix](../guides/protocols.md) | Most of the devices are simulated or in the same FPGA | `make -C test` |
| Protocols that we did not choose | **Tested**: public randomness picked 16 for the finished chip, 13 pass, 1 is partial, 2 do not fit. Of the next five on the lists 4 pass. [Rules and results](RANDOM_DRAW.md) | One role each, in simulation. We wrote the test devices | `make -C test_internal/chip SIM=verilator COCOTB_TEST_MODULES=test_random_draw` |
| They work when the inputs do not keep to the chip's clock | **Tested** with every input change up to a clock late at random: 233 of 256 chip test cases pass as they are, 17 count one clock more or less, and 6 show a limit. SWD works up to 7.1 MHz and eSPI up to 10 MHz then. [Report](INPUT_UNCERTAINTY.md) | Analog effects | `scripts/input_jitter.sh` |
| It works as hardware | **Tested** on a PYNQ-Z2 at 50 MHz: 146 recordings, one hour of mixed traffic without a failure, an audio chip, and one laptop out of two. [Results](../../fpga/pynq-z2/RESULTS.md) | The finished chip, long cables, most real devices | [Board guide](../../fpga/pynq-z2/README.md) |

## What is still open

- There is no silicon. Nothing here says how the finished chip behaves.
- v1.1.0 has [20 known faults](../guides/verification.md#known-faults-of-the-chip). None stops a protocol that we tested, and
  this branch fixes all of them.
- A mistake in the specification itself would be in the model, the Verilog and the proofs alike. Only the outside judges can
  find that: sigrok, recordings of real devices, other people's controllers, and the board.
