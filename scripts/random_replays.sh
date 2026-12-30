#!/usr/bin/env bash
# Random programs as recordings for the FPGA board (fpga/pynq-z2/replay.v) and for the routed gates (scripts/gl_replay.sh).
#
#   scripts/random_replays.sh OUT SEED...
#
# Each seed gives three recordings: programs that each start from a reset, programs that are loaded one over the other without a
# reset (ARCHITECTURE H2a), and programs with the pin settings of CAN, USB, HDLC and Ethernet. In the simulation the model agrees
# with the chip after every clock (test_internal/l2/test_random_programs.py). A recording has the 40 pins of the chip for each clock.
# The chip is built with flip-flops in place of the latches for the settings (the version of the FPGA). With the latches, Verilator can let
# a new setting through before the flip-flops store the old one, for one clock of a load (BUGS #216).
# PROGRAMS: how many in each (25). JOBS: how many at once (4). Needs the project venv and Verilator. About 9 s per program.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
out=$(realpath -m "$1"); shift
mkdir -p "$out/work"
export out RANDOM_EPISODES=${PROGRAMS:-25}
export COMPILE_ARGS="-DTRW_PIN_CFG_FLOPS -DTRW_SLOTS_FLOPS"
test_() { make -C test_internal/l2 COCOTB_TEST_MODULES=test_random_programs SIM_BUILD="$out/work/sim" "$@"; }
export -f test_
test_ "$out/work/sim/Vtop" >"$out/work/build.log" 2>&1
record() {
  local name="random.$1_$2"
  [ "$1" = clear ] && export RANDOM_CLEAR=1
  [ "$1" = bitsync ] && export RANDOM_PINS="can can_passive_rx hdlc usb_ls eth10_rx"
  if RANDOM_SEED=$2 RANDOM_TRACE="$out/$name.rpl.gz" test_ COCOTB_RESULTS_FILE="$out/work/$name.xml" >"$out/work/$name.log" 2>&1 &&
      grep -q 'PASS=1 FAIL=0' "$out/work/$name.log"; then
    echo "OK $name: $(grep -o 'random lockstep: .* compared' "$out/work/$name.log" | cut -d' ' -f3-)"
  else
    echo "FAIL $name ($out/work/$name.log)"; return 1
  fi
}
export -f record
for seed in "$@"; do for kind in reset clear bitsync; do echo "$kind $seed"; done; done | xargs -P "${JOBS:-4}" -L 1 bash -c 'record "$0" "$1"'
