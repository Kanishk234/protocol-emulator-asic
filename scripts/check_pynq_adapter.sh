#!/usr/bin/env bash
# Simulate host_stream alone, then the PYNQ-Z2 adapter with the full core and block RAM model.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
out=build/pynq-z2-preflight
mkdir -p "$out"
iverilog -g2012 -o "$out/stream.vvp" test_internal/fpga/tb_host_stream.v fpga/pynq-z2/host_stream.v
vvp "$out/stream.vvp"
mapfile -t sources < <(python3 -c 'import sys; sys.path.insert(0, "scripts"); from check_basys3_synthesis import project_sources; print("\n".join(project_sources()[1]))')
iverilog -g2012 -gno-strict-declaration -I src -DTRW_SLOTS_FLOPS -DTRW_PIN_CFG_FLOPS -s tb_pynq_core -o "$out/tb.vvp" \
  test_internal/fpga/tb_pynq_core.v fpga/pynq-z2/tripwire_pynq_core.v fpga/pynq-z2/peer_devices.v "${sources[@]}"
vvp "$out/tb.vvp"
