# FPGA

The full design builds for the Digilent Basys 3. The wrapper supplies
the board clock and pin assignments. FPGA flip-flops replace the ASIC
slot and pin-configuration latches, and block RAM replaces the IHP SRAM.

To build from the repository root, install Vivado with the Basys 3
Artix-7 part available. Then activate the project venv.

```sh
source .venv/bin/activate
python scripts/build_basys3.py
```

The script also detects supported Windows Vivado installations under WSL.
It writes the routed checkpoint, bitstream, timing and DRC reports under
`build/basys3-vivado-*/`. The [release qualification](../docs/reports/PHASE6_RELEASE_CANDIDATE.md#full-design-fpga-result)
records the 50 MHz result. [Board files](basys3) contain the wrapper,
constraints and SRAM implementation.

The published result comes from implementation tools. Board loading,
host SPI bring-up and tests with physical protocol peers remain open.

For the PYNQ-Z2, use the [bring-up and showcase test plan](PYNQ_Z2_TEST_PLAN.md).
It covers the board adapter, host SPI, peer tests, and evidence to save.
