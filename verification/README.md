# Verification source

These suites check individual blocks and whole-chip scenarios. The
harnesses can observe internal events such as SRAM grants, token
ownership and the first clock an ACK becomes ready. Some cases use only
the chip pins, including the protocol scenarios under [chip/](chip/).

The [test/ suite](../test/README.md) also runs in the official
gate-level flow. Its harness drives and observes the top-level ports.

From the repository root with the project venv active:

```sh
make -C verification
make -C verification/chan
```

The first command runs the ordinary internal suites. The second runs
just the channel fabric tests. [The development guide](../docs/DEVELOPMENT.md)
lists tool prerequisites and the separate lockstep command.
[The verification guide](../docs/VERIFICATION.md) links to the results.

The [formal harnesses](formal/README.md) live here alongside the simulation
suites. The [verification guide](GUIDE.md) links to accepted results.
