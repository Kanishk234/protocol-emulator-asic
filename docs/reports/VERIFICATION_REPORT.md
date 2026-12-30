# TRIPWIRE verification report for v1.0

This is the report for the older chip v1.0, kept for its numbers. For the submitted chip, v1.1.0, read
[Verification of v1.1.0, claim by claim](VERIFICATION_CLOSEOUT.md).

This report summarizes the v1.0 verification campaign, starting from
the RTL freeze at `ac0f660e`. We checked firmware behavior at the chip
pins and compared model and RTL while one small receive program ran for
100 million clock steps. Each
result below links to the source revision and scope it covers.
[v1.0 qualification record](PHASE6_RELEASE_CANDIDATE.md) ·
[Current hardware release evidence](../SUBMISSION.md#evidence-for-the-release)

## Methods and independence

The simulator and RTL follow the architecture and generated encoding
specification. Protocol peers run independently of TRIPWIRE firmware.
Whole-chip tests configure the chip over host SPI, drive its pins and
check payloads and timing at the pads. Sigrok decodes the supplied digital
captures. Formal jobs constrain the environment explicitly and include
reachability checks and fault controls where documented.

| Layer | Accepted evidence |
| --- | --- |
| Static and simulation | Same-revision lint, unit, top-port and formal CI pass. Reviewed functional coverage includes 58 passing jobs and the exact I2C and SPI protocol fixtures. [Freeze receipt](phase4_freeze_official_ac0f660e.json) · [Coverage receipt](phase4_coverage_closure.json) |
| Lockstep | One receive program with two instructions ran in twenty five-million-clock shards with random UART bytes and no difference. This covers the receive path, not the instruction set, and the RTL of December 4 (`3cf28714`), not v1.0. [Receipt](phase4_lockstep_100m.json) · [Random programs on v1.1.0](RANDOM_LOCKSTEP.md) |
| Code coverage | 991 of 994 source lines exercised. The other three lines are explained. All 586 originally open directions in the whole-chip toggle ledger are accounted for. [Line coverage](phase4_line_coverage_3b581f28.json) · [Toggle ledger](phase4_combined_exact_toggle_receipt.json) |
| Protocols | Routed simulation checks selected roles, rates and recovery cases. [Support matrix](../guides/protocols.md) · [Reviewed Phase 4 matrix](PHASE4_PROTOCOL_MATRIX_AUDIT.md) |
| Formal | The declared pad reaction property has bounded and unbounded components. Native isolation depends on the matching input, output release, SRAM and timing premises. L5b results for I2C, UART and SPI retain their individual horizons and assumptions. [Reaction and isolation](phase4_reaction_isolation_acceptance.json) · [L5b](phase4_l5b_combined_ci_1412f52b.json) |
| Physical | Official GDS, gate-level smoke tests, precheck and viewer passed. The Basys 3 build also routed and met the internal 50 MHz clock constraint. [Freeze report](PHASE4_FREEZE_AC0F660E.md) |

## Tolerance sweeps

The [source-bound results](phase5_impairments.json) retain each sampled
point. The plots describe the 50 MHz digital model under one impairment
at a time. Open-drain rise is modeled as a programmable delay before
the resolved digital line becomes high. The results do not establish
an analog margin or a continuous guarantee between sampled settings.

- [UART RX](demo/phase5-uart-tolerance.png) exercises clock mismatch, alternating edge jitter and an idle pulse.
- [SPI target](demo/phase5-spi-tolerance.png) exercises alternating half-period jitter on a mode-0 exchange.
- [I2C target](demo/phase5-i2c-tolerance.png) checks read/write/ACK behavior with delayed SCL and SDA rises at the tested rate.
- [1-Wire](demo/phase5-onewire-tolerance.png) checks presence and an eight-byte ROM response with delayed digital rises.

To rerun the sweeps and render the measured points from the project venv
with matplotlib installed:

```sh
PYTHONPATH=tools python tools/phase5_impairments.py /tmp/tripwire-impairments.json
python tools/phase5_plot_impairments.py /tmp/tripwire-impairments.json docs/reports/demo
```

UART drift passed from −40,000 through +50,000 ppm among the sampled
settings. Positive means a longer bit, so the sender may be 5% too slow or
4% too fast. Alternating UART edge jitter passed through 12 clocks and first
failed at 14. The 5-clock idle glitch was the smallest nonzero pulse
tested and failed the selected oracle. SPI passed all sampled points
through 11 clocks of alternating half-period jitter. I2C passed all
sampled digital rise delays through 50 clocks. The 1-Wire ROM check
passed through 400 clocks and failed at 800.

## Mutation and annotated gate-level replay

The Phase 5 mutation runner compares each mutated test inventory against
the corresponding passing baseline. Only a test failure with the same
inventory earns detection credit. An obsolete edit, build failure or
timeout is recorded separately. The campaign detected 15/15 lane faults, 10/10 channel and
fabric faults, and 87/87 pin faults. A directed selector test and
focused pin reruns resolve the initial survivors. [Mutation report](PHASE5_MUTATION.md)

Update, December 26: six short programs now run on the released gates with
their real delays. [Report](GATE_DELAYS.md). The text below is the state of
Phase 5.

The full typical-corner timing replay remained unverified. Icarus
applied all 95,055 interconnect paths and then stopped at a vector
SRAM timing arc. CVC read the entire official file and reported
unmatched SRAM output paths and timing checks. Phase 5 accepted the
documented absence of a qualifying run. Official functional
gate-level tests and static timing signoff passed.
[Replay audit and disposition](PHASE5_SDF_REPLAY.md)

## Check IDs, bug ledger, and limitations

Run `python tools/vplan_status.py` to audit all explicit verification
IDs against their linked evidence or scope explanation. The output
distinguishes accepted, partial and open entries. The [bug ledger](../BUGS.md)
contains 156 numbered historical entries and additional dated
investigations. It records issues found in specifications, models,
firmware and RTL, as well as failures in simulators, proof harnesses,
CI and physical-design tooling. Entries name the detecting test or tool
and retain follow-up checks where available.
The [claims ledger](../CLAIMS.md) gives statement-level scope.

Codex contributed test development, receipt review, and evidence
reconciliation. Simulator outcomes, independent oracles, fault controls,
formal logs and source hashes provide the evidence. Tool assistance
does not constitute an independent oracle.

Version 1.1 has since [run on a PYNQ-Z2 board](../../fpga/pynq-z2/RESULTS.md).
No fabricated ASIC results are available. The Basys 3 receipt describes implementation and timing, while digital simulation
does not characterize electrical rise times, analog effects or universal
protocol interoperability.
