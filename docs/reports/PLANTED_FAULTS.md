# 2,000 faults planted at random

Would our tests and proofs notice a mistake in the chip? On December 26 we broke the Verilog of v1.1.0 in 2,000 places, one at a
time, and looked. A computer chose the places. Yosys lists 388,421 ways to change one wire: invert it, hold it at 0 or 1, or
mix it with another one. It drew 2,000 of them with a fixed seed.

**Every fault that can change anything was noticed.** That is 1,823 of the 2,000. The other 177 have no effect.

| Part | Faults | Random programs | Chip tests | Proofs | No effect |
|---|---|---|---|---|---|
| ALU | 49 | 48 | 0 | 0 | 1 |
| Lanes | 259 | 214 | 0 | 17 | 28 |
| Rule store | 60 | 56 | 1 | 1 | 2 |
| Channels, receiving side | 109 | 97 | 1 | 7 | 4 |
| Channels, sending side | 47 | 46 | 0 | 0 | 1 |
| Channel wiring | 83 | 65 | 1 | 12 | 5 |
| Pin units: timed and linked sender | 331 | 169 | 36 | 103 | 23 |
| Pin units: receiver | 95 | 74 | 1 | 18 | 2 |
| Pin unit U0: bit-sync mode | 287 | 111 | 0 | 145 | 31 |
| Pin units: pads | 41 | 29 | 1 | 11 | 0 |
| Pin units: the rest | 88 | 54 | 0 | 22 | 12 |
| Pin unit settings | 111 | 57 | 4 | 37 | 13 |
| Pad owners | 62 | 15 | 0 | 30 | 17 |
| Input stage | 17 | 10 | 0 | 7 | 0 |
| Host SPI | 70 | 53 | 1 | 14 | 2 |
| Host address map | 156 | 94 | 6 | 33 | 23 |
| Memory wrapper | 29 | 23 | 0 | 5 | 1 |
| Chip wiring | 94 | 69 | 1 | 13 | 11 |
| Top module | 12 | 6 | 0 | 5 | 1 |
| **Total** | **2000** | **1290** | **53** | **480** | **177** |
Each fault is counted in the first column that caught it, from left to right:

1. **Random programs.** Nine recordings of the [random programs](RANDOM_LOCKSTEP.md) that chip and model agree on. A fault is
   caught when a register, channel or pad differs.
2. **Chip tests.** Forty recordings of the protocol tests. They show the pads only.
3. **Proofs.** The [proofs against the specification](VERIFICATION_CLOSEOUT.md). For at least 431 faults the solver
   found inputs that show the mistake. For the other 49 the proof, which passes on the good chip, does not go through any more. For 32 of
   them a search of a minute found no such inputs. For 17 in the lanes there was no separate search. Those that we looked at need a very long pause or change something that is overwritten before it matters.
4. **No effect.** For 154 faults the ABC tool showed that no register and no output can ever differ. For 23 all proofs still go
   through. We looked at each of these: reset values of registers that are written before they are used, values that are held
   but not read, and conditions that are never true.

## What it found

No fault of the chip. But some faults slipped through at first, and showed where the proofs did not meet:

- An address bit between the SPI receiver and the address table, and a restart after a write to an unused word. The proof of the
  whole chip now follows each write from the SPI receiver to its place.
- The bit-sync receiver tells the sender which bits are stuff bits. The sender's proof took that for granted, and the receiver's
  proof did not check it. Now each proof checks what the others take from it.
- The wrapper of the memory and the top module were not in any proof. A memory that is always switched on would have repeated
  the last write of the host. Both are now part of the proof of the whole chip.

The real chip passed all new checks.

## A second draw

The proofs got better because of some of these 2,000 faults, so that sample cannot grade them fairly. We drew 500 new ones with
another seed (2027) and changed no test and no proof.

| | Faults |
|---|---|
| Noticed by random programs | 321 |
| Noticed by chip tests | 17 |
| Noticed by proofs | 112 |
| No effect | 50 |

Again nothing that can have an effect was missed: 450 of 450. If more than 0.7% of such faults went unnoticed, a clean sample of
this size would have a chance of less than 5%. For 96 of the 112 the solver found inputs that show the mistake. For 16 the proof
does not go through any more. ABC showed that 43 faults have no effect. The other 7 we checked in the Verilog by hand: each
changes a value that is written again before anything reads it, or a condition for a state that does not exist.

## A third draw, on the chip of v1.2

On December 28 we did the same on the branch `v1.2-asic-clear` (source of `632d7638`), where all faults of v1.1.0 that we knew then are fixed:
500 new faults, seed 2028, out of 394,466 possible ones. Only the nine recordings of random programs were played.

| | Faults |
|---|---|
| Noticed by random programs | 336 |
| Noticed by proofs | 115 |
| No effect | 49 |

Again nothing that can have an effect was missed: 451 of 451. For 102 of the 115 the solver found inputs that show the mistake. For 13 the
proof does not go through any more. For one of the 102 the script did not find the wire in its own copy of the unit, so we planted this
fault by hand (a wrong bit in the CRC setting of the bit-sync engine), and the proof of the pin unit found it. ABC showed that 40 faults
have no effect. We checked the other 9 in the Verilog: test inputs of the memory that are switched off, values that are written again before
anything reads them, and conditions that are never true.

One line of the channel port changed after this draw (D-221). Its new form is proven to do the same in every clock.

## A fourth draw, on step 5

On December 28 and 29 we did it again on the source with the last change of the chip (step 5, `63d29c70`), and with the proofs that a
reviewer had made us improve: 500 new faults, seed 2029, out of 394,189 possible ones, and nine new recordings of random programs.

| | Faults |
|---|---|
| Noticed by random programs | 314 |
| Noticed by proofs | 128 |
| No effect | 58 |

Nothing that can have an effect was missed: 442 of 442. For 116 of the 128 the solver found inputs that show the mistake. For 12 the proof
does not go through any more. For four of the 116 the script did not find the wire in its own copy of the pin unit (two wires into the
bit-sync engine, two in the answer fence of U1). We planted these by hand, and the proof of the pin unit found all four.

ABC showed that 51 faults have no effect. For the other 7 all proofs still go through, and we looked at each one:

- Two change what the settings store keeps of the last written word. It is read only in the clock after the write.
- Three change a value that is set during reset, or while the bus is at SE0, and is written again before anything uses it.
- One gives a wrong value to a setting that is written while the chip is held in reset. A program load writes all settings again.
- One makes a state number of the SPI receiver count that does not exist.

## Limits

- One change to one wire is not every possible mistake. A misunderstanding in the specification is not one of them.
- The bought memory macro was not changed.
- A fault counts as caught when anything differs from the good chip, even if a user would never see it.

## Run it

```sh
python scripts/planted_faults.py --faults 2000 --seed 2026 TRACE...           # some hours, --faults 500 and --seed 2027, 2028 or 2029 for the other draws
python scripts/faults_against_proofs.py build/planted_faults/result.json build/planted_faults/chip.il
```

The first script says how to make the traces.
