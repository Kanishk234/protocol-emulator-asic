#!/usr/bin/env bash
# Run protocol tests on the routed gates with the delays of the layout (SDF), in Icarus.
#
#   scripts/gl_timing.sh NETLIST SDF_DIR [corner:suite:module:test ...]
#
# NETLIST  tt_submission/tt_um_tripwire.v of a gds run      SDF_DIR  runs/wokwi/final/sdf of the same run (GDS_logs)
# corner   slow, typ or fast      suite  test, or chip for test_internal/chip      Default: UART, SPI and I2C, 3 corners.
#
# A run takes 10 to 20 minutes and they go in parallel (JOBS, default 4). PDK_ROOT and Icarus 13 are found as in
# scripts/gl_local.sh; run that once to download them. Logs and results: build/gl_timing.
#
# test_internal/gl_timing/path_delays.c sets each delay and stops if a path is missing. Setup and hold are not
# checked, Icarus cannot do that: a value that arrives too late gives a wrong result or an X here, and static timing
# covers the margin.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv/bin/activate
netlist=$(realpath "$1"); sdf=$(realpath "$2"); shift 2
cache="${XDG_CACHE_HOME:-$HOME/.cache}/tripwire"
pdk="${PDK_ROOT:-$cache/pdk-89d42ee6d2fd9b50b86a1aada6fee6673c3e6008}"
icarus="${ICARUS13:-$cache/iverilog-13}/usr"
cells="$pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog"
out="$PWD/build/gl_timing"
mkdir -p "$out"
if [ $# -eq 0 ]; then
  for corner in slow typ fast; do
    for test in test_uart test_spi test_i2c; do set -- "$@" "$corner:test:test:$test"; done
  done
fi

gcc -O2 -Wall -shared -fPIC -I"$icarus/include/iverilog" -o "$out/path_delays.vpi" test_internal/gl_timing/path_delays.c
sha256sum "$netlist" "$sdf"/*/*.sdf | sed "s#$sdf/##; s# .*/# #" >"$out/inputs.sha256"
for part in slow:slow_1p08V_125C:max typ:typ_1p20V_25C:typ fast:fast_1p32V_m40C:min; do
  IFS=: read -r corner name _ <<<"$part"
  python test_internal/gl_timing/sdf_to_list.py "$sdf/nom_$name/tt_um_tripwire__nom_$name.sdf" "${part##*:}" "$out/$corner.list" &
done
for suite in test chip; do
  bench=test/tb.v; top=tb
  if [ $suite = chip ]; then bench=test_internal/chip/tb_chip_gl.v; top=tb_chip; fi
  "$icarus/bin/iverilog" -B "$icarus/lib/ivl" -L"$out" -mpath_delays -g2012 -gspecify -DTB=$top -s $top -s delays -o "$out/$suite.vvp" \
    $bench test_internal/gl_timing/tb_timing.v "$netlist" "$cells/sg13cmos5l_udp.v" "$cells/sg13cmos5l_stdcell.v" \
    macro/RM_IHPSG13_1P_512x16_c2_bm_bist/*.v >"$out/$suite.compile.log" 2>&1 &
done
wait

one() {
  IFS=: read -r corner suite module test <<<"$1"
  tag="${corner}_$test"
  folder=test; top=tb
  if [ "$suite" = chip ]; then folder=test_internal/chip; top=tb_chip; fi
  config="python -m cocotb_tools.config"
  export PYTHONPATH="$PWD/$folder:$PWD/tools" COCOTB_TEST_MODULES=$module COCOTB_TEST_FILTER="$test" COCOTB_TOPLEVEL=$top
  export TOPLEVEL_LANG=verilog COCOTB_RESULTS_FILE="$out/$tag.xml" PYGPI_PYTHON_BIN LIBPYTHON_LOC GATES=yes
  PYGPI_PYTHON_BIN=$(command -v python); LIBPYTHON_LOC=$($config --libpython)
  rm -f "$out/$tag.xml"
  (cd "$folder" && timeout -s KILL "${LIMIT:-5400}" "$icarus/bin/vvp" -M "$icarus/lib/ivl" -M "$out" \
    -M "$($config --lib-dir)" -m "$($config --lib-name vpi icarus)" "$out/$suite.vvp" "+delays=$out/$corner.list") \
    >"$out/$tag.log" 2>&1 || true
  if grep -q ' 0 lines without a path' "$out/$tag.log" && grep -Eq 'TESTS=[1-9][0-9]* PASS=[1-9][0-9]* FAIL=0' "$out/$tag.log"; then
    echo "$tag: passed"
  else
    echo "$tag: FAILED, see build/gl_timing/$tag.log"; return 1
  fi
}
export -f one; export out icarus
printf '%s\n' "$@" | xargs -P "${JOBS:-4}" -I{} bash -c 'one {}'
