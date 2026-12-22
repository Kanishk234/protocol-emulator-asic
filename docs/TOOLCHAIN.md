# TRIPWIRE toolchain

Use the [project venv](DEVELOPMENT.md#environment) and set `PYTHONPATH=tools`
when invoking these commands from the repository root.

## Compiler

`tripc` reads a `.trw` source file with compile-time parameters, pin
configuration, connections, lane reflex slots and SRAM routines. Consult
the [ISA](design/ISA.md) for operand meanings and encodings and the
[compiler grammar](../tools/tripc/compiler.py) for source syntax.

```sh
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw -p BAUD=1000000 \
  -o build/uart.json -r build/uart-report.md
```

The image contains hardware configuration and program data. The report
lists usage and bounds for the selected parameters. Check its premises
before applying a reported bound to a live protocol.

## Simulator

`tripsim.Chip` is the clock-stepped reference model. Use
`kernels.load_program(chip, "uart", BAUD=1000000)` to compile and load the
firmware into the model. Settle input pins at their desired idle levels,
drive external values each clock, step the chip, and inspect the outputs
and host tokens. The [simulator guide](../tools/tripsim/README.md) includes
examples and describes the lockstep tools.

## Host SPI API

`host.load_sequence(image)` produces address and word lists in hardware
load order. `host.frame_write(addr, words)` builds the SPI payload.
`host.frame_read(addr, count)` returns the SPI payload and a decoding
function for the response. `host.Host(xfer)` wraps a transport that
exchanges one full frame while holding chip select active. A board adapter
supplies that transport.

Keep lanes halted while writing program data and shared configuration.
Use the host busy and availability bits when exchanging tokens. See the
[host register map](design/ARCHITECTURE.md) and the
[host library](../tools/host/host.py) for the address map and load rules.

Given an SPI transfer callback and a compiled UART image, a board host
can invoke the library as follows. Check the board wiring before
enabling the lane.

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
