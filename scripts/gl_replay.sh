#!/usr/bin/env bash
# Play the 146 recordings of fpga/pynq-z2/recordings on the routed gates, without delays, in Verilator.
#
#   scripts/gl_replay.sh NETLIST LIBERTY [PATTERN]
#
# NETLIST  tt_submission/tt_um_tripwire.v      LIBERTY  a corner of the standard cells (only the functions are used)
# PATTERN  recordings to play, for instance 'chip.*'. Needs Yosys and Verilator. JOBS: how many at once.
# STARTS   what flip-flops, latches and memory hold at power-up: 0 all zeros, 1 all ones, 2, 3, ... random. Default: 2. With
#          STARTS='0 1 2 3', every recording is played four times.
# RECORDINGS  another folder of *.rpl.gz, for a chip whose recordings are not in the repository (scripts/record_replays.py OUT).
#
# The recordings are chip simulations of the Verilog, with the program loaded through the host pins. As a control, one
# recording with a changed output bit must be refused. Results: build/gl_replay/result.txt.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
[ -n "${VIRTUAL_ENV:-}" ] || source .venv/bin/activate
netlist=$(realpath "$1"); liberty=$(realpath "$2"); pattern=${3:-*}
jobs=${JOBS:-$(nproc)}
out="$PWD/build/gl_replay"
source=$(realpath "${RECORDINGS:-fpga/pynq-z2/recordings}")
macro=$(dirname "$(find macro -name 'RM_IHPSG13_1P_core_behavioral_bm_bist.v')")
rm -rf "$out"; mkdir -p "$out/recordings"
python scripts/netlist_functions.py "$netlist" "$liberty" "$out/gates.v"
verilator --cc --exe --build -O3 -CFLAGS -O2 -j "$jobs" --no-timing --top-module tt_um_tripwire -Wno-fatal -Wno-lint -Wno-style \
  -DFUNCTIONAL -Mdir "$out/obj" -o replay "$out/gates.v" "$macro/RM_IHPSG13_1P_512x16_c2_bm_bist.v" \
  "$macro/RM_IHPSG13_1P_core_behavioral_bm_bist.v" "$PWD/test_internal/gl_replay/replay.cpp" >"$out/build.log" 2>&1
for f in "$source"/$pattern.rpl.gz; do gzip -dc "$f" >"$out/recordings/$(basename "$f" .rpl.gz)"; done
cd "$out/recordings"
python - <<'EOF'
from pathlib import Path
first = min((p for p in Path('.').iterdir()), key=lambda p: p.stat().st_size)
data = bytearray(first.read_bytes())
words = [i for i in range(0, len(data), 8) if data[i + 5] >> 1 & 1]
data[words[len(words) // 2] + 2] ^= 1
Path('../control').write_bytes(data)
EOF
if "$out/obj/replay" "$out/control" >"$out/control.txt"; then echo "the control was not refused"; exit 1; fi
for start in ${STARTS:-2}; do ls -S | sed "s/$/ $start/"; done |
  xargs -P "$jobs" -L 1 sh -c 'START=$2 "$0" "$1"' "$out/obj/replay" >"$out/result.txt" || true
sort -o "$out/result.txt" "$out/result.txt"
python - "$out/result.txt" "$(($(ls | wc -l) * $(wc -w <<<"${STARTS:-2}")))" <<'EOF'
import sys
rows = [line.split() for line in open(sys.argv[1])]
same = [r for r in rows if r[3:] == ['same']]
for r in rows:
    if r not in same:
        print(*r)
print(f'{len(same)} of {sys.argv[2]} runs of recordings: the gates do the same as the Verilog. '
      f'{sum(int(r[1]) for r in rows):,} clocks, {sum(int(r[2]) for r in rows):,} compared. The control was refused.')
sys.exit(len(same) != int(sys.argv[2]))
EOF
