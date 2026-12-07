# Conditional cold I2C first read byte

December 7, 2026. Local evidence; unpublished and not fresh remote CI.
Phase 4 remains **3/9**. This closes an initial read-byte composition step,
not the program-proof gate or whole I2C conformance.

The actual compiled L0, full channel fabric, native U0 RX/TX and native guard
now carry START/address through address ACK and all eight bits of the initial
cached `FF` response, including data-tail release. The L1 boundary uses the
separately proved cold-cache interface reduction; later boundary outputs remain
unrestricted. Native RX does not publish the target's own ACK or read data.
The first-ACK assertions retain their original endpoint while the native graph
continues into the data byte.

## Evidence

[Proof receipt](phase4_i2c_first_read_byte.json) binds 76 sources/dependencies.
[Independent wire review](phase4_i2c_first_read_byte_wire_review.json) binds the
native VCDs, parser, decoder and proof receipt. Raw jobs remain ignored under
`build/formal_i2c_first_read_byte/`.

- Unbounded k-induction safety: PASS, 62 seconds in the completed SBY log.
  Address and admissible pauses remain symbolic.
- Read A1, write A0 and nonmatching A2 covers: PASS in 89.226, 50.895 and
  50.830 seconds, at steps 204, 141 and 141. Covers use separate fixed
  admissible schedules/addresses. The aggregate is a manifest, not a solver log.
- Wrong final read bit, publication of own read data, and seven-bit transmission:
  each produces an actual FAIL/VCD, in 203.666, 208.829 and 76.562 seconds.
  These fault searches use the admissible read-A1 schedule; safety remains
  symbolic. Suppression of ACK itself is separately checked by the accepted
  first-ACK controls.
- Independent wire decoding checks one START, address A1, ACK=0, eight ones,
  read value 255, data-tail release, commands DATA0/DATA70FF and exactly two
  native RX publications. Write/nonmatch covers retain ACK-only endpoints.

A runtime interruption happened after safety had completed. Strict checkpoint
recovery verified the saved SBY configuration, all 20 declared RTL/ROM snapshots,
status, successful solver footer, induction marker and hashes before reusing
that completed stage. No interrupted stage was accepted. Separate cover jobs
and immediate stage receipts now avoid repeating completed solver work.

## Premises and remaining work

Static configuration/owners, no reset during the accepted prefix, START hold
at least 40 internal clocks, SCL high/low at least four clocks and final address
high at least 13 clocks. Safety allows arbitrary address and admissible pauses.
This uses direct guard feedback, without the full four-unit pad-owner mux.
The response is the initial cached `FF`, not arbitrary later SRAM data.

The theorem ends after eight sampled data bits and release, **before controller
ACK/NACK**. Controller responses, subsequent bytes, queued responses, later SRAM
operations, warm/repeated transactions and recovery remain open. Neither
`native_wire_rx_composed` nor `later_transaction_memory_composed` is promoted.
No whole-design, physical timing or silicon claim follows.

Earlier unaccepted drafts incorrectly demanded a driven-high internal output
for an open-drain one and constrained unused lane/guard state. The corrected
monitor checks released SDA, only used flag bits and the active idle contract.
The wire-byte oracle was retained; rejected drafts/logs stay in ignored scratch.

## Reproduce

```sh
source .venv/bin/activate
export PATH="$PATH:$HOME/oss-cad-suite/bin"
python scripts/formal_i2c_first_read_byte.py
python scripts/ci/phase4_i2c_read_byte_witness.py
```

Use the formal workflow's pinned OSS CAD Suite. Our separate formal workflow
now runs both commands and uploads their raw evidence. Publication and fresh
remote CI are still required.
