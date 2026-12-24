# Two new programs on the released RTL

## Scope set before implementation

The challenge uses TRIPWIRE v1.1.0 at
`a04661389a8c6cf2ca8123534ca801d7d2bfed6d`. Both interfaces appeared
in the firmware backlog and had no program in the release. This is
an in-team challenge against a fixed hardware design. The reference
inputs and expected wire behavior come from device documentation.

| Interface | Preselected demonstration |
| --- | --- |
| PDM MEMS microphone | Generate 64 clock pulses per host trigger at 1.25 or 2.5 MHz. Sample one microphone on the rising edge and deliver four raw 16-bit words in order. Retain the burst when the host waits until clocking finishes. No PCM conversion or streaming guarantee. [ST microphone interface](https://www.st.com/resource/en/application_note/an5027-interfacing-pdm-digital-microphones-using-stm32-mcus-and-mpus-stmicroelectronics.pdf) |
| BiSS-C encoder | Read a fixed-latency, point-to-point, unidirectional 18-bit position frame at 250 or 500 kHz. Preserve the two encoder status bits, validate the header, stop bit and inverted CRC-6, and reject a corrupt frame before the next read. The peer uses one ACK cell and a fixed timeout. Register access, variable ACK latency, cable compensation and electrical conformance are outside this profile. [BiSS interface](https://biss-interface.com/technology/biss-interface/) · [Analog Devices frame and CRC](https://www.analog.com/en/resources/app-notes/an-2636.html) |

The acceptance checks use a pad-driven peer and the host SPI interface.
They compare clock counts and periods, host outputs, fault responses and
successive transactions. Run the same test on Icarus and Verilator using
only the released RTL and macro inputs. The programs and tests may
change. The hardware inputs and generated encodings remain fixed.

## What the programs do

**PDM microphone capture** uses one lane and two pin units. A host EVENT
starts the clock generator. A linked receiver packs the sampled bits
MSB-first into words. Six reflex slots collect four words in the lane
registers before a five-instruction routine returns them to the host.
Send one request at a time and drain the four DATA words before sending
the next. The reference peer supplies a bitstream ready to sample when
clocking starts.

**BiSS-C encoder readout** clocks the encoder with one pin unit and
captures the falling-edge samples using a second. Four reflex slots
collect the two raw words. A routine checks the fixed header and STOP,
undoes the checksum inversion, and computes the CRC remainder over the
received data and status. A valid response yields two DATA tokens.
The first holds position bits 15:0. Bits 3:0 of the second hold nE, nW,
and position bits 17:16 in that order. ERR 1 means framing and ERR 2
means CRC. The example issues a 40 µs clock gap command between frames.
The test models a 25 µs encoder timeout and sends each request after the
previous response. The compiler reports maximum routine paths of 10
instructions for clock setup and 270 for validation.

The verification harness checks both clock edges and exact half-periods,
samples the driven data on those same edges, and reads replies through
host SPI after the waveform is complete. At each PDM rate it checks two
bursts, including all-zero and all-one words plus asymmetric words to
detect bit or word reordering. At each BiSS-C rate it checks valid
positions and status, one flipped checksum bit, a wrong STOP bit, and
a valid read after those faults. Python computes the fixture checksum
using polynomial long division. The firmware uses a serial remainder
loop on the captured bits.

## Results

| Check | RTL Icarus 12.0 | RTL Verilator 5.049 | Submitted netlist Icarus 13 |
| --- | --- | --- | --- |
| PDM at 1.25 and 2.5 MHz | 2 passed | 2 passed | 2 passed |
| BiSS-C at 250 and 500 kHz | 2 passed | 2 passed | 2 passed |

The runs used cocotb 2.0.1. Each ran 277,994 simulated chip clocks
with no failures or skips. The compiler and routine-service regression
also passed 86 tests. The checked-out RTL, macros, physical config,
spec and generated encodings matched the release.

## Reproduce

Run from the checkout with the project venv active and Icarus and
Verilator available. Cocotb 2.0.1 needs Verilator 5.036 or newer. Use a
fresh build path to select inputs from the release tag explicitly.

```sh
frozen="$PWD/build/frozen-rtl-challenge"
mkdir -p "$frozen"
git archive v1.1.0 src macro | tar -x -C "$frozen"
for sim in icarus verilator; do
  make -C test_internal/chip SIM="$sim" \
    VERILATOR_BIN_DIR="$HOME/oss-cad-suite/bin" \
    COCOTB_TEST_MODULES=test_frozen_rtl_challenge \
    SRC_DIR="$frozen/src" \
    MACRO_DIR="$frozen/macro/RM_IHPSG13_1P_512x16_c2_bm_bist" \
    SIM_BUILD="$frozen/$sim" COCOTB_RESULTS_FILE="$frozen/$sim.xml" || exit 1
done
```

| Source | SHA-256 |
| --- | --- |
| [PDM firmware](../../programs/pdm_mic_capture.trw) | `b93a22357795b816fe76a0ac90abb627fb6092285fefda5d1513f03191012fb4` |
| [BiSS-C firmware](../../programs/biss_c_encoder_read.trw) | `5b9b632586854f4e872d69848f2b347f018ebe11004841e2941d0a91deffbd84` |
| [Challenge test](../../test_internal/chip/test_frozen_rtl_challenge.py) | `c8ae77f9ff17f7194d1c54b7f7c81a72f7edf7c2632fa3dc8314b4fccce590f7` |

### Submitted netlist replay

The gate replay used the unmodified Tiny Tapeout `tt_submission` netlist
from [run 51475890189](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189).
Its SHA-256 is
`00f1e03fbb3b81d0828894f39eea6916e0af812ca094cb048ec1dcb652c7a4bd`.
The IHP cell models came from the artifact's PDK revision
`e73adb4045731ddec21634146d536380057f6a26`. The same four cases used
the Tiny Tapeout top and the gate-level harness, with the released SRAM
functional models. The test observed the same clock counts, data and
error responses as the RTL runs.
[Artifact checksums](../reviewer-kit/v1.1.0-artifacts.sha256) ·
[Reviewer replay command](../reviewer-kit/README.md#replay-the-new-firmware-on-the-submitted-netlist)

The test harness, compiler and generated encodings started from
`e63a18288e019a5f39670f7afb87aa32e932ad25`. The release input snapshot
and the test sources are separate. The gate run was functional and
used no SDF annotation. Real microphones and encoders, external line
interfaces, and post-layout timing for these new workloads remain
untested.
