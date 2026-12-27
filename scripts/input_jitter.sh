#!/usr/bin/env bash
# The chip tests with inputs that do not keep to the clock of the chip: each change of an input pin arrives after 2 clocks or
# after 3, at random, on each pin for itself (test_internal/input_jitter/trw_sync.v). The host's SPI lines too. The I2C test
# device then has to hold SDA a little, as real ones do (real_devices.py).
#
#   scripts/input_jitter.sh [MODULE[/TEST]...]     default: all modules of test_internal/chip but those listed below
#
# SEED (1): other random numbers. JOBS: how many modules at once. Needs Verilator and sigrok-cli. Results: build/input_jitter/SEED.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv/bin/activate
seed=${SEED:-1}; jobs=${JOBS:-$(($(nproc) / 2))}
out="$PWD/build/input_jitter"
modules=("$@")
if [ ${#modules[@]} = 0 ]; then
  # Left out: coverage of the source (its inputs hit chosen clocks), experiments with other hardware, tests that compare two
  # runs clock by clock (metamorphic, ring_service), checks of the test devices alone (model), and Ethernet, whose test has
  # edges at real times already: half a bit is 50 ns, and it passes with 5 ns of jitter.
  mapfile -t modules < <(cd test_internal/chip && ls test_*.py | sed 's/\.py$//' |
    grep -v 'model$\|coverage\|xprop\|rx_extra_slot\|p6_event\|metamorphic\|ring_service\|ethernet\|test_l3$\|random_draw')
  for module in test_l3 test_random_draw; do                         # the longest two: each test for itself
    while read -r name; do modules=("$module/$name" "${modules[@]}"); done < <(
      grep -A3 '^@cocotb.test' "test_internal/chip/$module.py" | sed -n 's/^async def \([a-z0-9_]*\).*/\1/p')
  done
fi
mkdir -p "$out/src" "$out/$seed"
cp src/* "$out/src/"; cp test_internal/input_jitter/trw_sync.v "$out/src/"
for name in SPI_MODES UART_PARITY UART_RATES UART_ACCEPTANCE I2C_ARBITRATION I2C_ARBITRATION_1MHZ I2C_NORMAL I2C_STANDARD ROTATION DEFAULT; do
  mkdir -p "$out/$seed/$name"; export "TRIPWIRE_${name}_RESULT=$out/$seed/$name/result.json"
done
export PYTHONPATH="$PWD/test_internal/input_jitter:${PYTHONPATH:-}"
run=(make -C test_internal/chip SIM=verilator SRC_DIR="$out/src" SIM_BUILD="$out/sim")
COCOTB_TEST_FILTER='^$' "${run[@]}" COCOTB_TEST_MODULES=test_rot COCOTB_RESULTS_FILE="$out/none.xml" >"$out/build.log" 2>&1 || true
one() {
  local module=${1%%/*} test="" file=${1/\//.}
  if [ "$module" != "$1" ]; then test=${1#*/}; fi
  rm -f "$out/$seed/$file.xml"
  COCOTB_RESULTS_FILE="$out/$seed/$file.xml" COCOTB_TEST_MODULES=real_devices,$module COCOTB_TEST_FILTER=$test \
    PLUSARGS="+verilator+seed+$seed" timeout 3000 "${run[@]}" >"$out/$seed/$file.log" 2>&1 || true
}
for module in "${modules[@]}"; do
  while [ "$(jobs -rp | wc -l)" -ge "$jobs" ]; do wait -n || true; done
  one "$module" &
done
wait
python - "$out/$seed" "${modules[@]}" <<'EOF'
import json
import re
import sys
from pathlib import Path
import xml.etree.ElementTree as ET

def spi_target(log):
    """The length of chip select, as the chip reports it, may differ by one clock. All bits have to be right."""
    rows = [json.loads(row) for row in re.findall(r'SPI_ENVELOPE (\{.*\})', log)]
    # lead3_rise pulls chip select low 3 clocks before the first edge of SCK. That is one too few now, the others have 4.
    transfers = [row['recovery'] for row in rows] + [row['probe'] for row in rows if row['intent'] == 'STRICT' and row['case'] != 'lead3_rise']
    return len(rows) == 13 and all(ok or check == 'cs_ticks' and abs(t['event_delta_clocks'] - t['cs_duration_clocks']) <= 1
                                   for t in transfers for check, ok in t['check'].items())


# These tests expect an exact number of clocks. One more or less is right here, but nothing else may be wrong.
EXACT = {r'test_reaction_full_lane\.': lambda log, message: re.search(r'assert .*(Counter|\{7, 8, 9\})', message),
         r'test_spi_flash': lambda log, message: re.search(r"'longest': 4,.*assert 4 <= 3", message, re.S),
         r'test_envelope_spi\.': lambda log, message: spi_target(log)}
# Here uncertain inputs really are too much. docs/reports/INPUT_UNCERTAINTY.md says what works instead.
LIMITS = (r'test_envelope_spi\..*/case=1$'                      # chip select only 3 clocks before the first edge of SCK
          r'|test_capture_replay\.test_real_i2c_capture'        # one sample in 25 clocks: SDA and SCL often change in the same one
          r'|test_random_draw\.espi_reads_configuration')       # 2 clocks for each bit
out, passed, exact, limits, failed = Path(sys.argv[1]), 0, [], [], []
for module in sys.argv[2:]:
    path = out/f'{module.replace("/", ".")}.xml'
    if not path.exists():
        failed.append(f'{module}: no result')
        continue
    for case in ET.parse(path).iter('testcase'):
        name, wrong = f'{module.split("/")[0]}.{case.get("name")}', case.find('failure') if case.find('failure') is not None else case.find('error')
        if wrong is not None:
            if re.match(LIMITS, name):
                limits.append(name)
                continue
            known = next((p for n, p in EXACT.items() if re.match(n, name)), None)
            (exact if known and known(path.with_suffix('.log').read_text(), wrong.get('error_msg', '')) else failed).append(name)
        elif case.find('skipped') is None:
            passed += 1
print(*(f'one clock more or less: {n}' for n in exact), *(f'known limit: {n}' for n in limits), *(f'WRONG: {n}' for n in failed), sep='\n')
print(f'{passed} tests pass, {len(exact)} count a clock more or less, {len(limits)} show a known limit, {len(failed)} fail')
sys.exit(bool(failed))
EOF
