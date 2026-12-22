# Top-port tests

These tests load firmware over host SPI and check the signals at the Tiny
Tapeout ports. The suite sends UART frames, runs an SPI controller transfer,
and exercises I²C controller traffic. The official RTL and gate-level jobs
both run it.

From the repository root with the development prerequisites installed:

```sh
source .venv/bin/activate
make -C test
```

Reference peers check the protocol behavior. If sigrok is installed, the
tests also decode the saved digital waveforms. The official template jobs
use the reference checks, and the separate routed replays require sigrok.
The [protocol matrix](../docs/guides/protocols.md) identifies the cases and
netlist revisions for those runs.

To run the suite against a hardened netlist, use the
[gate-level instructions](../docs/DEVELOPMENT.md#gate-level-simulation)
with the matching PDK models and Tiny Tapeout Icarus. Results go to
`results.xml` and protocol captures stay in ignored local files.
The [internal suites](../test_internal/README.md) also exercise individual
blocks and inspect internal events.
