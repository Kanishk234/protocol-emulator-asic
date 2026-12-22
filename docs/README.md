# TRIPWIRE documentation

[How TRIPWIRE works](../architecture/README.md) follows a UART byte through the chip.
The [development guide](DEVELOPMENT.md) takes you from a fresh clone to a
compiled program and a passing simulation.

| Area | What you'll find |
| --- | --- |
| [Architecture](../architecture/README.md) | Pin units, lanes, token delivery and SRAM. The [design reference](design/README.md) links to the architecture contract and ISA. |
| [Toolchain](../toolchain/GUIDE.md) | Compile firmware, run the independent model and load images through the host SPI interface. |
| [RTL](RTL.md) | The top module and the source files that implement each block. |
| [Verification](../verification/GUIDE.md) | How the tests, proofs and coverage fit together, with links to the accepted results and known limits. |
| [Physical design](../physical/README.md) | ASIC inputs, SRAM integration, layout and signoff for the release. |
| [FPGA](../fpga/README.md) | Basys 3 build instructions and the scope of the FPGA evidence. |
| [Protocols](../protocols/SUPPORT.md) | Tested roles, rates and cases. The [recipes](../protocols/RECIPES.md) give runnable examples and the [catalog](../protocols/README.md) links to firmware sources. |

The [datasheet](info.md) covers pins and host connections. The
[v1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.0)
provides the published PDF, physical artifacts and demos.

For project records, see the [maintainer index](MAINTAINERS.md).
