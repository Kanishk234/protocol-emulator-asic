# TRIPWIRE toolchain

The compiler turns a `.trw` program into an image that the model
and the host loader can use. The image holds pin settings, channel
bindings, lane instructions, and any routine or SRAM data. Start
with the [development setup](../DEVELOPMENT.md#environment), then run
these commands from the repository root with the venv active.

## Compiler

`tripc` reads a `.trw` source file with compile-time parameters, pin
configuration, connections, lane reflex slots and SRAM routines. Consult
the [ISA](../design/ISA.md) for operand meanings and encodings and the
[compiler grammar](../../tools/tripc/compiler.py) for source syntax.

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw -p BAUD=1000000 \
  -o build/uart.json -r build/uart-report.md
```

The image contains hardware configuration and program data. The report
lists usage and bounds for the selected parameters. Check its premises
before applying a reported bound to a live protocol.

Two optional reports go further. One checks whether data can arrive faster
than the chip takes it, for a schedule that you give. The other gives the
highest rate that a simple forwarding lane can reach. See
[admission and throughput checks](admission.md).

## Simulator

`tripsim.Chip` is the clock-stepped reference model. Use
`kernels.load_program(chip, "uart", BAUD=1000000)` to compile and load the
firmware into the model. Settle input pins at their desired idle levels,
drive external values each clock, step the chip, and inspect the outputs
and host tokens. The [simulator guide](../../tools/tripsim/README.md) includes
examples and describes the lockstep tools.

To see the model checked against an independent UART decoder, run:

```sh
python -m pytest -q tools/kernels/tests/test_uart.py
```

The suite checks transmission, framing-error handling, and an all-byte
loopback. With sigrok installed, the transmit cases also decode their
saved waveforms.

## Host SPI API

`host.load_sequence(image)` produces address and word lists in hardware
load order. `host.frame_write(addr, words)` builds the SPI payload.
`host.frame_read(addr, count)` returns the SPI payload and a decoding
function for the response. `host.Host(xfer)` wraps a transport that
exchanges one full frame while holding chip select active. A board adapter
supplies that transport.

Keep lanes halted while writing program data and shared configuration.
Use the host busy and availability bits when exchanging tokens. See the
[host register map](../design/ARCHITECTURE.md) and the
[host library](../../tools/host/host.py) for the address map and load rules.

The example below assumes your board adapter supplies `xfer`, a function
that sends one SPI transaction and returns the received bytes. Check
wiring, arrange an idle-high RX input, and connect TX to RX if you want
to receive the byte you send.

```python
import json

from host import Host

with open("build/uart.json") as image_file:
    image = json.load(image_file)

host = Host(xfer)
version, chip_id = host.ident()
host.load(image, run=False)
host.run(1)
queued = host.push(0x55)
token = host.pop()
```

`push` returns false while HOST_IN is busy. `pop` returns `None` until
HOST_OUT holds a token. Each callback call carries one complete SPI
transaction and returns bytes of the same length.
