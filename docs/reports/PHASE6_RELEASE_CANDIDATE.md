# Phase 6 release candidate

The published release was qualified on `6e0462ef638a9b71ce2654dbfc71efd7b75bc7e1`.
The Phase 5 closeout passed all seven workflows on this revision.

## Release qualification

| Workflow | Manual result |
| --- | --- |
| Top-port RTL tests | [Passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987925329) |
| Datasheet | [Passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987931040) |
| Lint | [Passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987936178) |
| Unit | [Passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987940340) |
| Formal | [Passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987944662) |
| Official GDS, precheck, GL test and viewer | [All passed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987834801) |
| Template iCE40 FPGA | [Failed](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987840060). D-022 selects the full Basys 3 build as the FPGA qualification. The candidate Basys 3 build passed. |

The official submission artifact's `commit_id.json` matches the exact
candidate. Both live Pages layouts match the downloaded candidate
artifacts byte for byte.

| Pages file | SHA-256 |
| --- | --- |
| [GDS](https://kanishk234.github.io/protocol-emulator-asic/tinytapeout.gds) | `220a4325342b3fdc27c3609ec4b85574e6dc5a49b0b183e1cf336124b941d7c0` |
| [OAS](https://kanishk234.github.io/protocol-emulator-asic/tinytapeout.oas) | `79a5f0e05f7e87caca7953be153848a45a514c13848d25683afd95e934639969` |

## Source and hygiene

The fresh WSL clone compiled `programs/uart.trw` with a newly created
project venv. All eight independent UART model cases passed. The
standalone RTL UART check passed at all three rates with 1 case passed,
zero failures and zero skips. The full `scripts/check_all.sh` finished with `check_all: PASS`.
The first invocation missed Yosys because the command
launcher omitted the README-linked OSS CAD Suite PATH export. The
corrected invocation follows the linked environment instructions.

The repository audit passed, including generated sources, matching
qualified inputs, official workflows, documentation links and both
vendored verification packages. The root Apache 2.0 license, README
credits, SRAM license and provenance, and the vendor COPYING and
provenance files are present. The official docs run validated
`info.yaml`. Targeted scans of tracked filenames and content found
zero common credential patterns.

## Release and submission

The downloaded candidate submission artifact and PDF, the candidate
verification report, and the tracked demo figures are staged with
checksums in private scratch. The tag and release are published as
documented below. Jane Street's public announcement still describes
the final submission form as forthcoming.

## Full-design FPGA result

Vivado 2025.2 completed the candidate build and wrote the Basys 3
bitstream. The 20 ns constraint met +2.791 ns setup and +0.059 ns hold.
All 12,189 nets routed with zero routing errors. The bitstream SHA-256
is `df6c637759b1454323f7375f21b681035c7262d5097907f14bfe9e6ed2a6fec9`.
This is a build and timing result. Board interoperability is a separate
Phase 7A activity.

The full regression passed 1,271 Python tests, 55 internal chip cases,
both independent I2C peer cases and all earlier suites. The separate
fresh-clone result is recorded below.

## Published release

[`v1.0`](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.0)
was published on December 22, 2026. The tag resolves to
`6e0462ef638a9b71ce2654dbfc71efd7b75bc7e1`.
Downloaded the public release assets and verified the checksum file
byte for byte and all four payload hashes against it. The releases
page contains the Tiny Tapeout submission ZIP, datasheet, verification
report, demo ZIP and SHA-256 manifest. Competition submission remains open.

## Independent reproduction

On December 22 the second computer reproduced `v1.0` at
`6e0462ef638a9b71ce2654dbfc71efd7b75bc7e1` in a fresh clone using a
fresh AI session. The user clarified that the account was shared
with earlier work and the computer was separate from the original
qualification machine. The second computer already had OSS CAD Suite
installed.

The second full run passed 1,271 Python and 302 cocotb tests, with
zero skips and no source edits. UART compiled to the same SHA-256
as the first computer and passed model and top-port RTL checks.
The first run failed because a local sigrok wrapper overrode
`SIGROKDECODE_DIR`. Correcting that wrapper resolved the failure.

The report used private tool wrappers to install Icarus and sigrok
without sudo. This is a successful independent clean-clone
reproduction with a setup caveat. The README-only wording stays
open. The report also records first-run network access, roughly
59 minutes on the test machine, and a 12 GB waveform.
