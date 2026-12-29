#!/usr/bin/env bash
# Run the PYNQ-Z2 partner tests in parallel, one simulator per test. Name tests to run only those. Needs the project venv and Icarus.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../test_internal/fpga/partners"
out="$(cd ../../.. && pwd)/build/pynq-z2-partners"
rm -rf "$out" && mkdir -p "$out"
tests=(uart/inside=True uart/inside=False spi_target/inside=True spi_target/inside=False
       spi_controller/inside=True spi_controller/inside=False spi_controller_echo slow_reader_keeps_every_token driver_uart driver_spi_target
       driver_spi_controller driver_i2c_controller driver_i2c_target/fast=True
       driver_i2c_target/fast=False driver_together/inside=True driver_together/inside=False driver_selftest
       driver_three_at_once monitor_plug usb_plug tv_plug
       driver_audio_registers/period=500 driver_audio_registers/period=130 driver_audio_needs_clock
       driver_audio_finds/index=0 driver_audio_finds/index=1 driver_audio_finds/index=2 driver_audio_finds/index=3
       driver_audio_finds/index=4 driver_audio_sound driver_audio_sound_refuses driver_tv_screen
       driver_audio_spi driver_audio_spi_music driver_console driver_volume driver_volume_monitor driver_volume_monitor_laptop
       driver_switching/seed=1 driver_switching/seed=2 driver_switching/seed=3)
[ $# -gt 0 ] && tests=("$@") || for inside in True False; do
  for stretch in 0 64; do tests+=("i2c_controller/inside=$inside/stretch=$stretch"); done
  for quarter in 2500 625; do tests+=("i2c_target/inside=$inside/quarter=$quarter"); done
done
run() {
  local name="${1//[\/=]/_}"
  if timeout 900 make SIM_BUILD="$out/$name" COCOTB_RESULTS_FILE="$out/$name.xml" \
      COCOTB_TEST_FILTER="\\.$1\$" > "$out/$name.log" 2>&1 && grep -q 'TESTS=1 PASS=1 FAIL=0' "$out/$name.log"; then
    echo "PASS $1"
  else
    echo "FAIL $1  ($out/$name.log)"; return 1
  fi
}
export -f run; export out
printf '%s\n' "${tests[@]}" | xargs -P "${JOBS:-8}" -I{} bash -c 'run "{}"'
status=$?
[ $status -eq 0 ] && echo "PYNQ partners: PASS (${#tests[@]} tests)"
exit $status
