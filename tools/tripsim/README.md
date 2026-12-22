# tripsim

`tripsim` is the independent Python model of TRIPWIRE. It is used for firmware
simulation, compiler checks and clock-by-clock comparison with RTL. It is a
library; there is no `python -m tripsim` command.

Implement it from the architecture and ISA contract, without reading `src/`.
Tests may compare both implementations. See the root [development guide](../../docs/DEVELOPMENT.md)
for environment setup and the [claims ledger](../../docs/CLAIMS.md) for the
scope of model/RTL agreement.

| File | Responsibility |
|---|---|
| `isa.py` | Operation meanings and encodings imported from generated `tripwire_spec` |
| `asm.py` | Slot/routine builders and routine linking |
| `lane.py` | Reflex arbitration, execution and routine sequencing |
| `pinunit.py`, `bitsync.py`, `pinregs.py` | Configured pin behavior, timing, framing and status |
| `fabric.py` | Producers, blocking/tap consumers and tag filtering |
| `chip.py` | Composition, pad model, SRAM rotation and register-level host access |
| `lockstep.py` | Model/RTL comparison support |
| `vcd.py` | Digital traces for independent decoding |

Encoding positions come from `spec/tripwire.yaml` through `tools/gen/gen.py`.
The hand-written operation semantics remain independent of RTL.

`Chip` defaults derive lane/unit counts from the generated tables, matching
the qualified two-lane/four-unit shape. It also exposes model parameters for
exploration. A nondefault model configuration is not a qualified ASIC variant.
The host is modeled through register-level accesses rather than the serial SPI
transport; RTL tests exercise that transport separately. Digital simulation is
not a model of analog pads or arbitrary external-device behavior.

From the repository root, with `.venv` active:

```sh
python -m pytest -q tools/tripsim/tests
```

`tools/kernels` supplies firmware simulations and `tools/protomodels` supplies
independent protocol peers. The [current protocol matrix](../../docs/PROTOCOL_SUPPORT.md)
distinguishes model examples from named routed scenarios. Historical feasibility
results remain in their dated reports; USB/Ethernet model work is not an ASIC
support claim.
