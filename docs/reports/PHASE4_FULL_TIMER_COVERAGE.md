# Full-unit timer boundary traffic

Seven native FULL=1 cases pass on both Icarus and baseline-matching Verilator:
four carrier waveforms and three long pulse-prefix/restart checks. Carrier
encodings FFFFFF/AAAAAA/555555/000200 use exact P-G26 edge calculations with an
explicit idle command. The minimum carrier exercises repeated real edges;
large carriers check the initial hold. Pulse T1/T2=4095/4094/2730 with PRESC=255
check every initial pad clock, then explicit configuration restart to idle.
The long pulse's final edge/duration is outside this finite prefix test.

Both simulators check 374 pad observations and eleven exact native command takes
across seven cases, with no RX publications, late or overrun. Verilator reuses
the unchanged already-compiled native FULL=1 coverage bench but starts a fresh
simulation with new modules, collectors and XML; original raw data is preserved.

| Original full-component zero accounting | Count |
|---|---:|
| Config / RX words / pads / RX lengths observations | 983 |
| Additional timer traffic observations | 104 |
| Separate source explanations | 36 |
| Remaining unresolved | 350 |
| Original zero directions | 1,473 |

The new run alone hits 524 original zeros; only 104 are additional to the prior
union. New additional directions include carrier/pulse tick state and native
prescaler paths. The exact native inventory remains 7,426. Every original
counter and denominator is retained, with no chip/per-instance transfer.

The [receipt](phase4_full_timer_coverage.json) binds fourteen collectors, two
passing seven-case XMLs, source hashes, matching tool, original/prior/new raw
coverage and prior accepted review. Twelve checker tests reject incomplete/wrong
settings, commands, types, source inventories, changed IDs, wildcard credit and
double accounting. Raw output stays ignored in `build/phase4-full-timers/`.
These are finite component checks, not complete long-period timing, protocol
conformance, physical timing or the complete coverage gate. Separate functional
CI includes them; new work still needs publication and fresh remote CI.
