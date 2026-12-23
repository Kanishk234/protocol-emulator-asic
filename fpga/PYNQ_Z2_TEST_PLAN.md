# TRIPWIRE FPGA testing on the PYNQ-Z2

The demo should let a reviewer see one FPGA bitstream become a UART, an
SPI peripheral and an I²C memory device by loading different firmware
over host SPI. Then show two things a simple serial loopback would miss:
a repeated START that reads data from on-chip SRAM, and a UART byte
that reaches both the host and an external receiver. This is Phase 7A
board evidence.

## Start here on a new computer

Clone the project, pin the starting revision, and activate the project
environment.

```sh
git clone https://github.com/Kanishk234/protocol-emulator-asic.git
cd protocol-emulator-asic
git switch -c fpga/pynq-z2 f9e37cf4ae3f4b76e6246eeb623e4c9aa995680a
git rev-parse HEAD
scripts/setup_venv.sh
source .venv/bin/activate
mkdir -p build/pynq-z2/firmware
PYTHONPATH=tools python -m tripc programs/uart.trw -p BAUD=115200 \
  -o build/pynq-z2/firmware/uart.json -r build/pynq-z2/firmware/uart.md
PYTHONPATH=tools python -m pytest -q tools/host/tests/test_host.py \
  tools/kernels/tests/test_uart.py::test_uart_loopback_all_bytes
```

