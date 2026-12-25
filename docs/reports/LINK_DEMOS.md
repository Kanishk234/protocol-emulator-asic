# USB and Ethernet demos on the frozen chip

On December 24 we ran low-speed USB and 10BASE-T frame programs on the v1.1.0 design. `usb_ls.trw` dates from
September, and we only added SET_CONFIGURATION to it. The others are new. On December 25 we added
two Ethernet programs that make and check the CRC on the chip. Only firmware and tests were added. These are
demonstrations. We do not claim USB or Ethernet support.

| Program | Uses | What it does |
| --- | --- | --- |
| [`usb_ls.trw`](../../programs/usb_ls.trw) | 6 slots, U0, 380 SRAM words | Answers GET_DESCRIPTOR, SET_ADDRESS and SET_CONFIGURATION on endpoint 0 |
| [`usb_ls_uart.trw`](../../programs/usb_ls_uart.trw) | The same, plus 1 slot in L1 and two pin units | USB while the other lane echoes UART at 460,800 baud |
| [`eth10_rx.trw`](../../programs/eth10_rx.trw) | 5 slots, U0 | Stores the half-bits of a received frame in SRAM. The host decodes them and checks the CRC |
| [`eth10_tx.trw`](../../programs/eth10_tx.trw) | 1 slot, U0, 339 SRAM words | Sends one 72-byte frame, coded on the chip. Needs a 40 MHz clock |
| [`eth10_tx_crc.trw`](../../programs/eth10_tx_crc.trw) | 10 slots, U0, 165 SRAM words | Takes the bytes of a frame from the host. Adds the preamble, the padding and a CRC-32 that it computes, and sends it. Needs a 40 MHz clock |
| [`eth10_rx_crc.trw`](../../programs/eth10_rx_crc.trw) | 12 slots, U0, 215 SRAM words | Stores a frame, finds where it starts, decodes it and checks its CRC-32. The host gets the bytes, or only an error. Needs a 50 MHz clock |

| [`usb_ls_keyboard.trw`](../../programs/usb_ls_keyboard.trw) | 13 slots, U0 and U1, 378 SRAM words | A keyboard: bus reset, STALL, HID descriptors, and key reports on endpoint 1 |

## Results

| Test | RTL | Routed netlist |
| --- | --- | --- |
| USB: descriptors, address, configuration | Pass | Pass |
| USB: packets with a bad CRC-5 or CRC-16 are ignored | Pass | Pass |
| USB and UART together | Pass | Pass |
| USB keyboard: a PC sets it up and reads typed keys | Pass | Pass |
| USB keyboard: bus reset during use, then again from the start | Pass | Pass |
| USB keyboard: PC clock off by 1.5% either way | Pass | Not run |
| Ethernet: send a frame | Pass | Pass |
| Ethernet: receive with up to 3 ns of edge jitter | Pass | Pass |
| Ethernet: receive with up to 5 ns | Pass | Not run |
| Ethernet: receive with 8 ns | Fails, as the test expects | Not run |
| Ethernet with the CRC from the chip: send 14 to 342 bytes | Pass | Pass with 14 and 61 bytes |
| Ethernet with the CRC checked by the chip: receive 60 to 285 bytes, up to 5 ns | Pass | Pass with 60 and 75 bytes at 3 ns |
| The same receiver refuses damaged, short and too long frames | Pass | Pass, but the longest ones were not run |
| Change programs with a reset between them | Pass | Pass |

The 21 other RTL cases and the 4 keyboard cases run in the `unit` workflow. The netlist is the submitted one, with SHA-256
`00f1e03fbb3b81d0828894f39eea6916e0af812ca094cb048ec1dcb652c7a4bd`. We ran its 11 cases by hand on
one machine, with functional cells and no delays. CI does not repeat them.

Lengths are bytes before the CRC, from the destination address on. The tests take the right CRC from Python's
`zlib` and the half-bits from [`ethernet.py`](../../tools/protomodels/ethernet.py), which shares nothing with the
firmware. We also broke the two CRC programs in 25 ways, one at a time: a wrong table entry, bytes in the wrong
order, no padding, a check left out. The tests on the model noticed every one. A review then found two more ways that
they missed, and we added cases for both.

## Limits

- The USB device in `usb_ls.trw` has no STALL, no bus reset, no suspend and no other endpoint. The host is simulated, and no real computer has talked to it.
- The keyboard handles one key at a time, and it has no suspend and no remote wake-up. Its simulated PC sends the
  1 ms keep-alive and bus resets, but with ideal levels. No real computer has talked to it either.
- We chose the bit-sync settings with USB in mind (D-027). 10BASE-T was not planned.
- The Ethernet receiver takes less jitter than a real one. The CS8900A data sheet allows 13.5 ns.
- With `eth10_rx.trw`, a frame can have about 400 bytes. There is no MAC, link pulse, collision detection or PHY.
- The CRC programs keep one byte in each SRAM word, because a byte has 16 half-bits. That is why frames end at 342
  and 285 bytes. Real ones have up to 1,514.
- The host link is slower than the line. At its fastest, 5 MHz with a 40 MHz chip clock, the host needs 2.8 ms
  to hand over 342 bytes one by one, and the chip sends them in 0.3 ms.
- After a frame, the receiver works about 330 clocks on each byte, 0.5 ms for the shortest frame. It misses what
  comes in that time.
- One chip cannot do both directions at once. The sender needs a clock of 40 MHz. On the model, the receiver
  already makes mistakes there with 3 ns of jitter.
- One extra byte after a good frame can go unnoticed. Two or more are an error.

## Run it

```sh
make -C test_internal/chip SIM=icarus IVERILOG_DUMPER=none COCOTB_TEST_MODULES=test_usb_low_speed
make -C test_internal/chip SIM=icarus IVERILOG_DUMPER=none COCOTB_TEST_MODULES=test_ethernet_demo
```

For the netlist, use the `make` line in [`replay_release_gates.sh`](../../scripts/replay_release_gates.sh)
with these module names.
