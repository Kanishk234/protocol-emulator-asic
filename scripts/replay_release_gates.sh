#!/usr/bin/env bash
# Verify the v1.1.0 Tiny Tapeout artifact and replay the two late firmware profiles.
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: $0 <tt_submission directory>" >&2
    exit 2
fi

root="$(cd "$(dirname "$0")/.." && pwd)"
submission="$(cd "$1" && pwd)"
manifest="$root/docs/reviewer-kit/v1.1.0-artifacts.sha256"
(cd "$submission" && sha256sum --check "$manifest")

source "$root/.venv/bin/activate"
cd "$root"
work="$root/build/reviewer-release-v1.1.0"
pdk="$work/pdk"
pdk_rev=e73adb4045731ddec21634146d536380057f6a26
cell_path=ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/verilog
upstream="https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$pdk_rev/$cell_path"
mkdir -p "$pdk/$cell_path"

fetch_verified() {
    local url="$1" output="$2" hash="$3"
    if ! printf '%s  %s\n' "$hash" "$output" | sha256sum --check --status 2>/dev/null; then
        curl --fail --silent --show-error --location --retry 2 "$url" -o "$output.part"
        printf '%s  %s\n' "$hash" "$output.part" | sha256sum --check
        mv "$output.part" "$output"
    fi
}

fetch_verified "$upstream/sg13cmos5l_stdcell.v" \
    "$pdk/$cell_path/sg13cmos5l_stdcell.v" \
    485945f1b167daa68354548f46c95bdbff7d931516fc5b4edd47f2e2cd555735
fetch_verified "$upstream/sg13cmos5l_udp.v" \
    "$pdk/$cell_path/sg13cmos5l_udp.v" \
    5491a3edf7468792b5222e7abe057e0583a407c01b2086d4fd44a55b6cf88055
fetch_verified "https://github.com/TinyTapeout/iverilog/releases/download/v13.0/iverilog_13.0-1_amd64.deb" \
    "$work/iverilog13.deb" \
    888bca6b06289ea8b55368d43db38dc88932938319ab40d45a763ce5114e8505

# Use the pinned package, including the cell timing-check support it ships.
dpkg-deb -x "$work/iverilog13.deb" "$work/iverilog13"
iv="$work/iverilog13/usr"
run="$(mktemp -d "$work/gate-replay.XXXXXX")"
export IVERILOG_VPI_MODULE_PATH="$iv/lib/ivl"
export COMPILE_ARGS="-B $iv/lib/ivl -DFUNCTIONAL -DGL_TEST -DSIM"
unset COCOTB_TESTCASE COCOTB_TEST_FILTER COCOTB_RESOLVE_X TESTCASE

make -C test_internal/chip SIM=icarus GATES=yes ICARUS_BIN_DIR="$iv/bin" \
    NETLIST="$submission/tt_um_tripwire.v" PDK_ROOT="$pdk" \
    COCOTB_TEST_MODULES=test_frozen_rtl_challenge \
    SIM_BUILD="$run/sim" COCOTB_RESULTS_FILE="$run/results.xml"

python - "$run/results.xml" <<'PY'
import sys
import xml.etree.ElementTree as ET

expected = {
    "pdm_microphone_bursts/period=40",
    "pdm_microphone_bursts/period=20",
    "biss_c_position_checks_framing_and_crc/period=200",
    "biss_c_position_checks_framing_and_crc/period=100",
}
cases = ET.parse(sys.argv[1]).findall(".//testcase")
if len(cases) != len(expected) or {case.attrib["name"] for case in cases} != expected:
    raise SystemExit("Unexpected release replay test inventory.")
if any(case.find(kind) is not None for case in cases for kind in ("failure", "error", "skipped")):
    raise SystemExit("The release replay reported a failure or skipped case.")
print(f"{len(cases)}/{len(expected)} gate-level cases passed. Results in {sys.argv[1]}")
PY
