# TRIPWIRE

[![gds](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/gds.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/gds.yaml) [![test](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/test.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/test.yaml) [![lint](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/lint.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/lint.yaml) [![unit](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/unit.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/unit.yaml) [![docs](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/docs.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/docs.yaml) [![nightly](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/nightly.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/nightly.yaml) [![repo-audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/repo-audit.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/repo-audit.yaml) [![protocol-replay](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/protocol-replay.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/protocol-replay.yaml) [![fpga](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/fpga.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/fpga.yaml) [![formal](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/formal.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/formal.yaml) [![phase4-functional](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/phase4-functional.yaml/badge.svg?branch=main)](https://github.com/Kanishk234/protocol-emulator-asic/actions/workflows/phase4-functional.yaml)

TRIPWIRE emulates digital devices and protocols by loading firmware. Triggered
instructions react to events, timed pin units handle signal timing, and a
multicast channel fabric connects them. Longer tasks use routines in SRAM.
Protocol logic stays in firmware rather than dedicated UART, SPI or I2C blocks.

The qualified reference ASIC uses two lanes, four pin units and 512×16 SRAM in **8×4 IHP
CMOS5L tiles at 50 MHz**. U0 has the full PULSE/carrier/BITSYNC feature set;
U1–U3 provide the lean pin primitives.

## Current results

**Development branch:** [`tripwire-aditya` status](docs/BRANCH_STATUS.md) records
both hosted digital simulators passing at the audited commit, the opt-in tests,
and the work still open. The [branch audit and full checklist](docs/reports/BRANCH_AUDIT_20261215.md)
are separate from physical qualification.

**Historical main qualification:** The official run below closed Phase 3 on
its named source. Main badges above do not describe this development branch.

| Check | Accepted result |
|---|---|
| [Official GDS 47246278170](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278170) | GDS, precheck, gate-level smoke tests and viewer pass |
| Routed functional simulation | 22 protocol cases and 28 additional showcase cases pass |
| Slow functional setup reserve / fast hold | +0.359268 ns / +0.146527 ns |
| Required timing, electrical, antenna, power-grid, route DRC, KLayout DRC and LVS violations | 0 |

The [baseline](docs/BASELINE.md) explains exact inputs, SRAM signoff policy and
why ordinary latch-limited setup slack is reported separately from functional
reserve. The [support matrix](docs/PROTOCOL_SUPPORT.md) describes tested
scenarios. These results do not establish universal protocol conformance,
external pad timing or measured silicon behavior. No board has been tested.

Phase 4 is in progress: program-specific verification, coverage and a controlled
freeze. See the [Phase 3 outcome](docs/summaries/PHASE3.md) and
[Phase 4 checklist](docs/design/phases/PHASE4_STRETCH_AND_FREEZE.md).

## Start here

- [How the chip works](docs/HOW_IT_WORKS.md)
- [Development guide](docs/DEVELOPMENT.md): compile firmware and run checks
- [Documentation guide](docs/README.md)
- [Architecture](docs/design/ARCHITECTURE.md) and [ISA](docs/design/ISA.md)
- [Evidence index](docs/reports/README.md) and [layout viewer](https://kanishk234.github.io/protocol-emulator-asic/)

## Compile an example

Install the [development prerequisites](docs/DEVELOPMENT.md#environment), then:

```sh
scripts/setup_venv.sh
source .venv/bin/activate
mkdir -p build
PYTHONPATH=tools python -m tripc programs/uart.trw \
  -o build/uart.json -r build/uart-report.md
```

This produces an image and report; it does not program a board. Check generated
files with `python tools/gen/gen.py --check`. The ordinary Python regression is
`python -m pytest -q -n auto -m 'not slow'`.

`scripts/check_all.sh` runs local lint, synthesis sanity and the complete
simulation checks. It needs Icarus, Verilator, Yosys and sigrok-cli and can take
a long time. Internal RTL suites and long lockstep campaigns are explained in
the development guide. Use the project venv for Python and cocotb.

For gate-level simulation, select the PDK belonging to the supplied netlist.
The [local instructions](docs/DEVELOPMENT.md#gate-level-simulation) explain the
helper's older default, current PDK override and synthesis-only smoke mode.

The [additional firmware matrix](docs/reports/PHASE4_FIRMWARE_MATRIX.md) covers
SPI modes 0–3 with 8/16-bit words and UART even parity on the same hardware.
Its report lists tested rates, gate-level evidence and throughput limits.

## Repository map

| Directory | Contents |
|---|---|
| `src/`, `macro/` | RTL, physical config and licensed SRAM views; qualification is source-bound |
| `spec/` | Encoding source; generated files derive from `tripwire.yaml` |
| `tools/` | Compiler, independent chip model, protocol peers and host library |
| `programs/` | Firmware examples and conditional analysis inputs |
| `test/` | Top-port tests shared by official RTL and gate-level jobs |
| `test_internal/`, `formal/` | Internal simulation suites and scoped proof harnesses |
| `scripts/` | [Maintained entry points and retained diagnostics](scripts/README.md) |
| `docs/` | Contract, current results, phase gates and historical ledgers |
| `spikes/` | Retained qualification fixtures referenced by tests and receipts |

The [archive guide](docs/archive/README.md) locates retired timing experiments.
Historical files are kept distinct from current build instructions. Logs,
waveforms and build products stay in ignored local directories or CI artifacts.

Contributors: Kanishk and Krithik. See [LICENSE](LICENSE) and the macro/vendor
provenance files for third-party terms.
