# USB and Ethernet demos on the frozen chip

On December 24 we ran low-speed USB and 10BASE-T frame programs on the v1.1.0 design. Only firmware and
tests were added. These are demonstrations. We do not claim USB or Ethernet support.

| Program | Uses | What it does |
| --- | --- | --- |
| [`usb_ls.trw`](../../programs/usb_ls.trw) | 6 slots, U0, 380 SRAM words | Answers GET_DESCRIPTOR, SET_ADDRESS and SET_CONFIGURATION on endpoint 0 |
| [`usb_ls_uart.trw`](../../programs/usb_ls_uart.trw) | The same, plus 1 slot in L1 and two pin units | USB while the other lane echoes UART at 460,800 baud |
| [`eth10_rx.trw`](../../programs/eth10_rx.trw) | 5 slots, U0 | Stores the half-bits of a received frame in SRAM. The host decodes them and checks the CRC |
| [`eth10_tx.trw`](../../programs/eth10_tx.trw) | 1 slot, U0, 339 SRAM words | Sends one 72-byte frame, coded on the chip. Needs a 40 MHz clock |

## Results

| Test | RTL | Routed netlist |
| --- | --- | --- |
| USB: descriptors, address, configuration | Pass | Pass |
| USB: packets with a bad CRC-5 or CRC-16 are ignored | Pass | Pass |
| USB and UART together | Pass | Pass |
| Ethernet: send a frame | Pass | Pass |
| Ethernet: receive with up to 3 ns of edge jitter | Pass | Pass |
| Ethernet: receive with up to 5 ns | Pass | Not run |
| Ethernet: receive with 8 ns | Fails, as the test expects | Not run |
| Change programs with a reset between them | Pass | Pass |

All 13 RTL cases run in the `unit` workflow. The netlist is the submitted one, with SHA-256
`00f1e03fbb3b81d0828894f39eea6916e0af812ca094cb048ec1dcb652c7a4bd`. We ran its 6 cases by hand on
one machine, with functional cells and no delays. CI does not repeat them.

## Limits

- The USB device has no STALL, no bus reset, no suspend and no other endpoint. The host is simulated, and no real computer has talked to it.
- We chose the bit-sync settings with USB in mind (D-027). 10BASE-T was not planned.
- The Ethernet receiver takes less jitter than a real one. The CS8900A data sheet allows 13.5 ns.
- A received frame can have about 400 bytes. There is no MAC, link pulse, collision detection or PHY.

## Run it

```sh
make -C test_internal/chip SIM=icarus IVERILOG_DUMPER=none COCOTB_TEST_MODULES=test_usb_low_speed
make -C test_internal/chip SIM=icarus IVERILOG_DUMPER=none COCOTB_TEST_MODULES=test_ethernet_demo
```

For the netlist, use the `make` line in [`replay_release_gates.sh`](../../scripts/replay_release_gates.sh)
with these module names.
