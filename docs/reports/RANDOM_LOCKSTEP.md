# Random programs: chip against model

On December 24 we compared the v1.1.0 RTL with the model on random programs, after every clock. On December 26 we did
it again with new seeds, and compared the words that the host reads as well.
The RTL was not changed. The test is `test_internal/l2/test_random_programs.py`.

## What runs

Each program has random slots in both lanes, random routines, a random SRAM, random constants and random
wiring of all nine channels. The pin settings come from a random program in `programs/`. The pads and the
host send random traffic. After every clock the test compares all lane registers, flags, states and
output registers, every channel, the unit flags and the pads.

## Final results

| Pin settings | Programs | Agree | Clocks compared | Slots fired |
|---|---|---|---|---|
| All programs, seeds 6001-6014 | 560 | 560 | 1,400,031 | 1,761,632 |
| CAN, HDLC, USB and Ethernet only, seeds 8001 and 9001-9013 | 490 | 490 | 1,156,486 | 1,383,652 |
| December 26: all programs, seeds 7001-7014 | 560 | 560 | 1,399,340 | 1,677,914 |
| December 26: CAN, HDLC, USB and Ethernet only, seeds 9101-9108 | 320 | 320 | 742,014 | 913,506 |

Three small model fixes came after the first row. We ran seeds 6001-6008 again with them, and all 320
programs agreed.

In the last two rows the host read 4,782 words. Two programs, in seeds 9104 and 9108, first differed: they sent a CRC before
any `SYNC` or `LINE` [6], and the specification does not say what the CRC register holds then. The test now takes this start
value from the chip. We ran both seeds again in full.

## The v1.2 chip

On December 28 the source of `v1.2-asic` ran against the model, with new seeds and no known differences.

| Start of each program | Programs | Agree | Clocks compared | Slots fired |
|---|---|---|---|---|
| Reset, seeds 12001-12008 | 2,000 | 1,999, then 2,000 | 4,980,986 | 6,128,752 |
| Clear without a reset (ARCHITECTURE H2a), seeds 13001-13008 | 1,040 | 1,040 | 2,597,185 | 3,179,393 |
| Step 4, all three kinds of `scripts/random_replays.sh`, seeds 88001-88008 | 600 | 598, then 600 | | |
| Step 4, the same, seeds 89001-89006 | 720 | 718, then 720 | | |
| Step 5, the same, seeds 91001-91006 | 720 | 718, then 720 | 1,748,470 | 1,986,760 |
| Step 5, the same, seeds 94001-94004 | 480 | 480 | 1,171,620 | 1,421,381 |

- **The one program that differed**, seed 12006187, showed a mistake in the model (BUGS #202). With the model corrected it agrees.
- **The second row is new.** The chip carries on after the program before, and must then do on every clock what a model does that starts
  from a reset. The first runs of it showed #200, a fault of the chip that
  reading the changes had just found, and the model's mistake #201. The table has the runs after both fixes.
- **The programs that differed in step 4** (88003006, 88008023, and 89003009 in two kinds) showed mistakes in the model
  (BUGS #204, #205 and #212), none in the chip. With the model corrected they agree.
- **The programs that differed in step 5** (91003008 and 91006003) use HDLC. In both, the test started the model as if it still looked for
  a flag, while the bus of the chip was already idle. In the second, the model also had a mistake (BUGS #215). The chip was right. We ran both
  seeds again in full, and then the last row with new seeds.
- The first row ran before the fix of #200, which changes one gate, and only matters after a clear.

## What it found

The first runs did not agree. We traced each difference to a cause:

- Eight were in the chip: BUGS #159, #161 to #165, #172 and #173. #165 is the one to know about: an SPI
  target can start a reply one bit late.
- The model had about a dozen small faults, in BUGS #168 to #170. All are fixed.
- Two programs with HDLC settings differed longest. The cause is BUGS #173: the chip acts on a `JAM` command
  that the specification tells it to ignore. No shipped program sends it.

## Limits

- The runs in the first table were made with v1.1.0, and the test told the model about its known faults. On the branch `v1.2-asic`
  the faults are fixed and nothing is left out. The test ends a program early in the cases that `watch_for_the_end` lists. That happened in 3 of the
  560 programs and 41 of the 490, and in 4 of the 560 and 31 of the 320 of December 26.
- Random programs rarely do useful protocol work. The protocol tests cover that.
- In the first two rows of the first table, the words that the host reads back were not compared.
- This is a simulation of the RTL, not of the netlist, and not a proof.

## Run it

```sh
make -C test_internal/l2 SIM=verilator COCOTB_TEST_MODULES=test_random_programs \
  RANDOM_SEED=6001 RANDOM_EPISODES=40
```

With `RANDOM_CLEAR=1` each further program is loaded after a clear. CI runs 20 programs that way too.

Set `RANDOM_PINS="can can_passive_rx hdlc usb_ls eth10_rx"` for the second row. CI runs the command above
on every push, with this fixed seed.

The pin settings are drawn from all files in `programs/`. Each new program therefore changes what a seed gives. The
first two rows of the first table were made when there were 110, as in commit `78a3566e`, and its last two with 133.
