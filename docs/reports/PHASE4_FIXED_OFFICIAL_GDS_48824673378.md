# Combined RX/BITSYNC official GDS success

Official [48824673378](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48824673378)
at `7c75db9e36ae4ebc82633bd25b990f7ed64a2b21` on `fix/bs-flag-current`
passes all four jobs: gds, precheck, gl_test and viewer. The GDS job took
8,270 seconds (2 h 17 min 50 s), below six hours. Physical settings, constraints
and official workflow are unchanged. The earlier RX-only setup failure remains
historical evidence, not the current result.

The [source-bound receipt](phase4_fixed_official_green_48824673378.json)
checks all 36 physical input hashes against the exact clean candidate worktree,
25 artifact source files, submission/run metadata and extracted artifact hashes.
Reported setup/hold violation counts, final route/KLayout/LVS/antenna/power-grid
and slew/cap/fanout counts are zero under the existing reviewed signoff policy.
Fast hold is +0.129576353315 ns. Generic setup WS is zero and is not a measured
functional setup reserve.

Final metrics CSV row: `design__instance__area,1198260`. This is summed instance
area in square micrometres including filler, not die area or logic-only area.
PDK revision is `e73adb4045731ddec21634146d536380057f6a26`; LibreLane is3.1.0rc1.
Functional gate simulation has no SDF; no silicon claim is made.

Further cloud checks bind this exact official source/netlist: read-only
extracted timing audit48864969178, protocol replay48864973874 (22 tests),
and showcase replay48864979614 (28 tests). Timing audit now PASS: independently verified all three report hashes, parsed
functional slack and exact extracted-input binding. Slow reserve+1.104056ns,
typ+7.908010ns, fast+11.621892ns. [Timing receipt](phase4_fixed_timing_48824673378.json).
Protocol48864973874 now passes22/22; independently reaggregated raw XML and
receipts match the cloud summary and exact official source/netlist/model identity.
[Protocol receipt](phase4_fixed_protocol_replay_48864973874.json).
Showcase48864979614 now passes28/28; independent XML/receipt reaggregation,
identical four-model/decoder/netlist/source and209 software hashes match.
[Showcase receipt](phase4_fixed_showcase_replay_48864979614.json).
Strict integrated manifest and repo_audit PASS on the combined-source branch
checkpointd14ee188, whose hardware remains7c75db9e.
[Qualification receipt](phase4_fixed_candidate_qualification.json).
The accepted strict manifest was updated only in the matching combined-source
worktree after all four required evidence sets passed; the RX-only research
worktree still rejects its changed source. No freeze revision has been selected and no Phase 4 box is ticked.
