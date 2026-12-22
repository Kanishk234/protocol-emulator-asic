# TRIPWIRE documentation

[How TRIPWIRE works](HOW_IT_WORKS.md) follows a UART byte through the chip.
The [development guide](DEVELOPMENT.md) takes you from a fresh clone to a
compiled program and a passing simulation.

| Area | What you'll find |
| --- | --- |
| [Architecture](HOW_IT_WORKS.md) | Pin units, lanes, token delivery and SRAM. The [design reference](design/README.md) links to the architecture contract and ISA. |
| [Toolchain](TOOLCHAIN.md) | Compile firmware, run the independent model and load images through the host SPI interface. |
| [RTL](RTL.md) | The top module and the source files that implement each block. |
| [Verification](VERIFICATION.md) | How the tests, proofs and coverage fit together, with links to the accepted results and known limits. |
| [Physical design](PHYSICAL_DESIGN.md) | ASIC inputs, SRAM integration, layout and signoff for the release. |
| [FPGA](../fpga/README.md) | Basys 3 build instructions and the scope of the FPGA evidence. |
| [Protocols](PROTOCOL_SUPPORT.md) | Tested roles, rates and cases. The [recipes](../programs/RECIPES.md) give runnable examples and the [catalog](../programs/README.md) links to firmware sources. |

The [datasheet](info.md) covers pins and host connections. The
[v1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.0)
provides the published PDF, physical artifacts and demos.

For project records, see the [maintainer index](MAINTAINERS.md).
