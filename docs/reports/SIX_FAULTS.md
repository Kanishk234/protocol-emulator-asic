# Six faults that got past one test each

On December 26 we planted [25 hand-picked faults](https://github.com/Kanishk234/protocol-emulator-asic/blob/d43e328f9100359fd230dc3b3715c3a3fbfbc2ba/test_internal/phase1/lane_c_mutation.py)
in v1.1.0 and ran each one against a single chosen test. Six got through: M03, M06, M07, M10, M16 and M21. On December 27 we
ran the same six edits against the tests and proofs of `main` at `d9b7f128`. The chip did not change.

**The proofs catch all six.** The random programs of the CI also catch three of them. So these six are gaps of the chosen
tests, not of the project's verification, and we added no tests.

| Fault | Change | Proof that catches it | Simulation | Can a user see it? |
|---|---|---|---|---|
| M03 | Time starts at 1 after a reset | `formal_proof_conditions.py`, also `formal_sram_rotation.py` | not caught | Yes, by one clock: the host reads 264 where the good chip gives 263 |
| M06 | The memory is not switched off in a reset | `formal_proof_conditions.py` | not caught | Only if the reset comes in the very clock in which a lane or the host writes a word. The word is then stored, and the good chip drops it |
| M07 | The read pin of the memory is always on | `formal_proof_conditions.py` | not caught | No, see below |
| M10 | Address bit 8 is always 0 | `formal_proof_conditions.py` | 17 of 40 random programs differ, and 24 protocol tests fail | Yes: large programs overwrite themselves |
| M16 | With a routine step waiting, the first ready rule runs in place of the first urgent one | `formal_lane_reference.py` | 3 of 40 random programs differ | Yes: the wrong rule runs |
| M21 | One synchronizer stage in place of two | `formal_proof_conditions.py` | All 40 random programs differ, and 7 of 8 reaction tests fail | Yes: every input is seen one clock (20 ns) sooner |

Each catch is a counterexample: a named assertion that is false in a given clock, or for M16 an output of the solver's circuit.
None is a timeout or an error of a tool. The same proofs go through on the chip without a fault.
`main` already had M03, M07, M16 and M21 in its own lists of planted mistakes, with the same edit. M06 and M10 are new there.

## M07

With the read pin on during a write, the memory also puts the written word on its data output. We proved that nobody looks:
the lane and the host behave the same with any data there, except in the clock after their own read. As a control we let the
data differ after a read too, and the solver found that in both blocks.

## What ran in simulation

For the good chip and each of the six, 140 runs in all: the 15 chip-level modules of the `unit` workflow, its low-speed USB,
Ethernet and program switch tests, the lane tests, the top-port tests in `test/`, the independent I²C controller, and the 40 random programs with
seed 6001. All of them pass on the good chip.

## Limits

- M21 has a second effect that no simulation and no proof here can show. One stage gives an input that changes right at a
  clock edge less time to settle (metastability). The proof only shows that the input arrives two clocks later.
- M07 is judged by the logic. We did not look at the power or the timing of the real memory with both pins on.
- The proofs of the whole chip use stand-ins for the lanes, the pin units, the SPI receiver and the memory. Those have
  proofs of their own. [What each proof covers](VERIFICATION_CLOSEOUT.md)
- Six faults say nothing about others. For that see the [2,000 random ones](PLANTED_FAULTS.md).

## Run it

```sh
python scripts/six_faults.py          # the proofs, about five minutes
```

The simulations are the usual ones with a changed copy of `src/`, for example
`make -C test_internal/l2 SIM=verilator COCOTB_TEST_MODULES=test_random_programs RANDOM_SEED=6001 RANDOM_EPISODES=40`.