That revision is the combined hardware candidate on main. If the team
selects a later release tag, record its full commit and use it for the
entire run. Read the [FPGA overview](README.md), the [host SPI
contract](../docs/design/ARCHITECTURE.md#9-host-interface),
and the [firmware recipes](../programs/RECIPES.md). The repository has
a Basys 3 wrapper, a block RAM implementation and a Vivado build recipe.
PYNQ-Z2 board files and a USB-to-host-SPI adapter still need to be built
or supplied. The Tiny Tapeout FPGA CI targets an iCE40 board.

Have the PYNQ-Z2, a data-capable JTAG USB connection, Vivado with
Zynq-7000 support, a hardware SPI bridge (such as a Pico), and a logic
analyzer. For the required demonstrations, add a 3.3 V TTL UART adapter,
a known SPI flash such as a W25Q64 variant, a 3.3 V I²C EEPROM, and an
independent I²C controller for the TRIPWIRE target. Use a second MCU for
the peer if the first MCU is busy serving host SPI. Check peer voltage
and breakout schematics before wiring. Connect grounds, power down before
moving wires, and use verified 3.3 V logic or suitable level translation.
Use open-drain I²C connections with pull-ups to the correct 3.3 V rail.
Check the board manual and Master XDC for the board revision and shared
header pins. [AMD PYNQ-Z2 board page](https://www.amd.com/zh-tw/corporate/university-program/aup-boards/pynq-z2.html) · [Board manual and Master XDC](https://www.e-elements.com.tw/en/products-en/xup-pynq/pynq-z2/)

## Build and bring up the board

1. Adapt [the Basys 3 wrapper](basys3/tripwire_basys3.v) and
   [build Tcl](basys3/build.tcl) under a new `fpga/pynq-z2/` folder.
   Use the XC7Z020-1CLG400C part (`xc7z020clg400-1` in Vivado).
   Take the source list from [info.yaml](../info.yaml) and substitute
   [the FPGA SRAM implementation](basys3/trw_sram.v) for
   `src/trw_sram.v`, as [the existing source-list helper](../scripts/check_basys3_synthesis.py)
   does. Define `TRW_SLOTS_FLOPS` and `TRW_PIN_CFG_FLOPS`. If the SRAM
   adapter needs work, verify its single-port synchronous interface
   with [the SRAM comparison test](../scripts/check_fpga_sram.sh).
2. Use the board's 125 MHz PL oscillator and produce a 50 MHz core
   clock. A Vivado Clocking Wizard configuration is fine. Preserve
   the wrapper's reset sequencing and `IOBUF` behavior. Route the
   pin-unit outputs internally even if some outputs have no header
   assignment. In particular, the guarded I²C image uses `uo7` as an
   internal signal. Tie unexposed input pads to documented idle
   values. Verify the actual XDC against the physical connectors.
3. Program the volatile PL bitstream through Vivado Hardware Manager
   for the initial bring-up. This flow can use an external SPI bridge
   and avoids needing PS software. If the team chooses to build a
   PYNQ Python overlay later, supply the matching `.bit` and `.hwh`
   from a Zynq block design. [PYNQ overlay design guide](https://pynq.readthedocs.io/en/latest/overlay_design_methodology/overlay_design.html)
4. Save the Vivado version, source commit, top, part, XDC, build
   command, routed timing summary, DRC report, and bitstream hash.
   Confirm a constrained 20 ns core clock and nonnegative setup and
   hold slack on the core paths. Review any unconstrained and
   external I/O paths explicitly. Treat a successful bitstream
   write and a board test as separate steps.

### Suggested header allocation

These are logical signal assignments for the new wrapper. Translate
them to numbered PYNQ-Z2 connector positions using the Master XDC,
then publish the final connector-to-package-pin table before wiring.

| Header | Direction at FPGA | Logical signals |
| --- | --- | --- |
| JA, host | Input | `ui4` CS_n, `ui5` SCK, `ui6` MOSI |
| JA, host | Output | `uo3` MISO, optional `uo6` IRQ |
| JB, protocol | Input | `ui0`, `ui1`, `ui2` |
| JB, protocol | Output | `uo0`, `uo1`, `uo2` |
| JB, protocol | Bidirectional | `uio0`, `uio1` |

Use the board's reset button for bring-up. If a stretch test needs
extra pads, map them on the same wrapper before building the
showcase bitstream and document their pin numbers.

### Host SPI smoke test

Use mode 0, MSB first, and start at 500 kHz. The clock limit is
`core_clk/8`, or 6.25 MHz at 50 MHz. Keep CS low across the complete
command, address, dummy byte and read response. Wire the physical
bridge so a call to `xfer(bytes)` returns one sampled byte per
transmitted byte. For a Pico, use a binary request with a length
prefix and hardware SPI under a single CS assertion. Add read
deadlines and include the bridge code in the handoff.

With the real bridge, use [`Host`](../tools/host/host.py) from the
project venv. Read the ID first, then load a program.

```python
from host import Host
from tripc import compile_file

host = Host(xfer)  # xfer is the adapter supplied by the board bring-up.
assert host.ident() == [0x0102, 0x7157]
image, _ = compile_file("programs/uart.trw", {"BAUD": 115200})
host.load(image)
```

Run several reads of the ID before and after a board reset. Check that
the time register advances and save one decoded host SPI trace.
Wait for acceptance on `Host.push()` and drain `Host.pop()` or
`Host.pop_burst()` with a bounded deadline. Log returned tags and
unit flags. When switching programs, quiesce the peer, finish the
transaction, drain pending output, and reload while the lanes are
halted through the host API. Record which image was active for every
capture.

## Required board tests

Start with one short transaction per row. Then run the full vector
and a second clean transaction after the error case. Use the analyzer
for timing and protocol decode, and an independent peer or expected
byte vector for correctness.

| Order | Firmware and setup | Pass condition |
| --- | --- | --- |
| 1 | [UART](../programs/uart.trw), first with a jumper from `uo0` to `ui0`, then with the external UART adapter at 115200 8N1. | Check TX and RX independently using `00 55 aa ff` and then a paced 0–255 sweep. Compare peer bytes, decoded wire bytes and HOST_OUT. With a programmable peer, inject one bad stop bit and verify ERR followed by a good byte. Record actual baud and pacing. |
| 2 | [W25Q JEDEC ID](../programs/w25q_jedec_id.trw), a real flash on SCK `uo0`, MOSI `uo1`, CS_n `uo2`, MISO `ui0`. | Send one EVENT and verify a single 32-clock, mode-0 transaction beginning with `9f`. Drain two DATA words and compare the three ID bytes to the exact flash part's datasheet. Repeat after reloading the UART image and then the flash image to show the same bitstream changing roles. |
| 3 | [SPI target](../programs/spi_target.trw), external controller on MOSI `ui0`, SCK `ui1`, CS_n `ui2`, MISO `uio0`. Start slowly. | Prequeue a known MISO byte, send a different MOSI byte, then check both and the select/deselect EVENTs. Repeat with CS released between transactions. If testing MISO release, use a verified pull-up/down and capture the deselected line. Prequeue or pace additional bytes according to observed host service. |
| 4 | [I²C controller](../programs/i2c_controller.trw), real EEPROM on SDA `uio0` and SCL `uio1`. Start with `PERIOD=500` at 50 MHz. | Check write/address ACKs, follow the actual device's write-cycle handling, then perform a pointer write and repeated START read. For address `0x50`, a one-byte random read on the wire is START, `a0`, pointer, repeated START, `a1`, byte, controller NACK, STOP. Verify an unused address NACKs and the next valid access recovers. |
| 5 | [Guarded I²C memory target](../programs/i2c_target_eeprom_guard.trw), external controller, same SDA/SCL pads. Start at 100 kHz, address `0x50`. | Read the initial `ff` value, write new bytes and read them through a pointer write plus repeated START. For page wrap, write `a6 5c 19 e2` from pointer `3e`. Read `3e..3f` and `38..39` as separate reads and expect `a6 5c` and `19 e2`. Check final NACK/STOP, a wrong-address NACK, and a fresh correct read. |

For the controller profile, HOST_IN EVENT `0` starts or repeats START,
DATA sends a byte and produces the ACK bit, CTRL `0` reads with ACK,
CTRL `1` reads with NACK, and EVENT `0x8000` stops. Place
`0xa0` and `0xa1` on the wire for the two directions at address
`0x50`. Save the control and returned words with the traffic trace.

## Stretch tests worth showing

Do the first stretch test and one contrasting timing demo before
adding more device profiles. Report the tested rate, peer and transaction
rather than treating a row as qualification of a whole protocol.

| Priority | Demonstration | Evidence |
| --- | --- | --- |
| 1 | [UART multicast](../programs/uart_bridge_capture.trw) with a programmable serial peer. Feed RX on `ui0`, capture echo on `uo0`, and drain HOST_OUT concurrently. | Match the same distinct byte sequence at both outputs. Inject a malformed byte and check HOST_OUT error and absence of that byte from the echo. Measure input-end to echo-start on the same analyzer and report a range over multiple frames. Keep sustained traffic within measured host service. |
| 2 | [DShot600](../programs/dshot.trw) on `uo0`, with the analyzer as the only load. A small, properly interfaced [WS2812](../programs/ws2812.trw) visual demo is another option. | For DShot, send several known words, decode all 16 bits independently, and verify the nibble XOR, both high widths and the gap. Target about 1.66 µs per bit at 50 MHz. For an LED, record the color sequence along with the pulse and reset capture. |
| 3 | Repeat the guarded I²C target at 400 kHz, then try a legal abort/recovery. | Run the documented [guarded recovery cases](../docs/reports/PHASE3_I2C_GUARD.md) using an independent controller. Save the boundary trace and the clean next transaction. Record measured rise times, the bus rate and pull-ups. Treat 1 MHz as a separate experiment with appropriately rated peers and wiring. |
| 4 | [SD SPI v2 initialization](../programs/sd_spi_init.trw) with a suitable socket and supported card, or [1-Wire ROM read](../programs/onewire_master.trw) with one DS18B20 at standard speed. | For SD, capture power-up clocks, CMD0, CMD8, CMD55/ACMD41 and CMD58. Log OCR and addressing mode using the host recipe. For 1-Wire, capture reset/presence and the eight ROM bytes and check the ROM CRC against an independent decoder. |

## Evidence to hand back

Keep raw captures, decoded CSV, board photos, bitstreams and logs under
ignored build output or in a separately shared artifact archive. Commit
a short report with links to those artifacts, the wrapper and XDC,
and reproducible test commands. For each test, record pass, fail or
blocked, and include the expected and observed result. Report mismatches
with the first divergent token or wire edge, the saved trace, the
firmware and bitstream hashes and the smallest reproducer. Treat any
change to shared RTL as a separate review.

For each passing test, record the board and peer models, connection
map, core clock, host SPI speed, protocol rate, firmware name and
parameters, analyzer sample rate, and board/build revision. At least
ten analyzer samples per fastest interval of interest is a practical
starting point. Use faster acquisition for pulse width and latency
claims, and preserve the raw capture so someone else can decode it.

For a short submission video, show host ID and the same bitstream hash,
then switch from UART to the guarded I²C memory profile and show a
write, repeated START and verified read. Finish with UART multicast
or a decoded pulse trace. The evidence label should say
“tested on PYNQ-Z2 FPGA,” with the tested case and rate. The FPGA uses
flip-flops and block RAM in place of ASIC latches and SRAM. Keep the
original Basys 3 build evidence and Phase 7 checklist wording until
the team reviews a PYNQ-specific update.
