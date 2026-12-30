#!/usr/bin/env bash
# Run the program tests and the rule tests of the model with the Verilog chip behind the model.
# The pads are compared after every clock, registers and channels after every sixteenth.
#
#   scripts/programs_on_rtl.sh [pytest arguments]      default: tools/kernels/tests without the slow ones, and tools/tripsim/tests
#
# See test_internal/programs_on_rtl/rtl_behind_model.py. Needs Verilator and the project venv.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv/bin/activate
here=test_internal/programs_on_rtl
out="$PWD/build/programs_on_rtl"
macro=macro/RM_IHPSG13_1P_512x16_c2_bm_bist
rm -rf "$out/report"
mkdir -p "$out/report"

sources=$(grep -oE '^  - (trw_|tt_um)[a-z0-9_]*\.v' info.yaml | sed 's/^  - //' | grep -v trw_spi.v)
# shellcheck disable=SC2086  # a list of file names
verilator --cc --build -O3 -j "$(nproc)" --top-module tb_l2 --no-timing -DFUNCTIONAL -Isrc \
  -Wno-fatal -Wno-lint -Wno-style -CFLAGS "-O2 -fPIC" --Mdir "$out/obj" \
  $(printf 'src/%s ' $sources) $macro/*.v $here/pokes.vlt $here/any_host.v test_internal/l2/tb_l2.v >"$out/build.log" 2>&1 \
  || { tail -n 20 "$out/build.log"; exit 1; }
root=$(verilator --getenv VERILATOR_ROOT)
g++ -O2 -fPIC -shared -std=c++17 -I"$out/obj" -I"$root/include" -I"$root/include/vltstd" $here/chip.cpp \
  "$out"/obj/*.a -lpthread -o "$out/librtl.so"

export RTL_LIBRARY="$out/librtl.so" RTL_REPORT="$out/report" PYTHONPATH="$here:tools:test_internal/l2"
if [ $# -eq 0 ]; then
  set -- -m 'not slow' -n auto tools/kernels/tests tools/tripsim/tests
fi
status=0
python -m pytest -q -p rtl_behind_model "$@" || status=$?
python - "$out" <<'EOF'
from collections import Counter
import json
from pathlib import Path
import sys
out = Path(sys.argv[1])
compared, programs = Counter(), Counter()
for path in (out/'report').glob('*.json'):
    data = json.loads(path.read_text())
    compared.update(data['compared'])
    programs.update(data['programs'])
every = {p.stem for p in Path('programs').glob('*.trw')}
missing = sorted(every - set(programs))
(out/'result.json').write_text(json.dumps(dict(compared=compared, programs=programs, not_run=missing), indent=1, sort_keys=True))
print(f'{len(every) - len(missing)} of {len(every)} programs ran on the Verilog, {dict(compared)}')
if missing:
    print('not run here:', ' '.join(missing))
EOF
exit $status
