# Random programs: chip against model

**On the branch `v1.2-candidate`** the chip faults below are fixed, and the test no longer tells the model about them.
160 of 160 programs agreed: 40 from seed 6001, 12 each from 6004 to 6008, and 12 each from 8001, 9001, 9008, 9010 and 9013 with
CAN, HDLC, USB and Ethernet settings. A wrong first fix of #164 passed this test, because the model had the same mistake; the
CAN test of the whole chip caught it. The rest of this page is about v1.1.0.

On December 24 we compared the v1.1.0 RTL with the model on random programs, after every clock.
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

Three small model fixes came after the first row. We ran seeds 6001-6008 again with them, and all 320
programs agreed.

## What it found

The first runs did not agree. We traced each difference to a cause:

- Eight were in the chip: BUGS #159, #161 to #165, #172 and #173. #165 is the one to know about: an SPI
  target can start a reply one bit late.
- The model had about a dozen small faults, in BUGS #168 to #170. All are fixed.
- Two programs with HDLC settings differed longest. The cause is BUGS #173: the chip acts on a `JAM` command
  that the specification tells it to ignore. No shipped program sends it.

## Limits

- The test tells the model about the known chip bugs (`apply_known_differences`), so that they do not hide
  new ones. It ends a program early in the cases that `watch_for_the_end` lists. That happened in 3 of the
  560 programs and 41 of the 490.
- Random programs rarely do useful protocol work. The protocol tests cover that.
- The words that the host reads back are not compared.
- This is a simulation of the RTL, not of the netlist, and not a proof.

## Run it

```sh
make -C test_internal/l2 SIM=verilator COCOTB_TEST_MODULES=test_random_programs \
  RANDOM_SEED=6001 RANDOM_EPISODES=40
```

Set `RANDOM_PINS="can can_passive_rx hdlc usb_ls eth10_rx"` for the second row. CI runs the command above
on every push, with this fixed seed.

The pin settings are drawn from all files in `programs/`. Each new program therefore changes what a seed gives. The
runs in the table were made when there were 110, as in commit `78a3566e`.
