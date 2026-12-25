# ASIC physical design

TRIPWIRE targets 8×4 Tiny Tapeout tiles in IHP's 130 nm CMOS5L process.
The released design runs with a 20 ns internal clock constraint. Its
layout uses a 512×16 IHP SRAM macro for routines and data.

| Input | Where it lives |
| --- | --- |
| Project metadata, source list, and pins | [info.yaml](../../info.yaml) |
| Placement, routing and signoff settings | [src/config.json](../../src/config.json) |
| Power grid and SRAM integration | [src/pdn_cfg.tcl](../../src/pdn_cfg.tcl), [SRAM macro views](../../macro/RM_IHPSG13_1P_512x16_c2_bm_bist) |
| Hardening, precheck, gate simulation and viewer | [Official GDS workflow](../../.github/workflows/gds.yaml) |

The SRAM integration uses the vendor layout and a geometry-checked routing
abstract. The qualified flow checks the complete merged layout with KLayout.
The [physical design reference](../design/PHYSICAL_DESIGN_AND_CI.md) records
the constraints, power-grid approach and reviewed verification exceptions.

The current design is the [v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0), which has the GDS,
OAS and netlist. All four jobs of its [official ASIC run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189) passed.
The [v1.0 qualification](../reports/PHASE6_RELEASE_CANDIDATE.md) records the
earlier release. [Area and timing history](../reports/AREA.md)
shows how earlier candidates got to the frozen design.
