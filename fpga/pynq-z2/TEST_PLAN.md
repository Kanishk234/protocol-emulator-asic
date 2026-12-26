# FPGA test plan

Goal: show that the TRIPWIRE design works on real hardware, and give v1.1
the hardware evidence it needs. The list is fixed. When every box is
ticked, the FPGA work is finished.

## Done before v1.1

- [x] One bitstream runs UART, SPI and I²C by loading different firmware
- [x] Test partners inside the FPGA pass 10 of 10 rounds in both directions
- [x] 50 UART bursts of 8192 bytes with no errors
- [x] Test player: replays a chip simulation into the FPGA and compares all
      24 output signals on every clock
- [x] 67 of 67 recordings of the current design match the hardware
- [x] The HOST_OUT bug happens on hardware: 1 of 720 bytes lost, no flag set
- [x] Task 1: with the fix, the hardware matches the "0 of 720 lost" recording,
      differs from the current design's, and matches 72 other recordings
- [x] Task 5: speed limits, below

### Speed limits

Measured on the bitstream with the proposed HOST_OUT fix, 50 MHz core clock,
random data, inside the FPGA.

| Protocol | Highest passing | First failing | What sets it |
| --- | --- | --- | --- |
| UART, chip to itself | 25 Mbaud | none found | Both ends share one clock, so this is not a real-device speed |
| UART, separate partner | 115200 baud | not tested | The Xilinx UART has a fixed speed |
| UART, nonstop both ways | 460800 baud (45,500 bytes/s) | 921600 is not kept full, no data lost | The FPGA's link to the chip's host port |
| SPI controller, chip to itself | 25 MHz | none found | Same clock at both ends |
| SPI controller, test device | 5 MHz | 5.56 MHz | Probably reply delay through the test device and the chip's input |
| I²C controller, test memory | 1.8 MHz (set to 2 MHz) | none found | Not a standard I²C speed; the test memory is not a real device |

The I²C speed is the median clock in simulation of the same RTL without the
fix. The clock waits for the line to rise, so it runs slower than its setting.

### v1.1

Results are in [RESULTS.md](RESULTS.md).

- [x] Task 2: 146 recordings played. 99 of 105 programs covered
- [x] Task 3: retest on the merged v1.1 RTL, all steps passed. 1-hour stress test: 24,326 rounds, 0 failed
- [x] Task 4: 4-hour stress test, 102,228 rounds, 0 failed
- [x] Task 6: demo notebook, all cells ran on the board
- [x] Task 7: [recordings and guide](recordings/README.md) for the real chip
- [x] Task 9: UART and I²C at once, one recording and 10 of 10 live rounds
- [x] Task 8: results page
- [x] Task 10: the board's audio chip over I²C, a device that we did not write. Passed on 2026-12-25

### The new adapter, from December 25

The chip RTL is the same. The adapter around it is new, so it needed a new bitstream.

- [x] Task 11: 12 of 12 rounds of self-checks and partners on the new bitstream. This includes UART, SPI and
  I²C at the same time. Passed on 2026-12-25
- [x] Task 12: a PC finds a monitor called TRIPWIRE on the HDMI input. One laptop did on 2026-12-25, and a second one
  got no name ([results](RESULTS.md#a-laptop-finds-a-monitor))
- [ ] Task 13: a PC finds a USB keyboard and gets typed text

If the chip RTL changes again, repeat only task 3: a new bitstream, new
recordings, the 720-byte bug test, 10 rounds of self-checks and partners,
50 UART bursts and a 1-hour stress test.

## When to stop

- A failure in the chip design: reproduce it, report it, and retest once it
  is fixed.
- A failure in the test setup: fix it and rerun that test.
- A new idea goes under "Not doing" unless it could reveal a chip bug.

## Not doing

- More protocols or new firmware beyond what is in `programs/`. Task 9 is the one
  exception: the shipped I²C controller plus a small UART lane
- More test partners inside the FPGA
- Partners through real pins, until jumper wires are available. Then:
  one pass of `partners.run_all(board, inside=False)`

## What this cannot show

The FPGA uses block RAM and flip-flops in place of some chip memory, and
its own timing. It does not test the chip's power, analog behavior, maximum
clock speed or manufacturing. Matching recordings show that the hardware
behaves like the RTL. They do not replace a test with real devices.
