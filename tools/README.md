# Toolchain and reference models

The tools take a firmware program from source to a chip image and give
you two ways to exercise it. Load the image into the independent Python
model, or use the host library to load it through the chip's SPI port.
Both start from the same firmware source.

| Directory | What it provides |
| --- | --- |
| [tripc/](tripc) | Compiles a `.trw` program and produces its image and resource report. |
| [tripsim/](tripsim/README.md) | Models the chip one clock at a time. |
| [host/](host) | Builds SPI transactions and loads firmware and configuration into the chip. |
| [kernels/](kernels) | Loads example programs and drives firmware in the model. |
| [protomodels/](protomodels) | Models external protocol peers used to check TRIPWIRE. |
| [gen/](gen) | Generates encoding tables from [the YAML specification](../spec/tripwire.yaml). |

The [toolchain guide](../docs/guides/toolchain.md) shows compiler and host
commands. The [firmware recipes](../programs/RECIPES.md) show what to
expect from a UART, SPI or I²C simulation.

Use the [TRIPWIRE IDE](tripide/README.md) to edit firmware and inspect
UART, SPI, and I²C model traces in a browser on your machine.
