# Physical baseline and integration status

The published ASIC baseline is the [v1.1.0 release](https://github.com/Kanishk234/protocol-emulator-asic/releases/tag/v1.1.0)
at `a0466138`. All four jobs of its [official ASIC run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51475890189) passed.
The earlier [v1.0 qualification](reports/PHASE6_RELEASE_CANDIDATE.md)
is at `6e0462ef`. The [physical design guide](guides/physical-design.md) links to
the release artifacts and implementation settings.

## Earlier integration baseline

The following measurements describe the Phase 3 integration. The
original input references and tool revisions are retained for replay.

The integrated core and project configuration match all 36 physical inputs of
[official GDS run 47200778860](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47200778860),
qualified at source `54ec314f8b08c7b85f0653ef452b070ef75a6fa3`. The official
GDS, precheck, gate-level test and viewer jobs passed. The [main official run 47246278170](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278170) also passes all four jobs. [Its acceptance receipt](reports/phase3_main_official_green_47246278170.json) records zero required violations, routing 1h22m15s and successful read-only extracted timing audit 47268837447. Current-source protocol/showcase replays 47269784566/47269784558 now pass 22/22 and 28/28 with zero selected failures/skips. Exact software/model/netlist input hashes are verified. The complete unit run 47270260626 now passes Python, Icarus and Verilator. All required CI is green at validated main `6f9c4aa`; Phase 3 closes on that evidence. The closing documentation publication leaves physical inputs unchanged.

| Measurement | Qualified main result |
|---|---:|
| Slow functional setup reserve | +0.359268 ns |
| Fast hold slack | +0.146526906 ns |
| Aggregate setup worst slack | 0 ns; positive reserve is measured separately |
| Timing, electrical, power-grid, routing/KLayout DRC, antenna and LVS violations | 0 |
| Raw Magic abstract overlaps | 0; full Magic DRC remains excluded by D-185 |
| Full protocol replay | Main source: 22/22 passed, no failures/skips |
| Additional Phase 3 showcases | Main source: 28/28 passed, no selected failures/skips |

The [current input manifest](reports/phase3_integrated_physical_manifest.json)
binds the exact source/configuration to official, extracted-timing and routed
replay evidence. D-196 changes only the SRAM LEF selection, using four
GDS-checked empty obstruction apertures; vendor GDS and all final gates remain
unchanged. Historical qualification records below are preserved.

Toolchain: LibreLane 3.1.0.dev8, CMOS5L PDK
`e73adb4045731ddec21634146d536380057f6a26`, support-tools
`53ac72e47ea11d042505263ca35e0a7683d12a86`, official action
`c3bc88b5690120c76e1dbd802544452cd36fa40c`. These upstream references were
rechecked before integration. They are evidence for the completed run, not a
guarantee that external references will never change.

The corresponding Basys 3 implementation passes internal 50 MHz timing with
+3.157 ns setup and +0.037 ns hold, zero routing errors and zero DRC findings.
[FPGA receipt](reports/phase3_final_basys3_result.json). FPGA storage
substitutions, external Pmod timing and the absence of real-board testing
remain explicit.

# Historical Phase 2 baseline

Phase 2 completed on the full design: **8×4 CMOS5L tiles, two reflex lanes, four timed pin units, 512×16 SRAM, 20 ns clock period**.

[Official run 44189196098](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44189196098) built source `e19556e1df1e2f87d4c195af618adb67a8063852`. GDS, precheck (10/10), gate-level tests (3/3), and viewer succeeded. The exact final netlist also passed the complete 22-case protocol replay in run 44123392388. Closure CI on 7f3ae9a passed unit, test, lint and docs.

| Measurement | Qualified result |
|---|---:|
| Slow functional setup reserve | +0.163304 ns |
| Fast hold slack | +0.150773287 ns |
| Aggregate setup worst slack | 0 ns (not a positive reserve measurement) |
| Final route / KLayout / LVS / antenna violations | 0 |
| Timing / electrical violations | 0 |

D-185 explicitly excludes unsupported SRAM Magic DRC and abstract overlap fatality. Ten reviewed abstract overlap markers remain. **Raw Magic zero is not claimed.** Full-GDS CMOS5L KLayout DRC must pass with zero violations.

The GDS job took 2 h 58 min 43 s; the full workflow took 3 h 7 min 50 s. This is historical evidence, not a runtime guarantee.

| Artifact | SHA-256 |
|---|---|
| Final netlist | `537f41adee4320df81a0b7e907f011510cc578ab3c2a17105e00a80e0bacbcc9` |
| GDS | `2a16d4e6d8dc12d60ce355153b3e4c30fc58cdc7610dafe895a3224b299f28f8` |
| Routed ODB | `357f01366aea053ca83db4b035625033424378aecc5ff17addaf4711421b00d4` |

Toolchain: LibreLane 3.1.0.dev4; CMOS5L PDK 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008; Tiny Tapeout Icarus 13. Macro source provenance remains the revision documented in macro/; it is distinct from the signoff PDK revision.

[Detailed official evidence](reports/PHASE2_OFFICIAL_GREEN_44189196098.md) · [Warning review and limitations](reports/PHASE2_WARNING_REVIEW_44189196098.md) · [Phase 2 summary](summaries/PHASE2.md) · [Viewer](https://kanishk234.github.io/protocol-emulator-asic/)

This cleanup preserves the qualified hardware, constraints, generated encodings and official workflow jobs. Future hardware changes require fresh qualification. Simulation is not real-hardware validation; USB/Ethernet support is not claimed.
