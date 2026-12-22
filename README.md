# TRIPWIRE

TRIPWIRE is a firmware-programmable chip for emulating digital buses and
devices. Load one program and it sends UART frames. Load another and the
same hardware acts as an I²C memory target. We built it for the Jane Street
Protocol Emulator ASIC Competition using the Tiny Tapeout IHP flow.

A pin unit handles bit timing and turns inputs into messages called tokens.
Two programmable lanes react to those tokens. The channel fabric can deliver
one token to several consumers, so a UART byte can go to the host for capture
and to another lane for echo. Longer jobs, such as updating the I²C memory
and fetching the next byte, run as routines in SRAM.

![Simulated UART receive and echo waveforms with sigrok annotations](docs/reports/demo/uart-multicast.png)

UART multicast in digital simulation. The host receives a copy of each valid
byte, and the echo path transmits it. [Firmware and decoded captures](docs/reports/demo/README.md)

## Release results

| Check | Result |
| --- | --- |
| ASIC implementation | 50 MHz, 8×4 IHP CMOS5L tiles, 44,157 standard cells, 57.73% reported utilization. [Physical design](physical/README.md) |
| Official Tiny Tapeout flow | Hardening, precheck, gate-level tests and viewer passed on the release commit. [GDS run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987834801) |
| Protocol examples | UART, SPI and I²C pass at the top-level ports. The wider matrix records the roles, tested rates and evidence for each scenario. [Protocol matrix](protocols/SUPPORT.md) |
| Verification | 100 million lockstep clocks with zero model/RTL differences across the recorded shards. 991/994 source lines exercised, with the remaining lines explained. [Verification report](docs/reports/VERIFICATION_REPORT.md) |
| FPGA build | Full design routed on Basys 3 at 50 MHz and produced a bitstream. [FPGA guide](fpga/README.md) |

The [v1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.0)
contains the GDS bundle, datasheet, verification report, demo figures and
checksums. [Open the layout viewer](https://kanishk234.github.io/protocol-emulator-asic/)

The evidence covers digital simulation and implementation checks. Physical
board testing and silicon measurements remain open. The full typical-corner
SDF replay remains unverified. The BITSYNC receiver has a reproduced
flag/abort priority bug at the maximum stuffing count. The released UART,
SPI and I²C examples use other pin modes. [Scope and limitations](verification/GUIDE.md)

## Run UART

Install the [development prerequisites](docs/DEVELOPMENT.md#environment),
then run these commands from the repository root.

```sh
scripts/setup_venv.sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
mkdir -p build
PYTHONPATH=toolchain python -m tripc protocols/uart.trw \
  -o build/uart.json -r build/uart-report.md
python -m pytest -q toolchain/kernels/tests/test_uart.py
make -C test COCOTB_TEST_FILTER='test_uart$'
```

The compiler writes an image and a resource report. Expect eight model
tests and one top-port RTL test to pass. The RTL test loads firmware over
host SPI and checks transmitted bytes at three baud rates. For the full
local regression, run `scripts/check_all.sh`. The development guide describes
the first-run downloads and disk use.

## Explore the repository

| Folder | Start here |
| --- | --- |
| `architecture/` | [How TRIPWIRE works](architecture/README.md), then the [hardware contract](docs/design/ARCHITECTURE.md) and [ISA](docs/design/ISA.md) |
| `toolchain/` | [Toolchain guide](toolchain/GUIDE.md) |
| `src/` | [Source map](docs/RTL.md) |
| `verification/` | [Verification guide](verification/GUIDE.md) |
| `physical/` | [Physical design guide](physical/README.md) |
| `fpga/` | [Board builds](fpga/README.md) |
| `protocols/` | [Protocol programs](protocols/README.md) |

The [documentation index](docs/README.md) links to the detailed references
and release evidence.

## Credits

Kanishk and Krithik developed TRIPWIRE using the
[Tiny Tapeout IHP Verilog template](https://github.com/TinyTapeout/ttihp-verilog-template).
The project uses an IHP SRAM macro and includes third-party verification
fixtures with their own license and provenance records. See [LICENSE](LICENSE),
[SRAM provenance](macro/RM_IHPSG13_1P_512x16_c2_bm_bist/PROVENANCE.json) and
[verification dependencies](verification/vendor/).
