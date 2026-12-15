# Opt-in digital gaps, version 1

This is a private extension of the verification kit, not a change to the chip,
stock runner, default unit discovery, or CI. With no arguments, the entry point
prints a machine-readable plan and runs nothing.

```sh
python3 -B test_internal/verification_kit/digital_gaps.py
python3 -B test_internal/verification_kit/digital_gaps.py run \
  --repo /absolute/path/to/exact-logical-checkout \
  --out /absolute/private/new-output-directory \
  --venv /absolute/path/to/qualified-venv \
  --icarus-bin /absolute/path/to/qualified/icarus/bin \
  --ivl /absolute/path/to/icarus/ivl \
  --sigrok /absolute/path/to/qualified/sigrok-launcher
```

The actual verified tool path is the isolated cloud set: Icarus 12, Python
3.11.18, cocotb 2.0.1, local sigrok launcher for UART/SPI. No installs are
performed. The guide above describes that environment, not a guarantee of
native, Windows, other Linux, or arbitrary tool-version portability. Select an
explicit single lane with `--lane mixed|warm-i2c|sram-return`. Sigrok is only
required for mixed. The design source is the separate, unchanged logical commit
`8d2a95c3ae624690077c06562ee2ba42d78a7b0b`. It must be clean and match the
pinned Git tree. Each lane gets a separate mirror checked against all 852
tracked blobs, with only its named fixture copied to the mirror or run directory.
The fixture files live alongside this command for packaging only.

| Lane | Exact scoped witness | Wall cap |
| --- | --- | --- |
| mixed | Concurrent UART+SPI input; held host-output tokens, overrun/drop, recovery. Each of three observed pad-trace epochs has 192 clocks of overlap and independent UART/SPI decodes. Uses the internal chip wrapper and drives/observes external chip interfaces. | 75 s simulator + 70 s independent decoder |
| warm-i2c | Tiny Tapeout RTL top: warm reset during SDA-owned guarded ACK; no stale host token, old address NACK and new write/read success. | 100 s |
| sram-return | Tiny Tapeout RTL top: five named writes and externally checked lane ST→LD→HOST_OUT; suppressed ST control; separate pending-event/reset check, no SRAM retention assumption. | 100 s |

Runs are serial, stop at the first non-pass, and never silently skip. The cap
applies per child, not an overall delivery promise. The 128 MiB ceiling is per
generated file. Use a private disposable output location; it may contain large
FST/VCD/JSON raw traces. Do not commit or distribute those files.

The machine-readable report gives the exact individual admission seal alias,
fresh XML hash, named/ordered cases and times, simulator exit and run log hash.
It fails closed on missing, malformed, duplicate, stale or cross-lane evidence.
For mixed it also requires the independent decoder to exit cleanly and the
original named ledger and trace/decode outputs to be present. A child timeout,
nonzero failure, malformed receipt, or blocked prerequisite is not a PASS.

These are four named functional RTL cases. They do not establish SRAM retention,
formal equivalence, whole-design timing, official 100M lockstep, physical
signoff, or power. The individually approved source runs and the separate
integrated replay are different evidence; do not interchange their receipts.
