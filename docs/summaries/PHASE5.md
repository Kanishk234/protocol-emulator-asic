# Phase 5 evidence and documentation

Phase 4 ended with a qualified design on `main` and the `freeze-rtl`
release. Phase 5 explains how to use that design, what was tested and the
limits of the evidence.

The verification plan accounts for 56 check IDs. Digital model sweeps
measure tolerance for UART, SPI, I2C and 1-Wire. Three captures show an I2C
ACK, UART multicast and UART loopback. Fresh compiler reports record
default slot and SRAM use and the conditional routine bounds. The
verification report links the accepted simulation, formal, code coverage,
layout and FPGA implementation evidence.

All 112 curated fault injections were detected, including cases
that required focused retests. The typical-corner timing annotation
attempt hit a simulator assertion that reproduces without cocotb.
Phase 5 still needs a qualifying annotated replay or an accepted
disposition.

The frozen design has reproducible evidence and examples that readers can
follow from firmware source to decoded digital signals.

## Main CI

The Phase 5 integration at `4717df74` passed [docs](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249830),
[lint](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249713),
[official tests](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249710),
[unit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249681),
[formal](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249624),
[repo audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249744),
and the [58-job functional matrix](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50965249714).
The RTL, project info, physical inputs and official workflows match
the [qualified freeze](../reports/phase4_freeze_official_ac0f660e.json).
