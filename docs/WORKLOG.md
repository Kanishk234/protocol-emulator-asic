# TRIPWIRE worklog

Current milestone: Phase 4 verification. Exit checklist is 3/9 complete; see the current status and proof-chain detail in [the handoff](HANDOFF.md).

Read [the baseline](BASELINE.md), [Phase 3 summary](summaries/PHASE3.md) and [evidence index](reports/README.md) for current accepted results. This file is chronological history; old pending tasks and failed candidates describe their dates. The newest session entry is at the bottom.

Earlier sessions are preserved in the [immutable pre-cleanup worklog](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/WORKLOG.md). The complete experiment tree is also retained on `archive/phase2-experiments-20261118`. Historical statements describe their original dates, not current status.

## 2026-11-17/18: Codex — full unchanged official GDS workflow green and audited
44189196098/e19556eSUCCESS inGDS/precheck/GL/viewer. Requiredtest44189195952/lint44189196138/unit44189195981/docs44189195946allgreenonthesamehead. Downloadedsubmission/precheck/GL/fullGDS_logsinto/tmp; independentlyverifiedprecheck10of10andGL3of3,zero failures/skips. Finalroute/KLayout/LVS/antenna0;3cornertimingviocounts0andrawslew/capreportsclean; fasthold+.150773287ns. ExactofficialroutedODB357f0136/postfillNL537f41admatch qualifiedroute/full22replay; all6STAmax/minreportsbyteidentical; SPEFdiffers onlyDATE, confirmingtransferof+0.163304nsslowfunctionalreserve. Aggregate setupWSstill0. ActualsubmissionGDS2a16d4e6...passeswholeGDS/precheck. TenD-185abstractoverlapmarkersbyteidenticaltoreviewedinventory; MagicDRCnotrunandrawMagiczeroNOTclaimed. Actualrenderedfull-layoutimageinspected. Route1h26m04s,GDSjob2h58m43s,totalworkflow3h07m50s;57.14%reportedutil,2418flops/2071latchbits/42951stdcells. Updatedarea/evidence/checklist/currentdocs; onlycurrentL2refreshremainsunchecked. L2smoke2048pass; cleanRX/cursorbaselinespass; priority/cursormutationsdetected99/326. Million-cyclecurrentRTL/modelrunin_progress500kclean; no nextphaseworkoradditionalhardeningstarted. Rawlogendpointfirstattemptnetworkunreachable; artifactsdownloadandsourceauditsuccessful. Next:finishboundedL2run,recordactualresult,thenphaseclosurepublication. No unearnedboxorPhase2completionclaim.


L2refresh completes:1,000,000clocks compared,0divergences; resultXML1pass/0fail/0skip,real4781.64s. Bothcleanmutationbaselinespass; priorityfaultdetected99,cursor326. Saved compact hashed L2receipt; model/RTL checks are deterministic simulation, not exhaustive formal proof. EveryPhase2exititemnowhasevidenceonverifiede19556e; updatedallcheckboxeswithactualevidence and finalsummary. NoPhase3taskstarted. Publishing onlyclosureevidence/docs; newdocumentation-onlyCI mustpassbeforePhase3entry. No hardware/config/workflow changes; originalofficialgreenrun remainsvalid. No rawlogs/waves/zips/FIPE/unrelateddirtyfilesstaged.
Closure publication confirmed:23c27bbresults and7f3ae9adocs pushed; remote main7f3ae9a670bcfc3810be40662d5493bd47e0313c. No hardware/config/workflow changes, no GDS retrigger. Final main unit44227558788queued,test44227558895/lint44227558861/docs44227558977in_progress. All exit evidence passes on physical baselinee19556e; wait for this documentation-publication CI before Phase3entry. OfficialGDS44189196098remainsfullygreen. Proper stopping point: no local test or watcher remains running, only fresh GitHub CI. Run-link note remains local.

## 2026-11-17/18: Codex — viewer link and latest CI confirmed
Verified deployed Pages URL https://kanishk234.github.io/protocol-emulator-asic/ from GitHub Pages API and successful official viewer job. It redirects to Tiny Tapeout3Dviewer loading tinytapeout.oas; deployment also provides2DExplorer URL. Official physical design/precheck/GL/viewer remain green. Closure-only7f3ae9adocs44227558977success; test44227558895/lint44227558861/unit44227558788stillrunning. No claim alllatestjobsfinished; no implementation or publication. Next: verify remaining closureCIbeforePhase3entry.

## 2026-11-17/18: Codex — final warning inventory reviewed
Reviewed actual44189196098warning.log and detailed reports in response to user question.15lintwarnings are known width expansion/unused intermediates covered by narrow annotations; macro internal-SPEF warning coexists with actual cornerLiberty loading and SRAMtiming paths (confirmed in slowsta.log). StockSDCfallback intentional and0.25nsuncertaintyverified.2002EST-0026messages are intermediate repair warnings;47DRT-0418macrogridwarnings/7unsupportedLEF58enclosure warnings do not correspond to finalrouting/KLayout/LVS failures. Final parasitic report has77rawunannotateddrivers (unusedena anddummyclkloadoutputs) and0filteredunannotatednets. One top antenna-gate-info warning is consistent with unusedena; no blanket proof inferred. TenMagicabstractoverlaps remain explicitD-185waiver, notrawzero. Important scope limits: VSRC_LOC_FILESunset meansIRdropanalysisnotpackage/pad-accurate; optionallong-wirethresholdcheckskipped. These are documented verification limitations, not established failingPhase2gates or universallyharmlesswarnings. No implementation/publication changes; answer distinguishes knownreviewedwarningsfromcoveragecaveats.


## 2026-11-18: Codex — warning/coverage audit complete; Phase2closureCI green
Recovered after serverrestart: completed warning_reviewJSON survived; no duplicate simulations/physicalruns. Closure7f3ae9atest44227558895/lint44227558861/unit44227558788/docs44227558977allSUCCESS. Phase2exitcriteriafullypass underexplicitD-185policy. Completed actual3cornermacroLiberty/annotationreview:77rawdrivers=unusedena+76dummyoutputswithno outputconnection;0filteredunannotatednets. FinalLEF19inputs,onlyunusedena lacksANTENNAGATEAREA. ExistingwireCSV42902nets matchedDEFUSEroles:longestCLOCK1105.07um,SIGNAL585.63um. VPWR/VGNDconnected,gridchecker0; defaultstatictypicaldrop0.356908/0.284883mVnotpackage/dynamicworstcase. Documented exactwarningcounts/evidenceandfollowups; no guessedsourcecoordinates,arbitrarywiregate,warninghidingorRTL/configchanges. No new gap justifyingphysicalrerunidentified. Updatedphasecompletionevidence/statusonverifiedbaseline; nextPhase3planreview/protocolverification, preservinggreenhardware. Publishonlyscopedwarning/closure docsandreceiptsunderstandingapproval; FIPE/unrelateddirtyfilesexcluded.
Publishedb16bb68receipts/e20bda1warningclosuredocs to remote main. No hardware/config/officialworkflow changes or new GDS run. Phase2qualifiedbaseline and closureCI7f3ae9a remain green; this documentation-only publication may trigger routine CI reruns. No local test/watcher remains running. Remaining power-integration assumptions are explicitly documented, not represented as validated hardware.

## 2026-11-18: Codex — remaining dirty-file inventory explained
Read-onlystatus/diff/headerreview: WORKLOGlocalpublicationnote; three trackedreadiness/SRAMreports contain uncommittedOctoberhistoricalupdates; untrackedhold/clock/timinghelpersandtheirtests are older localprototypes, notofficialGDSinputs. pin_input_decodepatch/proofs/genericcomparisons andantenna_geometry_result41940634866are historicalexperimentevidence. phase2_main_promotion explicitlyWITHDRAWN/DO_NOT_APPLY. FIPEdoc remainslocalbyuserinstruction. No source/config/macro/officialworkflow modifications or unpublishedrequiredgreenbaselinefiles. No deletions/cleanup/publication performed; futurecleanupshouldpreservelocal-onlyFIPEandarchiveoldexperimentworkbefore removal.


## 2026-11-18: Codex — requested working-tree cleanup completed
User requests cleanup of all remaining modified/untracked leftovers and deletion of FIPE material. Archived23reviewed obsolete local experiment/planner/test/patch files to /home/younix/protocol-emulator-asic-local-archive/2026-11-18-cleanup-065825, outside the repository, with verified SHA256 manifest and an exact patch preserving the three superseded October report edits. Deleted the local FIPE review without archiving; removed stale preserve-it instructions from historical reports. Historical administrative WORKLOG entries are retained as history, not research content. Restored superseded report edits and added clear links to the actual official green result/Phase2summary. Current session/publication notes are retained in this worklog and committed with cleanup. No unreviewed files deleted, no broad git-clean, no gitignore edits, no hardware/config/macros/officialworkflow changes. Next: validate archive/physical-input/generation/whitespace checks and publish only this scoped documentation cleanup; end with clean git status and no local watcher.


## 2026-11-18: Repository cleanup and organization before Phase 3

Completed the approved cleanup in the working tree. The full pre-cleanup repository is preserved at 9b440582c489b228f8306a137f3a722bdfa8ed2a on `archive/phase2-experiments-20261118`. Retired 1,306 tracked experiment files, with a complete path manifest. Reduced active workflow definitions from 249 to nine; all four official workflow files remain byte-identical. Preserved current qualification receipts, macro licenses/provenance and all decision/bug IDs. The official submission and full detailed logs are hash-preserved in the sibling local archive. Removed roughly 11 GB of old build output plus generated simulation/proof output; kept venv, PDK caches and Git history.

Added a documentation index, qualified baseline, current protocol-scenario matrix and archive navigation. Corrected current allocation/ISA/config-policy prose and separated historical area estimates. Updated the Phase 3 planning caveats: existing primitives first; MEM/CAPTURE remain deferred; stock FPGA CI is not a Basys 3 result. No Phase 3 implementation or new completion boxes.

Fixed the missing internal-suite aggregator, caller-PWD path bugs, stale L2 candidate defaults and experiment-dependent SRAM model fetch. Local GL/synthesis helpers now name the qualified official PDK revision. Simplified devcontainer setup to the project venv, avoiding mutable support-tool copying and incompatible merged dependencies. Added separate repository audit and reusable manual official-artifact protocol replay workflows; official jobs and hardware are unchanged.

Validation: generated tables/source lists/qualified input guard pass; all four official workflow byte checks pass; all eight macro-view provenance hashes pass; links, YAML and shell syntax pass; full-design lint and Yosys allowed-latch sanity pass. Model/tool tests: 335/335 non-slow. L1: 147/147 executions. Top-level RTL: 3/3. Full chip/protocol/rotation under Verilator: 28/28, including all 22 protocol cases, zero skips/failures. CI helper tests: 27/27. Receipts and limitations are in `docs/reports/REPOSITORY_CLEANUP_20261118.md` and its compact JSON. Initial sandbox sigrok failures were empty decoder output from libusb initialization restrictions; the same required checks pass outside the sandbox. The interrupted slow Icarus chip run is not counted as passing evidence. No decoder bypass, gate weakening, RTL/config/spec/macro changes or new physical claims.

Latest published main 9b44058 has test 44255442381, lint 44255442549, unit 44255442544 and docs 44255442455 green. No main workflow is in progress. Two October 7 runs remain queued without jobs (37655518919 and 37655518925); archive-branch unit 44257560136 was triggered by preserving the snapshot. Cleanup changes are not committed/pushed under AGENTS.md's Git rule; exact grouped user commands are in the report. Next: publish all cleanup groups, require routine main CI plus repo-audit green, then begin the reviewed Phase 3 plan. The new manual replay workflow and devcontainer require their first intended-environment execution; no success is claimed for those yet. Phase 2 baseline remains official run 44189196098.


## 2026-11-18: Cleanup publication authorized; README status bar restored

The user explicitly authorized pushing all cleanup changes and asked to retain the README workflow status bar. Restored linked main-branch badges for all nine maintained workflow definitions. The 1,306 retired file paths remain recoverable from archive/phase2-experiments-20261118 at immutable 9b440582c489b228f8306a137f3a722bdfa8ed2a; the archive index explains retrieval. Official GDS artifacts and detailed logs remain in the sibling local archive. Publishing the reviewed tools, CI and documentation groups under this explicit Git-rule override; physical source/config/macros/spec and all four official workflow files remain unchanged. Next: confirm remote main matches local publication and check routine CI; do not begin Phase 3 until publication checks pass.


## 2026-11-18: Phase 3 begins — first firmware memory-device showcase

Confirmed entry on cleanup main 82fef00: test 44261361247, unit 44261361115, lint 44261361015, docs 44261360970, repo-audit 44261361423 and nightly 44346919822 all SUCCESS. Began Phase 3 using the unchanged 8×4, two-lane/four-unit ASIC baseline; no new hardening, RTL, configuration, macro, encoding or official workflow edits.

Implemented programs/i2c_target_eeprom.trw: a volatile 256-byte I2C memory target with configurable address, eight-byte page-write wrap, current/random/sequential reads and 256-byte read wrap. L0 handles timing, L1 caches/services SRAM; 12/11 slots and 304/512 SRAM words. Writes are immediate and memory is volatile; no claim of full 24xx02 write-cycle/aliasing/electrical behavior. Added shared external controller/scenario tests and a pin-only Phase 3 test module. Our unit workflow and local aggregator run it; the standalone internal GL target now selects the proper gate wrapper.

Validation: 13 focused model/controller checks and 349 non-slow model/compiler tests pass. Verilator RTL and the exact official final netlist (SHA-256 537f41ad..., run 44189196098) each pass the three final waveforms at exact 400 kHz, exact 1 MHz and 1 MHz/260 ns SCL high, with zero skips/failures and required sigrok. Corrected the stimulus to honor mode-specific SCL-low/START spacing, including the first clock after START; five independent driver checks cover phase lengths and reject the invalid 400 kHz duty cycle. Explicit ACK setup and sampled ACK-high stability checks remain enabled. Final gate runtime 344.29 s. Minimum observed setup: 640/240/360 ns, not WNS or characterized pad timing. Source/model/XML hashes are in phase3_i2c_memory_result.json. All official workflow bytes and qualified physical inputs still match.

Recorded both runner/stimulus bugs, scope, progress summary and claims. Only the Phase 3 entry checkbox is ticked, with CI evidence. Full exit items remain open: particularly independent RTL-peer interoperability and a compiler-derived ACK/reaction bound. D-021 still records H0 as not run; resolve that decision before conditional Hardcaml H1 work. Next: publish this verified firmware/test/docs milestone under standing push authorization, require main CI green, then integrate an independent I2C controller peer and compiler analysis. No local watcher was created; final simulations are complete.


## 2026-11-18: Phase 3 L3B-PEER completed on RTL and the exact official netlist

Added an independent external I2C controller testbench, using unmodified MIT-licensed alexforencich/verilog-i2c i2c_master.v at a65be4045e898a52e791c6ee71f8f79a7cd2e129. Vendored only the controller, COPYING, provenance and README under test_internal/vendor. The controller drives the ASIC's external SDA/SCL pins; Cocotb submits AXI byte commands and sigrok independently decodes the wire. No Python I2C waveform generator or tripsim chip model drives this test. Source/license checks are part of repo-audit with four regression controls; all31helpertests pass.

The finalized peer scenario passes under Verilator, system Icarus12 and exact official-netlist/Tiny Tapeout Icarus13 replay: each1/1test, two profiles,14readbytes and3expected missed-ACK pulses per profile,0skips/failures. Tests cover repeated START, current/random/sequential reads, page/address wrap, last-byte indication, wrong-address traffic and recovery. Unlike our Python controller, the RTL peer continues after an address NACK; the target correctly ignores its two following data bytes. Measured minimum period/high/low clocks are130/65/65 at prescale31 (384.615kHz max) and50/25/25 at prescale11 (actual1MHz max). A preliminary prescale12trial was925.926kHz, so it was replaced before recording the final test. Required sigrok decoding and open-drain/phase assertions stay enabled. Gate runtime246.90s; all hashes and XML results are in phase3_i2c_peer_result.json.

Shared chip runner now supports an alternate top/testbench directory and test-only extra sources. Its existing memory-showcase path was rerun successfully as a compatibility check. Added the peer to our unit workflow under both simulators and the local aggregator; no new workflow definition, no official workflow edits, and no RTL/config/macro/spec/tile changes. All physical inputs and four official workflow files remain byte-identical to the qualified baseline. The restricted-sandbox preliminary run reached the decoder with correct transaction results but returned empty sigrok output; full tests were rerun outside the sandbox without skipping it.

Ticked only L3B-PEER with the report/receipt evidence. The larger EEPROM exit gate remains open for the compiler-derived ACK bound; no Phase3completion or new physical signoff claim. Reviewed F-ROT scope: SRAM arbitration lives in trw_chip and requester gating in trw_lane/trw_host, not trw_sram. Future formal work must prove the actual integrated cones and their composition. Previous publication f1dbbaf has test/docs/lint/repo-audit green; unit status checked separately before publication. Next: publish peer tests/audit/CI/docs in groups under standing push approval, require new main CI green, then develop compiler reaction-bound analysis and the actual SRAM-rotation proof. Final local peer simulations are complete; no watcher/background polling task was created.


## 2026-11-18: Corrected Phase 3 ACK oracle; Phase 2 baseline preserved

Prioritized the user-supplied review's reproduced checker weakness ahead of the rotation proof. On main 5bd91d0, a synthetic low/high/low/rising-SCL trace was accepted as three setup clocks even though the final stable interval was one clock. The problem is in the new Phase 3 test oracle, not evidence of a chip failure. Confirmed tools/protomodels/i2c_memory.py did not exist at qualified Phase 2 source e19556e. No rollback of the Phase 2 checklist, hardware, signoff policy or official GDS result is justified by this issue.

Changed the monitor to reset its timer on SDA high or controller drive, capture only the first ACK rising edge and reject extra rises, controller drive during ACK high and sampled ACK-high instability. It now reserves one observation clock rather than interpreting sampled edge separation as exact physical time. Added eleven adversarial/boundary cases; final tests fail ten cases on the original checker and pass all eleven on the correction. The broader suite passes360tests, including24focused memory/controller/oracle cases. No decoder bypass or protocol-threshold reduction.

Revalidated all three complete EEPROM scenarios on Verilator RTL and the exact official final netlist using Tiny Tapeout Icarus13, matching PDK models and required sigrok: each1/1test,3profiles,0failures/skips. Final gate runtime329.28s. Conservative sampled setup bounds are620nsat400kHz,220nsat1MHzand340nsat1MHz/260nshigh, all exceeding the configured thresholds. The one-clock reduction from prior reported spans is a measurement-policy correction, not a design/WNS change. Preserved the old receipt and superseded only its ACK setup interpretation via phase3_i2c_ack_revalidation.json with before/after reproducer, source/log/XML hashes and Phase 2 dependency check. Updated bug ledger, claims, report, phase plan and summary. Independent peer/readback evidence remains distinct and valid; no fresh physical result is claimed.

Current5bd91d0publicationCI is fully green: unit44383854180,test44383854194,lint44383854366,docs44383854202,repo-audit44383854184. Source, macros, encodings, physical config and all four official workflow files remain unchanged and pass the repository guard. Publishing correction/tests/evidence in groups under standing push authorization; no new hardware experiment or PULSE extension. Next: require corrected main CI green, then add explicit recovery scenarios, followed by compiler reaction bounds and the actual SRAM-rotation proof. The EEPROM full exit gate remains unchecked; Phase3is in progress. Final local simulations are complete and no watcher was started.


## 2026-11-18: Phase 3 interrupted-I2C recovery coverage and late-byte gap

Continued the reviewed firmware-first order on unchanged qualified hardware. Added an external RecoveryController with passive resolved-pin START/STOP observations, 22 independent-model cases, and four representative pin-only RTL cases in the existing Phase 3 test module. STOP after zero through six address/payload prefix bits and nine-clock bus clearing after zero through seven read bits recover the seeded memory contents. Full model/compiler suite:382passed. RTL:1/1test,4cases,0skips/failures,requiredsigrok;16.68seconds. Exact official final-netlist replay passes1/1selectedtest,4cases,0selectedskips/failures,requiredsigrok;319.34seconds. Each targeted RTL/gate run filters out the unrelated previously validated EEPROM test. Source/log/XML hashes are in phase3_i2c_recovery_result.json. No SDF annotation or new physical result.

Found an open late-byte boundary: STOP preparation after seven prefix bits completes byte eight, then a real STOP/START is followed by address NACK. Both model and RTL reproduce it. Model-state tracing identifies a pending low ACK surviving STOP/START and corrupting the next address bit; the RTL internal mechanism is not yet instrumented. Do not assume rollback of immediate writes. An attempted STOP during interrupted read may never appear on the wire; nine-clock clear handles the tested read positions. Logged the issue in BUGS and PHASE3_I2C_RECOVERY.md; no claim of exhaustive recovery.

The full malformed-prefix VCD is preserved locally. Sigrok retains framing across this deliberately interrupted prefix, so the independent readback check decodes the subsequent complete transaction from its idle preamble; passive STOP and pin/controller checks remain active. Restricted-sandbox sigrok returned empty output; required decoder checks were rerun outside that restriction without bypasses. Source/config/macros/spec and all four official workflow files still match the qualified baseline. No phase exit boxes ticked. Current published f334530 test,lint,docs,repo-audit are green; unit's Icarus chip suite remains in progress. No workflow launched or modified; no watcher created. Current user-supplied AGENTS.md reserves Git publication for the user, so this session leaves reviewed changes uncommitted. Next: resolve the late-byte recovery scope/fix, then compiler reaction bounds and integrated SRAM rotation proof. Final local simulations are complete.


## 2026-11-18: RTL late-ACK cause confirmed; recovery publication authorized

The user explicitly approved pushing all current changes, overriding the supplied AGENTS.md publication restriction for this reviewed group. Finished the interrupted Icarus RTL diagnostic:1/1characterizationtest passes in27.71seconds by reproducing the bug, not by recovering successfully. At observed STOP and the following START, trw_pin_tx.rem remains1; the next first address bit is corrupted by target SDA low drive while the controller releases SDA. Existing SYNC/OE commands are serialized behind linked transfer readiness and cannot provide immediate cancellation. No hardware/spec/firmware change implemented. NXP UM10204 rev7 §3.1.10 note4 requires recognition of a new START even after an improperly positioned transfer, so the gap must remain explicit.

All five published-main f334530 workflows are now green: test44390625652,unit44390625647,lint44390625727,docs44390625786,repo-audit44390625634. Publishing limited passing recovery coverage and its open limitation in separate test/documentation commits under the new explicit authorization. Physical inputs and official workflows remain byte-identical; no phase exit checkbox newly completed. Next: verify remote publication/CI, then evaluate an existing-primitives recovery approach or propose a general cancellation primitive before changing the architecture. Local diagnostics/simulations are complete; no background watcher.


## 2026-11-18: Firmware-only select guard for the I2C memory showcase

Continued the approved firmware-first order on unchanged Phase2hardware. Added a separate i2c_target_eeprom_guard personality using existing U1 CLK output on reserved uo7, read internally as U0 select. No jumper, dedicated protocol block, RTL/config/spec/macro or official workflow edits. Original one-unit program retained with its documented late-ACK gap. Guard uses the same two lanes,12/11slots,304SRAMwords and three routines; costs one existing lean unit, uo7, a fourth L0constant and L0r0 for length. D-186 records the general need and cost.

Rejected two incomplete prototypes: one reset pulse missed queued read data after an interrupted address/repeatedSTART; routine-gated memory delimiter consumption stalled multicast delivery at one shifted minimum-idle writeSTOP. Kept these boundaries in the regression set. Final guard multicasts delimiter CTRLs from L0 and uses urgent L1 delimiter reflexes while bounded routines continue. A scratch negative control restores rb==0 and reproduces the failure; corrected firmware recovers. No acceptance threshold or expected completed-write data is weakened: STOP preparation commits0x66; repeatedSTART preparation commits0x67.

Final local model/compiler suite573passed, including190guarded recovery cases and22original cases. Guard vectors cover all prefix lengths at four timing profiles and30additional clock shifts. Maintained RTL3/3tests pass, including guarded normal timing profiles and12consecutive recovery cases without host reset/reload. Independent RTL peer2/2tests pass across both firmware variants/two profiles. Required sigrok, open-drain assertions, passive delimiter checks and corrected sampled ACK setup accounting remain active. Observed setup bounds620/220/340ns remain simulation measurements, not new STA.

The corrected exact official-netlist peer replay passes1/1selectedtest at both profiles,220seconds,14readbytes and3expectedNACKs per profile; minimum period/high/low130/65/65 and50/25/25clocks. The guard timing/recovery replay passes1/1selectedtest,3timingprofiles and12consecutive fault/recovery cases,0selectedskips/failures,449.57seconds. Two original tests are filtered out; peer replay filters out one original test. Final source/image/log/XML hashes are in phase3_i2c_guard_result.json. Neither replay is SDF-annotated or a new physical signoff. Earlier superseded gate replays were terminated after the model alignment failure and are not evidence. All final local simulations are complete; no watcher remains.

Publishing firmware, tests and evidence as separate groups under the user’s explicit push approval. Qualified inputs, generated encodings and official workflow hashes pass repo-audit. No phase exit boxes ticked: guard worst-case timing/queue analysis and context-specific compiler bounds remain open. Next: verify remote publication/routine main CI, then develop compiler reaction bounds using these measured workloads before returning to the actual integrated SRAM rotation proof.


## 2026-11-18: Compiler local selection analysis foundation

Confirmed guarded publication860302bfullygreen: repo-audit44399180743,docs44399180801,test44399181036,lint44399180835,unit44399181041. Continued Phase3compiler work without hardware or firmware edits. Added encoded-readiness predicate intersection and optional masked snapshot contexts; compiler reports now distinguish both scheduler modes, exclude incompatible predicates, handle CALL's implicit !RB/ignoredDST, and retain unknown delay when a competitor remains. Corrected the old urgent-only competitor list: earlier non-urgent slots can win when no routine is issuable.

The memory example identifies only delimiter handlers0/1as potential competitors for ACK submission3; a DATA-head snapshot excludes both. Guarded memory delimiter slots remain locally selectable withRBset; restoring rb==0 makes their readiness impossible in that context. These are local guarantees if ready at an eligible EVAL, not numeric response times or assurances that output/input conditions eventually hold.

Validation:24focusedtests pass, including10000deterministic scheduler snapshots cross-checked against the independent lane model in both modes, >60000readiness checks, >500co-ready witnesses and >100non-vacuous selection guarantees. Full non-slow model/compiler suite597passed. Compared every complete compiled image dictionary with the pre-change compiler:all22identical. Source/log/image hashes are in phase3_reaction_selection_result.json. Repo-audit and whitespace checks pass; qualified hardware, model, firmware, generated encodings and official workflows are unchanged. No redundant hardening or gate replay for a report-only image-preserving tool change.

Publishing reviewed compiler, tests and documentation groups under standing explicit push approval. No phase exit boxes ticked. Snapshot fuzz is not whole-program L6-FUZZ, and no end-to-end ACK clock bound or deadlock/formal certificate is claimed. Next: conditional ACK action-chain analysis covering compare/flag completion, queues/competing arrivals and pin scheduling, followed by matching independent waveform checks. No local simulations or watcher remain.


## 2026-11-18: Conditional ACK action-chain bounds match independent model and RTL

Confirmed4265e05mainfullygreen: lint44417865470,repo-audit44417865431,test44417865426,docs44417865535,unit44417865445. Added a protocol-independent closed single-token response checker and opt-in CLI response queries/results. Query data is separate in programs/analysis/i2c_memory_response.json. Default compilation and all22firmware image dictionaries match the previous committed receipt exactly; no firmware/model/RTL/config/spec/macro or official workflow change. Internal lane Makefile includes the new verification module under our existing unit jobs.

For each memory variant at defaultADDR0x50, all16matched-address/initial-flag cases produce a visible ACK token within4clocks; all1024write-byte/direction-flag cases within2clocks. Count begins with the token visible at an eligible lane EVAL, with no pending/EXEC/routine, free outputs and no new arrivals or host writes. Address comparison includes the flag-pending wait. Unspecified registers remain unknown; unsupported CALL/earlier-output progress, unknown data/flags, loops/horizon and wrong queries cannot receive a finite certificate. Reports echo input domain, flags, expected response, horizon and required assumptions; CLI returns2for unknown/counterexample queries. These are not end-to-end pin or deadlock bounds.

Validation:636fullnon-slowPython tests pass; final focused39response tests pass. Independent pipeline/fabric model checks2080cases with3assignments to unspecified registers each (6240runs);10000ALU values cross-check independent semantics. Icarus and Verilator each pass the exact lane RTL query test,2080cases,0failures/skips; complete Icarus lane aggregator7/7passes. Tests cover pending-set priority, EXEC-time register reads, premature dequeue, time/unknown registers, CALL/other-output progress, wrong address/direction, tags, both input/output ports, invalid/vacuous contracts and fail-closed CLI. Hashes and example traces are in phase3_ack_token_bound_result.json; raw logs/full traces remain local.

Repo-audit, generated encodings, unchanged official workflow hashes, image equivalence and whitespace checks pass. Publishing tools/query data, tests and docs as separate groups under standing explicit push approval. No phase exit boxes ticked, no new hardening/gate replay for image-preserving analysis work. All local tests are complete; no background watcher. Next: establish the actual workload's entry invariants and bounds on synchronization/RX publication, fabric/backpressure, competing arrivals and pin scheduling, including the guard window, then match the full ACK deadline to independent pin-level evidence.

## 2026-11-18: Conditional linked ACK budget and whole-workload entry checks

Continued Phase 3 on unchanged qualified Phase 2 hardware. Added opt-in linked-edge composition to the compiler, with fixed documented RX/TX latencies, checked topology/ownership/modes, DATA-only output streams, and compiled-image binding. Address/write ACKs arm within a conditional 8/6-clock budget. At declared 20 ns Fast-mode Plus minima, readiness margins are 4/6 clocks and the target-enable setup lower bound is 21 clocks against a 3-clock requirement. These are sampled digital budgets, not WNS or analog/pad characterization. The earlier controller-released SDA setup observations remain separate.

Added explicit whole-chip entry monitors instead of assuming pipeline, queue, producer, transmitter and selection state in exercised workloads. Final Python suite: 716 passed; 32 model workloads cover 1,120 ACKs across both firmware variants, four profiles and four initial phases. Focused response/budget suite: 65 passed; monitor controls: 22 passed. Both Icarus and Verilator pass 350 internal ACK observations each. Verilator also passes 40 port-only checks; exact official-netlist replay passes the same 40 checks with required sigrok and no selected failures/skips. The RTL-only case is explicitly filtered out of the gate replay and makes no flattened-internal-state claim. Final logs/XML/source/image hashes are in phase3_ack_edge_budget_result.json; details in PHASE3_ACK_EDGE_BUDGET.md.

During development, an interrupted-low negative control caught first-assertion credit in the new target-enable monitor. Corrected it to time the final continuous low interval and bound the high-phase observation window. The negative test fails against the old helper, passes after correction, and all final simulations/full Python tests were rerun after the fix. This is a new verification-helper correction, not an observed chip failure or a change to the existing controller-released SDA checker.

All 22 compiled firmware images remain identical to the prior receipt. Repository audit and whitespace checks pass: qualified inputs, official workflow bytes, generated encodings, vendor checks, source lists and documentation links match. Only our unit workflow/internal runner gain test modules. Published main af244724 is fully green: test44423002363, unit44423002354, lint44423002255, repo-audit44423002266, docs44423002326. No phase exit boxes ticked: finite observed premises do not establish general queue/arrival or guard-window invariants. Next: establish the memory-lane service/arrival envelope and competing delimiter/guard bounds, then compose those with the conditional ACK budget. The latest user-supplied AGENTS.md reserves history/remote changes for the user; this reviewed group is left uncommitted. Final local simulations have completed; no watcher was started.

## 2026-11-18: Corrected memory-routine service envelope

Continued the queue/arrival work by checking the actual encoded routines and SRAM rotation. Found a compiler-report bug: the generic 4*steps+8 estimate printed48clocks for store_byte, but the independent model and actual lane RTL require51clocks at the unfavorable CALL/rotation alignment. ST consumes a separate data-write SRAM access even though it is one execution step. Execution-step metadata was correct; its conversion to elapsed clocks was not.

Added a conditional straight-line service analyzer decoding emitted words from generated encoding data. It counts entry reads, instruction fetches, loads and stores independently, with envelope4*accesses+3 measured from CALL EVAL to observed completed RET. The memory routines yield19/51/31clocks for refresh/store/read-advance. It explicitly requires a running lane, one slot per four clocks, no selected reflex actions or host/configuration writes, and no data-write alias with entry/routine words. Store non-aliasing is left unproved by the generic analyzer. Branches, loops, output waits, other SYS operations, routine ALU CALL and malformed image boundaries receive no numeric service bound. Compiler reports now show these conditional envelopes or an unknown reason instead of the old generic estimate; firmware dictionaries and step counts are unchanged.

Validation:6144independent-model runs cover both memory variants, all three routines, all four rotation phases and256pointer values. An always-ready urgent reflex negative control starves a routine beyond the envelope, showing why interference cannot be ignored. Icarus and Verilator each pass96actual lane/SRAM service cases with exact SRAM-access counts and maximum19/51/31clocks, plus all2080existingACK-token cases (2/2tests,0failures/skips per simulator). Focused compiler/service tests76passed; full non-slow Python regression756passed. Final source/image/log/XML hashes are in phase3_memory_service_result.json; reportPHASE3_MEMORY_SERVICE.md records the correction and its limits.

All22compiled images remain identical to the earlier receipt. Qualified hardware/config/macros/spec, source lists, generated files, official workflows and documentation links pass repo-audit; whitespace checks pass. No redundant physical run or whole-netlist replay for this image-preserving report correction. No phase boxes ticked. The51-clock routine cost is substantially below ordinary complete-byte spacing, but this alone does not close forwarding, output-consumption, delimiter-preemption or guard-window invariants. Next: derive explicit normal-byte and delimiter traffic contracts and compose those with this service envelope and the conditional ACK edge budget. Latest AGENTS.md keeps history/remote operations with the user; changes remain local and uncommitted. No background watcher was created.

## 2026-11-18: Delimiter interference and multicast/guard service sweep

Extended the conditional straight-line service analyzer with an explicit bounded reflex-action premise. It charges one additional four-clock rotation per selected action; a supplied budget of two gives refresh/store/read-advance envelopes27/59/39clocks. The API validates the budget and explicitly leaves both its provenance and arrival invariants unproved. Default compiler reports retain the previous zero-interference envelopes. No firmware, hardware, ISA or physical-policy change.

Injected START, STOP, START/STOP and STOP/START commands at every zero-interference-envelope clock of each memory routine, at all four rotation offsets:1616modelcases. The internal harness halts L0 after loading and publishes through its real O1 multicast producer to L1 and U1, retaining blocking backpressure and U1-to-U0 selection feedback. Pointer7/payload0xA5 are explicit finite-domain choices; the prior service suite separately covers all256pointers. Every token is consumed, even if injected after RET. Maximum routine latencies20/52/32clocks fit the conditional envelopes. Both consumers accept each visible token in1clock. Model guard settling after first internal publication is21clocks forSTART,7forSTOPand25for either two-command burst. These do not include external-event delivery or L0 command generation.

Restoring rb==0 only in the test instance's delimiter predicates reproduces the known rejected prototype mechanism: neither delimiter is consumed before the store returns; first memory acceptance becomes50clocks and guard settling58, versus1and25normally. No production regression was introduced or suppressed. The settling monitor records the first completed guard window independently of routine completion, avoiding an artificial delay from waiting for both endpoints.

Icarus and Verilator each pass1616corresponding actual L1 slot/routine injection cases, plus96service and2080ACK-token cases:3/3tests,0failures/skips per simulator. Their maxima match the model's20/52/32clocks. The lane harness contains noU1, so new guard-settling metrics are explicitly model-only. Focused Python tests54passed; full non-slow suite810passed. Source/image/log/XML hashes and model metrics are in phase3_delimiter_service_result.json; PHASE3_DELIMITER_SERVICE.md details the contract and remaining gap. All22firmware images remain unchanged; repo-audit confirms qualified inputs, generated encodings, official workflows, source lists, vendor checks and documentation links. Whitespace check passes.

No phase boxes ticked and no physical run launched. Next: derive wire-origin delimiter arrival bounds, including publication jitter and queued words, then compose external-event-to-L0-command delivery with the measured guard interval and earliest next byte/ACK. An assumed two-reflex budget must not be mistaken for that result. Changes remain local/uncommitted under the latest supplied AGENTS.md Git rule. Final model/RTL/Python runs are complete; no watcher was created.

## 2026-11-18: Wire-origin guard deadlines checked; I2C showcase checkpoint recorded

Added a finite-workload delimiter-path monitor starting at resolved wire START/STOP observations. Every event must match an RX EVENT, the correct L0 command, both multicast consumers and completed guard selection; every clock is observed. Selection must settle strictly before the next first SCL rise. Every memory job records actual selected reflex counts and checks its decoded service envelope. Every observed59-clock half-open window of wire events and memory delimiter consumption is checked for at most two; this validates the premise in these traces rather than assuming it. No universal arrival or deadlock proof is claimed.

Final full non-slow Python suite828passed. The monitor covers198guarded workloads:8complete four-profile/phase cases plus190existing interrupted/recovery cases,1586matched delimiters and2354completed routine executions. Observed wire-to-RX3clocks, wire-to-command5, wire-to-settled-guard26, and minimum selection margin12clocks before the next first SCL rise. Per-job reflexes and59-clock delimiter windows never exceed2; service matches the bound computed from each actual count. Ten synthetic checks cover complete/nonvacuous traces and missing, wrong, late, unfinished or skipped observations. Existing recovery functional/readback/overrun checks remain active. New metrics are explicitly model-only; previous matching-image RTL/exact-netlist receipts remain separate historical evidence.

Reviewed the literal Phase3I2C showcase criterion against the combined evidence:400kHz/1MHz function with required sigrok and independent peer, all2080compiler query cases on both lane RTL simulators,1120whole-modelACKpaths,350internalACKchecks per RTL simulator,40exact-netlistportchecks, plus this wire/service observation set. Ticked only the I2C memory showcase checkbox for the declared tested guarded volatile personality, with PHASE3_I2C_DEADLINE_EVIDENCE.md and phase3_i2c_deadline_evidence.json. This finite demonstration gate is distinct from the still-open generalized compiler deadlock/overrun gate; it does not require or imply an unconditional protocol proof. The one-unit late-ACK gap, immediate writes, analog/pad limitations and all other Phase3gates remain explicit. No Phase3completion claim.

Audited the next showcase inventory without changing code: basic SPI target is a host-byte transport, not a READ/FAST_READ memory target; 1-Wire standard ReadROM exists but overdrive remains; PS/2's old model sigrok capture adds a decoder-only clock pulse and must not be called an unmodified wire decode; WS2812/DShot already have firmware/timing/routed cases to reuse. Added this mapping to the phase plan. Next implementation: SPI memory-target firmware and independent command/address/dummy-cycle model on existing units, before returning to the remaining protocol/verification deliverables.

All22firmware image hashes, qualified physical inputs, generated encodings and official workflows remain unchanged. Repository audit/link/vendor/source-list checks and whitespace check pass. No new hardware run, gate replay, background watcher or remote mutation was performed. Changes remain local/uncommitted under the latest AGENTS.md Git rule. Final local regressions are complete.

## 2026-11-18: SPI READ/FAST_READ memory personality passes model, RTL and exact gates

Implemented programs/spi_target_flash.trw on the unchanged qualified hardware. One lane parses READ03/FAST_READ0B, three address bytes and the FAST_READ dummy byte; existing linked RX and preloaded linked TX serve a host-replaceable256-byte volatile SRAM window without refill during transactions. High16addressbits alias; sequential reads wrap at256. Unsupported commands drain until CS resets the parser. No program/erase/status/ID/NVM or full manufacturer-device claim. Mode0only, tested250/333/500kHz at50MHz,8clockCSsetup and128clockCSgap. Header/dummy MISO is unspecified and may be driven while selected. D-187 records the general need and cost:1lane,12slots,U0+U1,300SRAMwords and4Kentries. No RTL/ISA/config/macro/source-list/official-workflow change.

A first-reply boundary hazard is covered explicitly: immediate preloading can consume a bit on the final header falling edge. Existing WAIT-for-fall fixes the alignment; replacing only the test instance's WAIT with immediate SYNC reproduces the read-data mismatch. The independent transaction oracle imports no firmware/compiler/RTL. A separate sampled wire checker validates MOSI framing, each specified MISO bit, OE and setup with one observation clock reserved. Model tests cover both commands, rate/address/dummy/wrap cases, unsupported embedded opcodes and every abort length1through48bits followed by an opposite-command read without reset/reload. Full non-slow Python suite939passed. After clarifying the four phase cases to vary model SRAM rotation directly against the same wire waveform, those four affected cases were rerun and pass; the receipt records the full-run pre-clarification source hash and final focused evidence. Firmware and RTL test source were unchanged by that test-only refinement.

Icarus and Verilator each pass2/2whole-chip pin tests,0failures/skips:12complete read transactions across three rates plus22abort/recovery pairs in a single loaded program. Each validates2621data bits. Setup lower bounds45/70/95clocks match across simulators. Required sigrok SPI decoding checks unmodified complete-frame captures in both directions; partial-byte aborts are checked by the controller/wire oracle rather than labelled complete-byte decodes. Added the module to our unit workflow's two simulator lists and internal aggregator; no official job edits.

Exact official final-netlist replay also passes2/2,0failures/skips in666.11seconds using run44189196098's unchanged netlist, matching PDK models and Tiny Tapeout Icarus13. It matches all three rate/setup observations and the abort/recovery test. No SDF or new physical signoff. Separately, sigrok's higher-level spiflash decoder validates six unmodified complete-read captures from Verilator and the official netlist:24commands/addresses, both dummy values and288payloadbytes. Capture/log hashes are retained, not raw traces. Model-only speed characterization passes selected four-transaction cases at half-periods32through50 and fails20/25/30; it does not raise the500kHzdemonstrated limit or establish an exact maximum.

PHASE3_SPI_MEMORY.md and phase3_spi_memory_result.json bind source/image/log/XML/capture hashes and all qualifications. All22earlier compiled image hashes remain identical; this adds a23rd program. Updated claims, protocol inventory, README, phase plan and summary. No additional phase exit box ticked: the combined protocol checkpoint still needs the other showcases/audits. Next: extend/audit existing1-Wire standard/overdrive coverage, then PS/2 and remaining showcase/verification deliverables; keep the generalized compiler and integrated formal-proof tasks distinct from finite protocol demonstrations. Final local model/RTL/gate runs have completed; no watcher remains. Changes remain local/uncommitted under the latest supplied AGENTS.md Git rule.

## 2026-11-18: Standard/overdrive 1-Wire profiles pass model, RTL and exact gates

Added onewire_master.trw with standard/overdrive timing profiles on existing U0 PULSE and timed LEVEL/SAMPLE/GAP/RX-length primitives. Preserved original onewire.trw; the new default emitted pin configuration, slots, K, SRAM and routine metadata match it exactly aside from program/parameter names. Each profile costs1lane,9slots,4Kentries and51SRAMwords. D-188 records the general need and cost. No RTL/ISA/macro/clock/physical-config/official-workflow changes.

Researched primary AN126/DS2431 timing and speed entry. Used distinct profile timings, not uniform10xscaling: overdrive write-one low1us, zero low7.5us, read low1us/sample2us/slot9us, reset70us/sample8.5us. A2.5uspre-reset gap gives at least5usrecovery after an immediate write-zero. New independent ROM-layer peer implements33/3Cwith explicit mode/reset state; the DS18B20-like standard-only model stays unchanged. Tests send real standard-speed3C, keep the peer alive across idle host reconfiguration, issue overdrive reset/read, then standard reset/read to exit. They never set peer speed directly. Late sampling by one0.5ustick fails against the peer's2ussampling endpoint; fast reset without entry does not invent presence.

Final non-slow Python suite952passed, including12newprofile/peer checks: default-image equivalence, entry/read/exit, all four overdrive presence corners, absence, late-sample negative, write-slot bounds, pre-reset recovery and a disconnected-output negative. Review caught a pre-publication absent-peer stored-drive inconsistency; corrected it and reran final model/RTL/gate tests. Model waveform audit observes3500reset-lowclocks,50/375write-lowclocks and64readslots with50lowclocks and450clockstartspacing. No analog/pad/parasite-power claim.

Final Icarus and Verilator each pass2/2chip-port tests with0failures/skips, including real host reloads, complete ROM data, four presence corners, absence/missing-entry cases and zero pin status flags. Exact official final-netlist replay also passes2/2in785.83seconds using official44189196098's unchanged artifact, matching PDK and Icarus13. The three complete speed-transition captures are byte-identical. Required sigrok decodes entry, both full ROMs and speed exit on unmodified waveforms. No new physical run or SDF timing claim.

Additional stock link-decoder audit retains one recovery warning. Diagnosed its source: it substitutes the end of the48usreset-high window for the real last rising edge, reporting0.5usrecovery. Raw captures show48.5usreset-high and28.48usactualhigh after presence. A standalone ideal28.5us/48.5uscontrol reproduces the warning; an extra high microsecond removes it. Both satisfy actual timing constraints. Kept decoder, warning and chip waveforms unchanged; source/capture/control hashes explain only this specific false positive, not arbitrary future warnings or a hardware timing exception.

PHASE3_ONEWIRE_OVERDRIVE.md and phase3_onewire_overdrive_result.json bind profiles, sources, logs/XML, waveform and decoder audits. Previous23firmware images remain identical; this adds the24th program. Updated own unit workflow/aggregator, claims, program/support inventory and summary. No extra exit checkbox ticked: PS/2 still lacks explicit malformed-stop coverage, and its old sigrok capture inserts a recorder-only edge. Firmware already checks start/stop via mask0401; next work is proper fault vectors and independent decoding of the unmodified PS/2 bus, then the remaining showcase/verification tasks. Qualified input/source-list/generated/vendor/link audits and whitespace checks pass. All local runs are complete and no watcher remains. Changes stay local/uncommitted under the latest supplied AGENTS.md Git rule.

## 2026-11-19: PS/2 framing matrix and independent raw-capture decoding

Extended the external PS/2 peer with optional start/stop faults, retaining default behavior. Added an independent resolved-wire eleven-bit monitor and classification oracle. The model covers six byte patterns, eight fault combinations and three clock rates:144scenarios/288frames, each first frame followed by a clean recovery frame. A scratch mask-disabled negative fails despite parity-preserving framing flips. Sixteen decoder fixtures and three helper/environment checks pass. Final non-slow Python suite1117passed in190.65seconds.

Removed the historical recorder-only PS/2 clock pulse from model and chip RX captures. Diagnosed the installed decoder's need for a twelfth falling edge; unmodified official upstream71f451443029322d57376214c330b518efd84f88 already finishes at the real final rise. Pinned its source, package and license with provenance; select it only for PS/2 subprocesses and verify hashes before use. Same eleven-clock control emits zero words with stock and0x5Awith pinned upstream, with unchanged capture hash. No decoder source or chip waveform modification. Repo audit validates both vendor packages. BUGS#6 records the tool correction.

Icarus RTL and Verilator each pass all three selected PS/2 chip tests, with zero selected failures/skips; twenty unrelated L3 cases are filtered, not counted as executed. The new test checks16clock-complete frames,176falls,7ERR/9DATA and8clean recovery frames. Sigrok validates eight valid-start prefix frames and their real parity/stop bits; the raw oracle checks malformed starts separately. Legacy RX checks six independently decoded bytes and one parity error; retained TX checks four bytes, odd parity, stop and device ACK. Exact official-netlist replay finishes3/3selectedPASS,0failures/skips in1370.34seconds. Final source/image/log/XML/capture hashes are in phase3_ps2_framing_result.json and PHASE3_PS2_FRAMING.md. No SDF/analog/arbitrary missing-clock/partial-frame or universal conformance claim.

Audited retained WS2812/DShot/PS2TX test-function ASTs against qualified sourcee19556e; they are identical. All24firmware images still compile identically. Narrowed the WS2812 source comment/README from broad SK6812 support to the actual classic Worldsemi WS2812B timing table without changing emitted words. DShot retains its five payload/telemetry pairs and four rates under declared checker tolerances; no installed sigrok DShot decoder exists, so the separate all-L3-sigrok gate stays open. Own unit workflow and internal aggregator include the framing test; official jobs/RTL/config/macros/generated encodings remain unchanged. Initial focused simulator launch failed before HDL because a regex pipe was expanded by the Makefile shell; reran correctly using the literal ps2 filter. No design workaround or test bypass.

Repository input/source-list/generated/vendor/link audits and whitespace check pass. Changes remain local/uncommitted under the latest supplied AGENTS.md Git rule. Ticked only the combined SPI/1-Wire/PS2/WS2812/DShot functional showcase gate, with the new scoped receipts plus unchanged qualified WS/DShot RTLunit44189195981 and routed44123392388 evidence. The all-L3-sigrok gate remains open. All local simulator runs are complete; no watcher remains. Next: implement UART multicast on existing units before the remaining capture/metamorphic/formal/compiler/FPGA gates. No Phase3completion claim.

## 2026-11-19: UART host-capture/echo multicast passes all three simulators

User approved publication of the pending Phase3work. Checked remote main:af244724745e959be7f10a04030bef995c91a4ad matches local; latest test/unit/lint/docs/repo-audit and nightly44567072883allgreen. Prepared separate reviewed tools/firmware, tests, ownCI and evidence groups. Automatic approval review rejected the commit/push command before execution because AGENTS.md prohibits Codex history/remote mutation and publication was broad directly to main. Requested an explicit Git-rule override asynchronously; no commits/push occurred and no workaround attempted. Continued unaffected work while approval remains pending.

Added uart_bridge_capture.trw on unchanged hardware: U1receives ui0; L0checks framing and sends DATA/rawERR through blocking L0.O1multicast to HOST_OUT and L1.I0. L1reframes valid DATA for U0/uo0echo and discards ERR. Capture means host tokens, not an SRAM recorder. General need/cost in D-189: existing two lanes,3/2slots,twoL0Kentries,existingU0/U1,noSRAMroutine/data allocation. The compiler correctly refused the first draft's L0.O0cross-lane source; used the already-legal L0.O1path with no spec/RTL change.

Eight model tests pass with a hardware-sized one-token host queue and normal560-clockdrain:115200/460800clean/errorstreams,all256bytes,oneisolatedframewithdelayedhostservice,disconnected-multicastnegative and sustainedunservicedhostnegative. The latter exposes RXoverrun as expected: blocking capture has no external UARTflowcontrol or unbounded-lossless guarantee. Both RTL simulators pass the single whole-chip test covering both profiles:10hosttokens(7DATA/3ERR),7validbyteechoes,framing recovery,andzeroU0/U1statusflags per profile. Verilator7.41seconds;Icarus31.48seconds. Exact official44189196098final-netlist replay passes1/1with0failures/skips in97.01seconds using matchingPDK/Icarus13; noSDF. Six unmodifiedTXcaptures independently decode with sigrok. Final non-slow Python regression1126passed in136.41seconds.

PHASE3_UART_MULTICAST.md and phase3_uart_multicast_result.json bind source/image/log/XML/capture hashes. All24previousfirmwareimages remain identical; this adds the25thprogram. Updated ownunitCI/aggregator,programinventory,phaseplan,summary,andclaim41. No additional exit checkbox ticked. Qualified physical inputs,source lists,generated encodings,vendor identity,officialworkflowbytes,documentationlinks and whitespace checks pass. READMEworkflowbadges remain. All local regressions/replays are complete; no watcher remains. Next: real UART/I2C/SPI recorded-capture replay (L3B-DUMPS), remaining metamorphic/formal/compiler/FPGA gates, and publication once the exact AGENTS Git override is approved. Phase3remains open.

## 2026-11-19: Publish verified Phase 3 milestones

User explicitly approved the pending AGENTS.md Git-rule override after the publication rejection. Rechecked qualified physical inputs, unchanged official workflows, generated files, source lists, vendor provenance, documentation links and whitespace: all pass. Publishing the reviewed tools/firmware, tests, our unit CI and documentation in separate commits. Prior local evidence remains1126PythonPASS and successful showcase model/bothRTL/exact-official-netlist replays; no new physical hardening or gate weakening. No additional phase box is ticked. Next: confirm publication CI and proceed to L3B-DUMPS recorded-capture replay. The earlier rejected publication attempt did not execute; this explicit authorization permits these commits and push.

## 2026-11-19: Three recorded-device replays pass (L3B-DUMPS)

Confirmed publication6cad950CI all green: test44572906091, unit44572906148, lint44572906075, docs44572907185 and repo-audit44572906087. Inspected the upstream sigrok-dumps inventory and capture documentation, then pinned revision0ad13477abc959d37fc9a5acbd23901c371c9c76. Selected complete physical recordings, not generated examples: STM32-H103 UART, PCA9571 I2C and AVR/CC1101 SPI. Manifest hashes bind all three archives, capture READMEs and upstream public-domain license statement. Raw files stay in ignored build/captures and are not committed.

Added a bounded SR digital reader and explicit checksum-verified fetch. Exact rational mapping to50MHz preserves entire recordings and sampled levels, with less than20nsedge quantization and no accumulated drift. No cropping, rate scaling, inversion, pulse stretching or ideal waveform regeneration. A constant last-sample tail drains pending work. Sigrok decodes the original SR files. UART yields42bytes, I2C yields START/address25-write-ACK/dataD0-ACK/STOP, and SPI yields F5/00/36/3A/34. Passive receivers assert zero pad OE every clock. I2C compares actual nine-bit byte/ACK words and ordered event levels, excluding only timestamps.

Initial RTL replay exposed a live-host SPI limit: returned F5/00/36/34, missing3A. The initial every-clock-drained model had hidden host service assumptions. Preserved a same-recording negative: model one-token host service every1120clocks reproduces that missing byte and RX OVERRUN; every-clock service passes. It is a simplified service control, not exact host transaction phase equivalence. Fixed the firmware using existing SRAM instructions rather than modifying the waveform or hardware. spi_capture.trw stores up to64bytes without wrap and reads back after traffic;99SRAMwords total (32entry+64buffer+3routine),1lane/3slots/U0. i2c_capture.trw uses1lane/1slot/U0 and32entrywords. D-190 and BUGS document the general buffering need, cost, failure and finite limits. Model capacity tests cover0/1/64/128input bytes and unchanged code/entry regions; exceeding capacity remains outside the lossless scope.

Focused Python17/17passes in5.44seconds, and all17also pass the alternate nightly scheduler. Final full non-slow Python1145passed in182.84seconds. Both RTL simulators pass3/3whole-chip port-only replays with no failures/skips: Verilator27.61seconds, Icarus110.09seconds. Exact official44189196098final-netlist replay passes3/3in287.05seconds using matching PDK/Icarus13, without SDF. SPI compares all64host-read SRAM words including59untouchedFFFFsentinels; UART/I2C use HOST_OUT. All25previous images remain unchanged; two passive capture programs are added. The test log's generic host_tokens label counts normalized comparison words for SPI SRAM readback, not live HOST_OUT traffic.

PHASE3_RECORDED_CAPTURES.md and phase3_recorded_captures_result.json bind inputs, decoder outputs, source/image/log/XML identities and limits. Ticked only L3B-DUMPS with these finite recordings; no silicon/full-archive/analog/general-protocol or Phase3completion claim. Added verified fetches and tests to our unit/nightly workflows, internal aggregator and local check_all runner. Official workflows, physical inputs, macros, source lists, generated encodings and README badges remain unchanged. Repository input/vendor/link audits, shell syntax and whitespace checks pass. Next: publish these reviewed groups under the standing approved Git override, confirm CI, then tackle L4 metamorphic coverage and remaining decoder/formal/compiler/FPGA gates. All local replays/regressions are complete; no watcher remains.

## 2026-11-19: L4-TAP passes finite whole-chip metamorphic checks

Checked publication96ae19dCI: test44584227438, lint44584227492, docs44584227334 and repo-audit44584227356 pass. Unit44584227321's Python job passes; its Icarus/Verilator chip suites were still running at the last check, with no reported failure. Audited L4: the existing labelled test is one-lane UART LOOP; it does not establish the required two-lane UART/SPI/I2C suite. LOOP/SCALE/PERM/IDLE remain open. Implemented the independent L4-TAP milestone without changing production firmware, hardware or verification requirements.

Compile the same existing UART/SPI-controller/I2C-controller program twice; candidate adds only L1.I0 tapping L0.O1. L1 stays halted, never takes a token and must accumulate drops. Sixteen model pairs cover UART115200/460800with/without bad stop and simultaneous TX, SPIperiod50/10/6, and I2Cperiod500/124/50with stretch0/40/107 plus NACK/repeatedSTART/read traffic. Compared517960paired clocks: protocol outputs/resolved inputs, all existing producers/free/load state, consumer readiness/head/sequence/take/filter state, host queues/delivery schedule and pin flags. Both copies pass their independent functional oracle. Tap drops5–30; takes0. Three otherwise-identical blocking-subscriber negatives are caught. Focused19/19pass in40.51seconds; alternate scheduler19/19pass in27.39seconds.

Port-only chip tests load baseline/tap with identical SPI-host transaction timing, compare protocol/UIO traces on every sampled clock and token queues at matching host transaction checkpoints, then require positive documented tap-drop reads and matching pin flags. Expected tap/drop IRQ changes are excluded, not mislabeled a no-change claim. Three pairs pass on Verilator23.39seconds, Icarus90.10seconds and exact official44189196098final netlist275.66seconds, each3/3with0failures/skips. Measured UART/SPI/I2C drops6/5/30; traces and host checkpoints match across all three simulators. MatchingPDK/Icarus13, noSDF or new physical signoff. Final non-slow Python1164passed in179.16seconds. All27production image hashes remain unchanged.

Also audited SCALE rather than assuming whole-waveform doubling. Model UART0x55edges at1Mbaud occur4,54,...454clocks and at500kbaud4,104,...904. Bit intervals double, but fixed four-clock launch latency does not. Recorded both images and the counterexample in the tap receipt; did not change VERIFICATION.md, normalize arbitrary gaps or mark SCALE passed. The scaling time origin and fixed-control assumptions must be explicit before that oracle can establish its stated relation. This is not evidence of a chip defect.

PHASE3_METAMORPHIC_TAP.md and phase3_metamorphic_tap_result.json bind source/images, all observations, logs/XML, prior image identity and scaling audit. Own unit CI/internal aggregator include the chip module; pytest/nightly discover the model suite. Updated phase plan, summary and claim43; no exit checkbox ticked because the L4 gate requires all five relations for all three protocols. Repository physical-input/official-workflow/generated/source-list/vendor/link audits and whitespace checks pass. All local tests are complete and no watcher remains. Next: publish the reviewed groups under the approved Git override, confirm CI, then implement two-lane LOOP and IDLE and resolve SCALE/PERM timing/mapping premises before claiming the remaining relations. Remaining formal/compiler/FPGA/decoder gates still apply; Phase3remains open.

## 2026-11-19: Two-lane LOOP and seeded IDLE pass for UART/SPI/I2C

Checked mainfe2fda1CI: test44587008845, lint44587009058, docs44587008897 and repo-audit44587008858 pass. Unit44587008829's Python and Verilator jobs pass; Icarus chip/L3/Phase3suite remains running at last check, with no reported failure. Continued inside Phase3on test-only firmware, preserving all production programs and physical inputs.

Added three fixtures under test_internal/firmware with their resource/wiring README. UART separates L0TX from L1framing-checkedRX and externally loops uo0to ui0 (slots1/3,U0/U1). SPI retains the controller in L0, consumes RX completion there, and forwards the same RX producer through L1 (slots4/1,existingU0–U3); external MOSIuo1loops to MISOui0. I2C pairs L0controller and L1target (slots11/12,U0/U1/U2,62SRAMwords for entry/controller routines). Separately owned controller/target SDAuio0/uio2are tied open-drain, sharing SCLuio1; target caches the last byte in r1 and returns it on a repeated-STARTread followed by NACK/STOP. No memory-device, new primitive, hardware or external-device interoperability claim.

Eight model profiles each run baseline and seeds7129/19317: UART115200/460800; SPIperiod50/10/6; I2Cperiod500/124/50. Each sends00/FF/01/80/55/AA/3C/C3:24runs/192roundtrips. One-token model host queue drains every560clocks. Added bounded idle only after a complete frame/group and a fixed settling guard; I2C waits for the actual final STOP. Returned host sequences match baseline and input. Raw frame markers require the first start unchanged and later starts changed, so idle perturbation cannot pass merely by extending a trailing capture. Sigrok independently decodes both UART/SPI directions and I2C writes/reads/repeatedSTART/STOP on every positive capture. Three disconnected-wire negatives fail via timeout/wrong data. Focused11/11pass in27.75seconds; alternate scheduler11/11pass in22.04seconds.

The independent oracle caught a new test-writer error before publication: transition-only VCD output omitted the duration of simulated trailing idle, causing sigrok to omit the last UART byte/final STOP. Fixed by writing the actual last sample timestamp, as the existing chip recorder does. No added edge/pulse, payload, idle clocks or firmware timing change; BUGS records root cause and coverage. An initial helper comment-edit command lacked PYTHONPATH and stopped before editing; corrected it and verified the fixture comment clarification preserves the exact compiled image.

Port-only chip tests use00/FF/55/AAat UART460800/SPIperiod10/I2Cperiod124, baseline/seed7129pairs. Both RTL simulators pass3/3with0failures/skips: Verilator22.67seconds, Icarus109.56seconds. Exact official44189196098final-netlist replay passes3/3in417.66seconds with matchingPDK/Icarus13and noSDF. All six capture hashes/frame-marker lists match across simulators. Supplemental unchanged-capture I2C audit verifies address50both ways and4START/4repeatedSTART/4STOP/12ACK/4NACKper capture across all six. Flags stayclear and open-drain drive checks hold. Final full non-slow Python1175passed in189.34seconds. All27production image hashes remain identical.

PHASE3_METAMORPHIC_LOOP_IDLE.md and phase3_metamorphic_loop_idle_result.json bind fixtures/source/images, capture hashes/markers, logs/XML, negative controls and prior image identity. Added the chip suite to our unit workflow/internal aggregator; pytest/nightly discover the model tests. Updated summary, phase progress and claim44. LOOP/IDLE/TAP now have finite UART/SPI/I2Cevidence; SCALE/PERM remain open, and the full L4exit checkbox stays unchecked. No verification requirement was relaxed and no Phase3completion claim is made. Repository physical-input/official-workflow/generated/source-list/vendor/link and whitespace checks pass; official jobs, READMEbadges and qualified hardware remain unchanged. All local runs are complete; no watcher remains. Next: publish reviewed groups under the standing approved Git override, confirm CI, then tackle legal PERM mappings and explicit SCALE timing premises alongside remaining formal/compiler/FPGA/decoder gates.

## 2026-11-19: Strict fast-path permutations pass; retain timing-domain counterexamples

Checked cbded4fmainCI: test44591366429, lint44591366326, docs44591366250 and repo-audit44591366289 pass. Unit44591366188Python/Verilator jobs pass; its Icarus chip/L3/Phase3suite remains running at last check, with no reported failure. Working tree started clean. Continued reversible Phase3verification on unchanged production firmware/hardware.

Audited actual lane/unit mappings before claiming PERM. UART/SPI-controller fast paths are cycle-exact. The SRAM-backed native I2C controller is not unconditionally lane-invariant: period124/stretch40lane move produces349different raw trace clocks, first at3542, while data and560-clock-sampled host delivery checkpoints match. Unit-only remapping is exact; one actual model idle clock before loading the moved image matches relative SRAM grant phase and restores trace equality. Kept this case as an automated diagnostic, explicitly nativefire_period1and model-only. It is not a passing unrestricted controller-PERM claim, an RTL timing defect, a shifted capture or an unbounded result.

Added strict positive checks for existing UART/SPI-controller/I2C-target programs, which use no SRAM routines. Compile unchanged local code with three declared mappings: units0/1/2/3→2/3/0/1, L0→L1, or both; physical pads stayfixed and all endpoints/owners are renamed. Compiler checks routing/features. Verified local slots/registers/K/SRAM and logical pin roles remain identical under renaming. Eight profiles: UART115200/460800with receive bad stop and two-byteTX; SPIperiod50/10/6; I2Ctarget500/125/50with addressed/wrong-address writes/reads. A one-token model host queue drains every560clocks; upstream host requests are queued. Twenty-four comparisons cover753633clocks plus exact sampled host delivery. Three legal but wrong-owner variants fail functional checks. The native routine diagnostic is separate. Focused12/12pass in24.66seconds; alternate-mode run12/12pass in18.51seconds, with its native diagnostic still explicitlyfire_period1and other cases honoringfire_period2.

Whole-chip port-only pairs use UART460800/SPI10/I2Ctarget125, baseline then combined unit/lane remap. Equal-length SPI-host load schedules and identical traffic origin; no warmup/phase adjustment or trace normalization in positive chip cases. Require exact protocol/UIO/input traces, host observation checkpoints and zero pin flags. I2C real host refills at400kprofile; no model-only1MHzcontinuous-read claim. Verilator3/3passes in21.82seconds, Icarus3/3in84.46seconds, exact official44189196098final netlist3/3in289.71seconds, each0failures/skips. Trace hashes/checkpoints match all three simulators. MatchingPDK/Icarus13, noSDF/newphysicalsignoff. Final full non-slow Python1187passed in183.42seconds. All27production image hashes unchanged.

Proposed D-191, NOT adopted: explicit timing-domain and SRAM grant-phase premises for SCALE/routine-PERM. The earlier UART audit already showed fixed4-clock launch latency does not double when bit intervals do; raw global2xscaling is not a universal core property. Asked the user asynchronously for the concrete wording decision because AGENTS.md requires proposing/asking before changing a wrong spec. The proposal changes no hardware/official job/signoff gate and does not tick L4; VERIFICATION.md and acceptance wording remain unchanged pending reply. No automatic approval review rejected this proposal; this is a project-spec clarification request, separate from the already-approved Git override.

PHASE3_METAMORPHIC_PERM.md and phase3_metamorphic_perm_result.json bind sources, mapping images, native counterexample, traces/logs/XML and prior image identity. Added chip tests to our unit workflow/internal aggregator; pytest/nightly discover model tests. Updated phase progress, summary and claim45. No phase exit box ticked: SCALE and unrestricted routine-PERM timing premises remain unresolved. Repository physical-input/official-workflow/generated/source-list/vendor/link and whitespace checks pass. All local runs complete; no watcher remains. Next: publish reviewed strict checks plus clearly marked proposal under standing Git authorization, confirm CI, await D-191decision before adopting wording, then implement/qualify approved SCALE and routine-phase tests. Formal/compiler/FPGA/decoder gates still remain; Phase3is open.

### D-191 adopted after explicit user reply; publication remains unexecuted

The user replied “do what you think is best” to the concrete D-191timing-domain/phase question. Adopted that exact verification clarification in DECISIONS, VERIFICATION.md and the phase checklist: exact named programmed intervals for SCALE, separately measured fixed latency, and explicit real-clock SRAM-phase premises for routine-PERM. Counterexamples remain; no hardware, frequency, signoff gate or official workflow changed. The full L4checkbox remains unchecked and approval is not test evidence. Strict positive PERM results remain1187PythonPASS and3/3on all three simulators; the additional SCALE/hardware routine-phase tests still need implementation.

Before this reply, automatic approval review rejected the prepared Git commit action, citing AGENTS.md's history-mutation prohibition and saying earlier approvals did not authorize this exact action. No commit/push ran: main remainscbded4f and the reviewed groups remain local. Do not bypass that rejection. Completed the unaffected approved D-191edits and reran physical-input/official-workflow/generated/source-list/vendor/link/whitespace audits successfully. Request a new explicit override for this exact ready-to-publish PERM/test/ownCI/evidence/D-191group, then push and inspect CI. All local simulations are complete; no watcher remains. Next implementation after this review point is approved SCALE and phase-matched hardware PERM, retaining failed unaligned controls.

### Publish the verified PERM milestone after fresh exact Git override

User explicitly approved the pending exact PERM commit/push override after the rejection. Rechecked repository physical inputs, official jobs, generated files, source lists, vendor identity, documentation links and whitespace: all pass. Commit tools, tests, our CI and evidence/approved D-191 wording separately, then push to main and inspect CI. Prior local evidence remains1187PythonPASS and3/3paired cases on Icarus, Verilator and exact official final netlist. No acceptance checkbox ticked; next work is approved SCALE and hardware routine-phase qualification. No additional hardware change or simulation was needed for publication.

## 2026-11-19: Approved SCALE/native-phase checks complete finite L4 checkpoint

Resumed after interruption: worktree clean atd8518dc; no local vvp/Verilator process remained. MainCI test44601394924, lint44601394958, docs44601394978 and repo-audit44601395017were green; unit44601395119was running. Implemented the already-approved D-191rules without changing hardware, production programs, clock period, physical/signoff settings or official jobs.

Added SCALE helper/model tests and a four-case chip-port timing suite. Eight model fast/slow pairs: UART500000→250000and625000→312500; SPIperiod10→20,20→40,50→100; I2Cperiod50→100,100→200,124→248. Check815declared programmed interval correspondences with exact representable timing:16UARTedge intervals per frame pair,90SPIwithin-burst half cells and171I2Clow/programmed-high cells. Burst boundaries derive from known CLKcommand counts, never gap-size heuristics. Original functional peers, expected host tokens, independent sigrok on unchanged full captures, open-drain behavior and clear flags remain mandatory. Three scratch one-edge-delay controls must fail. Focused11/11pass in11.08seconds; alternate scheduler11/11in8.59seconds.

Fixed timing stays explicit: I2C STRETCH recognition is one constant across all internal high cells, bounded by ARCHITECTURE P11/P33's0..3clocks and equal at both rates. Measured3on model and all simulators; raw low/high50/53becomes100/103, not100/106. Only programmed portions double; captures are not edited. Launch, UART interframe and host/reflex/SRAM/START/STOP/interburst gaps remain separately measured/excluded; no global waveform2xclaim. Chip captures sample actual resolved I2C sense inputs at the synchronizer boundary. UART chip-origin launch857clocks includes real SPI host service, not an inferred core propagation delay.

Native routine-PERM uses original I2C controllerperiod124/stretch40: identityL0, combined unit-remap/L1with one actual pre-load idle clock, and L1without it. Documented host TIMEread shows phases3/0/3; `(moved_phase-1)mod4==baseline_phase`. Matched raw pad traces/host checkpoints are identical. Unaligned trace differs while function/data still pass; hashes and the counterexample remain. No internal signal access, post-execution time shift or alternative-scheduler claim in this hardware qualification.

All four port-only cases pass with0failures/skips: Verilator42.37seconds, Icarus157.98seconds, exact official44189196098netlist465.52seconds using matchingPDK/Icarus13withoutSDF. Six SCALE capture hashes/metrics and native phase observations match across all three. Final full non-slow Python1198passed in194.18seconds. All27production image hashes unchanged. PHASE3_METAMORPHIC_SCALE_PHASE.md and phase3_metamorphic_scale_phase_result.json bind sources/images,815intervals, explicit excluded timing, captures/logs/XML and phase evidence.

Ticked only L4with the final report plus earlier LOOP/IDLE/TAP/strictPERMreceipts. This is finite declared rates/modes/mappings/seeds under approved D-191, not universal global scaling, arbitrary unaligned invariance, analog, silicon, unbounded formal or Phase3completion. Updated claim46, phase plan/summary and D-191implementation follow-up; own unit CI/internal aggregator include the new suite. Repository physical-input/official-workflow/generated/source-list/vendor/link and whitespace audits pass. All local runs complete; no watcher remains. Next: publish reviewed groups, confirm mainCI, then actual RTL formal channel/scheduler/rotation proofs plus remaining independent decoder/compiler/FPGA gates. Phase3is still open.

### SCALE publication blocked by automatic review; verified work remains local

Automatic approval review rejected the first SCALE commit command before execution: it judged the earlier exact Git override limited to the PERM milestone and not this later SCALE group, while AGENTS.md prohibits Codex commits otherwise. No commit or push ran; main remainsd8518dc. Do not bypass or retry through an indirect command. All authorized implementation/evidence/audits are complete, including local finite L4checkbox evidence. Request explicit authorization for this exact reviewed SCALE/helper/tests/ownCI/documentation group, then publish in separate commits and inspect mainCI. This is a publication authorization block, not a test failure or unresolved timing failure. Full Python1198PASS, all three simulator timing suites4/4PASS, physical/official-input audits pass; no local watcher remains.

### Publish SCALE/native-phase milestone after fresh exact Git override

The user explicitly approved the pending exact SCALE commit/push override. Rechecked physical inputs, official jobs, generated files, source lists, vendor identities, documentation links and whitespace: all pass. Publish the reviewed tools, tests, ownCI and evidence groups in separate commits, then verify remote main and triggered CI. Existing evidence remains1198PythonPASS and4/4timing cases on both RTL simulators and exact official netlist. Only the finite D-191scoped L4checkpoint is complete; Phase3remains open. Next: actual RTL formal proofs and remaining decoder/compiler/FPGA work. No local simulation/watcher remains running.

## 2026-11-19: Native channel formal proofs and mutation controls pass locally

Continued Phase 3 from published 2083973 with actual producer/port/full-fabric RTL composition. Added formal/channel.sby, verification-only harness and scripts/formal_channels.py. Three ABC PDR unbounded tasks pass: blocking token safety/common generation order, next-clock progress with always-ready consumers, and paired-composition tap noninterference. Arbitrary consumer stalls do not imply eventual delivery. Scope: one HOST_IN producer, four blocking lane consumers, initial reset followed by static accept-all configuration; paired test adds four arbitrary-service taps. No all-route/reconfiguration/whole-chip claim.

Depth40 Z3 covers reach two completed generations and backpressure recovery at steps15/16, and tap drops during active blocking traffic at14. Five ignored scratch RTL mutations (consume without take, overwrite full producer, ignore subscriber, corrupt token, taps blocking release) all yield semantic FAIL with VCD witnesses. Production source hashes remain unchanged. Reproducible runner rejects ERROR/UNKNOWN/missing witnesses; receipt records source/tool/log/witness hashes. Raw logs/build output remain ignored.

Prepared our separate formal workflow with pinned OSS CAD Suite, project venv, bounded job timeout and artifact upload. Official workflows, RTL, physical config, encodings and firmware remain untouched. Added scoped report/receipt and claim47; updated verification/phase progress/summary. No phase exit checkbox ticked: F-CHAN-4 and scheduler/rotation/ownership/pin/host/decode obligations remain open. Repository audit and whitespace checks pass. No unnecessary full simulation rerun for verification-only changes.

Main test44612294855, lint44612295775, docs44612295045 and repo-audit44612295728 are green; unit44612295757 remains in progress at last check. New formal workflow has local evidence only and has not run remotely. Current supplied Git rule reserves commits/pushes for the user; this new formal group remains local. Next: publish reviewed groups under applicable authorization, check formal CI, then prove native pin-RX overrun and actual scheduler/integrated SRAM rotation. All local formal tasks are complete; no watcher is running.

## 2026-11-19: Native RX overrun proof passes with five fault controls

Continued local Phase 3 formal work on unchanged qualified hardware. Added formal/pin_rx.sby, verification-only pin_rx_overrun harness and scripts/formal_pin_rx.py. The actual default-FRAC8 RX drives the actual producer; a matched always-free RX exposes completion intent. Initial synchronous reset followed by deassertion; arbitrary config/restart/live, synchronized pin/previous inputs, TX commands and release. ABC PDR unbounded PASS for completion gating, blocked-completion overrun indication, old token/valid/sequence preservation and exact accepted data/sequence toggle. Independent event condition also checks completion generation/tag. Initial harness used wrong qualification/tag numeric constants; corrected oracle against generated definitions before final qualification, with no hardware edit.

Z3 depth20 covers blocked events and non-event data at steps3/3, and accepted traffic after an overrun at5. Five scratch faults all produce semantic FAIL plus VCD witness: suppressed overrun, RX request while full, erased blocked token, lost event, corrupted accepted data. Production source hashes unchanged. New receipt/report and scoped claim48 explicitly exclude sticky unit flags, BITSYNC merge, pad synchronization and full F-CHAN-4 acceptance. Aggregate formal checkbox stays unchecked.

Extended shared proof runner to accept an explicit engine and enforce unbounded proof success on the new safety task; reran entire channel suite successfully (three proofs, two covers, all five faults caught). Updated both evidence receipts. Our separate formal workflow now runs both suites and uploads ignored logs/witnesses; first remote execution remains pending. Workflow structure/receipt checks, repository audit and whitespace checks pass. No official workflow, RTL, config, generated encoding or production firmware changes. No new full simulation run claimed.

Main test44612294855, lint44612295775, docs44612295045 and repo-audit44612295728 remain green; unit44612295757 is still running. All local proof tasks finished; no watcher remains. Changes remain local under the supplied Git rule. Next: review/publish formal groups with applicable Git authorization, validate remote toolchain, then close RX sticky/BITSYNC integration and actual lane scheduler/rotation obligations. Phase 3 remains open.

## 2026-11-19: Lean sticky integration proved; full-unit status collision retained as open issue

Continued actual native pin-unit composition without changing production RTL. Added verification-only property includes and reproducible scripts/formal_pin_unit.py, which copies native modules to ignored build storage and only inserts property includes (removal restores exact original text). Native assertions stay enabled. Default and qualified-cache lean parameter sets both pass unbounded ABC PDR; both depth16 reachability tasks pass. Five scratch faults (clear beats set, nonsticky overrun, ignored clear, ignored restart, corrupted RX merge data) all fail with VCD witnesses. Flag reset/restart/set/clear priority, RX free gating and merge data are covered under explicit static-config, legal-period, monotonic-live, stable-TX and cache-consistency premises. Added report/receipt/claim49; our separate formal CI runs only completed scoped tasks. Full/BITSYNC and the aggregate phase formal gate remain unchecked.

Full diagnostics were informative rather than silently treated as passes. Initial arbitrary inputs violated legal period/live or idle/stuffing premises. Native Icarus replay reproduced the invalid idle1/stuff2 assertion; idle4alone removed that finite failure. Added documented premises, retaining all native assertions. A broad full proof was interrupted unresolved. The qualified full task then returned FAIL after about95seconds at the native st_clash assertion, step10. Its witness/configuration/source hashes are recorded separately from passing lean evidence.

Reduced the later witness to11input clocks, replayed against original RTL with qualified cache parameters and no formal state initialization. Readback and frame-start status coincide at cycle9 and combined overrun is0. Retained replay uses no stuffing, DELIM0, SJW256, PERIOD738, SAMPLEOFS704 and IDLE_BITS1. Raising only IDLE_BITS to4 completes the finite control. Full configuration/command admission remains under review: not yet a confirmed supported-protocol defect or a justified new restriction. BUGS logs the open native status-arbitration/assertion/contract issue; formal/fixtures/pin_unit_status_collision.json and scripts/replay_pin_unit_status.py reproduce it. Diagnostic script success explicitly does not mean formal-gate success. No assertion removed, architecture weakened or hardware fix adopted.

Main preceding-milestone CI is now fully green: test44612294855, unit44612295757, lint44612295775, docs44612295045 and repo-audit44612295728. New formal groups remain local under supplied Git rule; their remote CI is pending. Repository/official-workflow/qualified-input/generated/source-list/vendor/doc-link and whitespace audits pass. All local attempts have finished or were explicitly stopped; no watcher remains. Next: review/minimize the competing BITSYNC status command sequence against admission contract, then establish a legitimate exclusion or prepare a general loss-accounting fix with appropriate verification and physical requalification. Scheduler/rotation and other formal obligations remain open; Phase3is not complete.

## 2026-11-19: Reduce native status loss to four tokens; generic scratch merge passes pin regressions

Continued the open full-unit finding without editing qualified RTL. Factored native replay generation, added an actual pending-TX stability check and accepted-token/collision instrumentation. Reduced to four accepted tokens at clocks3/5/7/8: LINE0xA001(arbitration), DATA0, SYNC0x5000, DATA0. At clock9, sample and bit boundary/new-frame start coincide; readback plus frame-start status arrive while producer blocked and pending status empty, and native overrun remains0. P25permits this marker sequence; P26requires excess unretained status to set OVERRUN. Thus the retained case establishes a status loss-accounting defect rather than requiring a new protocol-specific admission restriction. Original and minimized fixtures reproduce native assertion failure; idle4controls complete only those finite sequences and are not adopted restrictions.

Added D-192scratch candidate in spikes/phase3_status_merge/status_merge.patch and reproducible scripts/check_status_merge_candidate.py. Preserve independent readback/frame-start/refused intents until arbitration; old pending status first, frame output priority unchanged, direct first status plus existing pending register retain up to two new statuses, excess loss flags overrun. No new state registers; combinational/mapped/timing cost unmeasured. The candidate explicitly replaces the disproven collision-impossibility assertion with a loss-accounting assertion, backed by an independent reference matrix. Main source and its original assertion are untouched. The patch applies only to ignored build copies.

Both original/minimized candidate replays complete with collision overrun1. Matrix checks all64(old-pending x three-new-intent-mask x frame x free)control combinations on actual candidate producer logic before/after one edge; not whole-engine unbounded proof. Three semantic faults (lose second pending, suppress overflow, ignore older pending data) fail the matrix as intended. Existing FULL1pin suite passes60/60with0failures/skips on Icarus(15.82s simulation runner)and Verilator(3.95s); native qualified cache interfaces are enabled by the existing harness. Candidate/fixture/runner/source/log/XML hashes recorded in phase3_status_merge_candidate_result.json and refreshed native replay receipt. Full native formal remains FAIL; no receipt reclassified as PASS, no phase exit box ticked.

Updated BUGS, claim50, phase summary and detailed candidate evidence; historical admission uncertainty is explicitly followed by the minimized result. Added narrow .gitignoreexception for compact formal JSONinput fixtures so these essential replay inputs are publishable; raw proof/wave/build output remains ignored. Repository official-workflow/qualified-input/generated/source-list/vendor/doc-link and whitespace audits pass. All local simulations/minimization finished; no watcher remains. Changes remain local under supplied Git rule. Next: prove candidate status conservation/retention beyond one transition, update full-unit oracle for second-status enqueue, close remaining native integration assertions and whole-chip/protocol regressions, then measure physical impact and requalify through unchanged official GDS before any source adoption. Phase3is still open; Phase2physical baseline unchanged.

## 2026-11-19: D-192 candidate passes unbounded queue/full-unit proof and55-case chip suite

Continued the non-adopted status-merge repair on ignored copies only. Added formal_status_queue.py with a source-extracted actual producer/status-update cone, explicit reset/active semantics and guards against unreviewed additional state writers. Independent list oracle checks output/tag/data, pending token/order and exact loss on arbitrary intent/data boundaries, without traffic/fairness/configuration assumptions there. ABC PDR unbounded PASS; depth12Z3 covers PASS. Original-source cone and three corrupted candidates all fail with real VCD witnesses. Report binds tool/source/patch/extracted/property/runner identities; original native failure remains a failure.

Added formal_status_candidate_integration.py for the actual candidate FULL1unit with qualified cache parameters and prior explicit static legal configuration/interface premises. Updated only the scratch historical pending-data property for the legitimate second-status enqueue; the independent list oracle separately establishes the correct retained token. All assertions present in candidate enabled, including its explicit loss-accounting replacement for the disproven impossibility assertion. Unbounded PDR PASS. First cover attempt reached6goals but failed an abstract triple-intent goal: actual engine cannot generate it. Retained that cover in the arbitrary-boundary cone, and proved triple-intent impossibility as an assertion(not assumption)in actual integration. Final PDR and all6depth16integration covers PASS. No actual safety assertion was removed to pass. Own separate formal workflow includes candidate-labeled checks/artifacts; official jobs untouched, remote execution pending.

Ran exact candidate through all55selected chip/completeL3/rotation/Phase3ACK-memory-SPI-1Wire-PS2-UART-recorded-capture/metamorphic modules under Verilator:55PASS,0FAIL,0SKIP in514.67seconds. Required independent sigrok decodes pass. Initial escalation approval review timed out without a safety finding; normal-sandbox attempt then hit libusb initialization and was stopped rather than counted as design failures. Retried through the compact local regression wrapper with required decoder access; completed successfully. Added reproducible scripts/check_status_candidate_chip.sh. Existing60/60Icarus and60/60Verilator full pin-suite evidence remains bound to the identical candidate patch. No new gate-level, physical or silicon claim.

Updated formal/candidate reports, both generated formal receipts, aggregate XML/log/script/testbench/patch evidence, claim51, D-192, BUGS and phase progress. No phase exit box ticked; main F-CHAN-4still uses unfixed qualified hardware and other formal/compiler/FPGA gates remain open. All repository qualified-input/official-workflow/generated/source-list/vendor/doc-link and whitespace audits pass. No main RTL/config/spec/macro/official job edits. Current local candidate functional/formal checkpoint is complete; physical area/setup/hold/electrical/antenna/routing evaluation and unchanged official GDS requalification must precede adoption. Local physical flow tools are not available in this environment; remote publication/action remains subject to the supplied user-run Git rule. Changes remain local. All proof/simulation attempts finished or explicitly stopped; no watcher remains.

## 2026-11-19: D-192 physical screen ready for dispatch

Prepared the separate manual status-merge-screen workflow. Local staging verified that the candidate changes only trw_pin_bs.v and retains the qualified 8×4 configuration. The workflow checks positive functional setup reserve, at least 50 ps fast hold, zero timing and electrical violations, fresh antenna counts and congestion before detailed routing. Reviewed upstream support-tools changes and pinned the current compatible snapshot.

All 49 CI-helper tests passed. Repository and whitespace audits passed. No phase checklist item was ticked. The physical run is pending publication and dispatch under the user-run Git rule. See [screen readiness](reports/PHASE3_STATUS_MERGE_SCREEN_READY.md) for the reviewed commands and acceptance criteria.

## D-192 screen passed on published main

Published the five reviewed groups through cbd2665. Manual screen 44633793811 passed all steps, including the fresh timing and antenna audit. Formal 44633782784, unit 44633782886, test 44633782913, docs 44633782587, lint 44633782674 and repo-audit 44633782630 passed on the same revision. No phase exit checkbox changed. Next, take the exact patch through the unchanged official GDS workflow on a separate candidate branch and review extracted timing, DRC, antenna, LVS, precheck and gate-level results before adoption. The patch applies cleanly to cbd2665.

Prepared a detached candidate checkout at /tmp/tripwire-d192-gds.FkcWm6. Its physical inputs match the screened candidate receipt and its official workflows match the frozen hashes. Only src/trw_pin_bs.v differs from cbd2665. No checklist changes. Next action is user-run publication of this exact checkout on a dedicated branch, which triggers the official GDS workflow. The detailed screen artifact has not been retrieved locally.

With explicit user approval, published the isolated RTL candidate as 76d8c82 on tripwire/d192-status-merge. Official GDS run 44672634790 started on that commit. The initial automatic approval review timed out, and the narrower push retry succeeded after the local commit. No phase gates ticked. Next, review the official jobs and extracted physical evidence before adoption.

## 2026-11-20: Official D-192 failure diagnosed from routed artifacts

Downloaded GDS_logs for 44672634790. Detailed route, KLayout DRC, LVS and antenna all report zero violations. The slow extracted setup checker is the blocker, with -1.342952 ns worst slack and nine violations. Fast hold is +0.166769 ns with zero hold violations across all corners. Precheck, gate-level tests and viewer were skipped. No adoption or checklist changes. Next, compare the two configuration-latch startpoints and their destination cones against the qualified baseline before choosing a repair.

The nightly fire-period-2 job failure also reproduces locally with sigrok access. The first four failures include guarded I2C recovery, delimiter tracing and ACK path checks. Observed START response and write ACK response take three clocks against two-clock bounds. Treat these separately from physical timing and verify which workload bounds are scheduler-specific before editing.

Compared the D-192 routed endpoint names with the qualified baseline timing summary. Slow setup went from +0.163304 ns functional reserve to -1.342952 ns worst slack. Eight failures start at U0 bitsync_active: seven land in U2/U3 RX timer state and one in fabric consumer c3 last_seq. The ninth starts at U0 configuration word 4 bit 1 and ends at U0 producer tok[14]. The worst path includes an inserted hold delay cell contributing about 0.797 ns at slow corner, so the evidence points to both logic and physical repair effects. Full baseline path reports are absent from the local submission archive. Recheck the mapped cone and hold-cell placement before testing a timing change. Nightly ACK and delimiter tests instantiate Chip without a fire-period argument and therefore inherit the nightly environment, while their assertions retain native bounds. Preserve the alternate-scheduler failures pending a separately validated budget. No checklist item changed.

Follow-up on D-192: the worst extracted path arrives at 22.379742 ns versus 21.036789 ns required. Immediately after the U0 mode latch it traverses a buffer, hold8937 (0.796733 ns), and several distribution buffers before the logic cone. The official 46-STAMidPNR-3 raw metrics cover only the typical corner and report zero setup violations there. The slow values visible in that step's state are inherited from earlier steps and cannot be used as fresh measurements. The local baseline archive has summary metrics but lacks the per-path STA reports. A timing experiment should compare a targeted launch/distribution change against both the U0-to-fabric-to-RX-timer cone and the independent U0 producer path, with all-corner hold and setup measured after extraction. Separately verified that nightly's Chip default reads the environment while the compiler reaction query evaluates every clock. Keep the native deadline unchanged and derive a scheduler-aware budget over both initial parities before changing the fallback checks. No RTL, tests, workflows or phase checkboxes changed.

## 2026-11-20: Derive scheduler-aware I2C reaction bounds

Added an opt-in fire-period-2 compiler response analysis. It enumerates both input arrival phases, gates EVAL while allowing EXEC every clock, and includes eligibility in loop detection. Native query behavior and bounds remain 4 clocks for address ACK and 2 for write ACK. The alternate scheduler gives 5/3 for both I2C memory images, checked against the independent lane/fabric model across every query case. Focused response tests: 41 passed. Whole-chip fallback ACK and delimiter budgets remain open, and nightly assertions were left in place. No phase checkbox changed.

The whole-chip ACK workload tests now select compiler response bounds using the model's actual EVAL cadence and compose the existing pin budget. Native exact 4/2-clock assertions and wire checks remain. Alternate results must match an enumerated reaction latency and satisfy the same wire-level checks. Fallback ACK workload: 32 passed. Native ACK and compiler response tests: 73 passed. Repository audit passed. Delimiter and guarded recovery fallback failures remain open. No phase checkbox changed.

## 2026-11-20: Validate delimiter and guarded recovery across both scheduler modes

Updated the delimiter monitor to allow at most one additional clock for a fallback lane's next EVAL. Pin consumption remains one clock, as does native lane consumption. The first fallback rerun reached the later assertions and found 36 final STOPs whose guard settling was outside the observation window. Extended recovery observation on the released bus after controller completion while retaining the existing 30-clock deadline measured from each delimiter and the pre-first-rise check. All 220 delimiter and recovery tests pass in each scheduler mode. No phase checkbox changed. Next, confirm the complete fallback nightly job and continue D-192 slow setup diagnosis.

## 2026-11-20: Dispatch full nightly and correct candidate formal patch direction

Dispatched nightly 44793036354 on ee21bf8 to confirm the scheduler fixes. On that revision repo-audit, docs, lint, test and formal had passed and unit was still running when first checked. Reproduced candidate formal run 44672634769's patch reversal in a temporary copy: GNU patch --batch automatically reverted already-patched RTL to the baseline hash. Both formal runners now verify hashes and select direction explicitly. Queue safety, reachability, the baseline and mutation controls, full-unit safety and all cover checks passed with both baseline and candidate inputs. Tooling changes are local. No physical source or checklist changed. Next, review nightly and carry the formal runner correction into the next candidate revision alongside a separately validated timing repair.

Identified the unit regression in 44787221018: adding a required fire_period argument broke the 22 existing ACK monitor callers. Restored the native default and retained explicit cadence in the whole-chip ACK workload. Monitor and compiler suites pass 63 tests, and the monitor suite passes all 22 with the fallback environment set. Nightly 44793036354 is still running on the earlier revision. No checklist changes. Next, verify CI on the corrected revision and continue the physical timing diagnosis.

Nightly 44793036354 failed on ee21bf8 with the already-fixed ACK helper API plus five delimiter monitor fixture regressions. Passed cadence explicitly from real chip workloads and preserved a native default for synthetic fixtures. Combined synthetic monitor checks: 32 passed. Fallback delimiter/recovery and controls: 230 passed. No checklist changes. Next verify complete nightly on the corrected commit. The separate formal runner changes remain local.

Consolidated the official D-192 failure and extracted path evidence in PHASE3_STATUS_MERGE_OFFICIAL_GDS.md. On 941a6b0, test, lint, docs, formal and repo-audit passed. Unit and nightly 44797186909 were still running. No phase exit checkbox changed. Next is the nightly verdict and a measured mode-launch/distribution experiment on a separate candidate.

## 2026-11-20: Evaluate an earlier BITSYNC queue data select

The older root-clock mode FF trial regressed ideal critical timing. Tested a smaller change in ignored build/d192-early-status-select: choose st_wait_data using output eligibility before st_new, because every write of that value already requires a new status. ABC PDR queue safety and full qualified-cache unit safety pass, along with both cover tasks. Generic isolated BITSYNC synthesis changes 3494 to 3485 cells with the longest topological path still 95. No physical timing improvement established and the experiment is not a fix for the failing cross-unit mode path. Production RTL and official workflows untouched. On 941a6b0 the previously failing Python unit job passed; the RTL jobs and both nightly jobs remained in progress. No exit checkbox changed. Next compare a design-level timing experiment on the cross-unit cone and the local producer endpoint, and review full nightly.

Traced the worst D-192 setup path through two routed gates shared by uo_out[5], consistent with same-clock output feedback into U3's RX timer. Seven hold-delay cells contribute 4.839 ns of reported slow-corner cell delay along the path. Future timing trials should preserve output feedback latency and recheck the hold endpoints that drove those repairs. Nightly and both RTL unit jobs were still running at the latest check, while the Python unit job passed. No phase checkbox changed.

Tested an isolated pad-select variant in build/d192-pad-select/trw_pins.v. It precomputes mutually exclusive A/N owner masks with A priority and uses a flat reduction for the late level and enable signals. The archived owner-OR trial combines selections per unit, so this is a distinct mapping input, still subject to the earlier antenna risk. Yosys proved all 83 equivalence points with induction at NU=4 and NU=6, preserving immediate pad feedback. Generic NU=4 mapping went from 1154 to 1147 cells. Max output data-to-pad logic depth, including pad 5, went from six to five gates. Overall module depth remained nine. No physical timing, RTL adoption, or checklist change. Both nightly jobs and both RTL unit jobs are still running. Next compare full-design mapping and then measure extracted setup, hold and antenna before considering adoption.

Full-design generic Yosys mapping completed on D-192 with the existing and experimental pad mux. Both used the complete Verilog source set with SRAM and clock gate macros treated as black boxes. The module-only improvement reversed after flattening: 31866 to 31869 cells, U0 mode to uo_out[5] from 8 to 9 logic levels, and maximum U0 mode to U2/U3 RX timer D from 61 to 65 levels across 48 timer bits. These are structural estimates. Do not spend a physical run on this variant on present evidence. The first local mapping attempt omitted the SRAM and clock gate declarations and was corrected before collecting either result. Nightly fallback passed on 941a6b0, as did Python and Verilator unit jobs. Full nightly and remaining RTL unit job were running at the last check. No checklist item changed. Next evaluate a different cross-unit timing decomposition against the full design before screening.

## 2026-11-20: Nightly green and RX zero-test experiment

Corrected nightly run 44797186909 passed both jobs on 941a6b0. Python and Verilator unit jobs passed, with Icarus still running when checked. Tested moving the receive timer zero tests ahead of its start-versus-timer mux in build/d192-rx-zero. Yosys proved all 307 module equivalence points at default fraction width. In the generic flattened chip experiment, U0 mode to U2/U3 timer depth increased from 61 to 69 and total cells from 31866 to 31938. The variant source was read later than the baseline source, so this is a triage result rather than an isolated timing delta. No positive mapping signal to justify screening this variant. No production RTL or workflow change. No checklist item changed. Next focus on the actual routed clock and hold paths or an independently equivalent pad-feedback decomposition with consistent source ordering.

Matched-order full-chip rerun confirmed the RX zero-test variant result: 31938 generic cells, level 9 to uo_out[5] and level 69 to U2/U3 RX timer D, versus the D-192 reference's 31866/8/61. Tested a root-clock flop for the single cached BITSYNC mode predicate in build/d192-root-mode. It updates only on a word-zero write and captures reset-qualified mode data, matching the gated latch's write/reset semantics in the finite comparison. Archived phase replay passed 665760 comparisons each for full and lean configurations. Matched-order full-chip generic mapping gives 31764 cells, level 9 to uo_out[5] and level 63 to the timer. Moving the launch off the gated clock may affect clock insertion and hold repair, which generic depth does not measure. Results are mixed and require physical evidence. No production RTL, workflow or phase checkbox changed. The remaining Icarus unit job was still running when checked. Next compare the root-clock candidate's physical launch/repair behavior before considering official routing.

Packaged the root-clock mode experiment under spikes/phase3_status_merge/root_mode. Applied the patch to a fresh 76d8c82 snapshot, verified the exact tested hash and confirmed that only trw_pin_cfg.v differed. Icarus full pin-unit regression passed 60/60 on the resulting D-192 plus root-mode sources. The nightly verdict remains green, and Icarus unit on 941a6b0 was still in progress when checked. No phase checklist change. Next measure the experimental candidate with the qualified physical flow and compare extracted margins before adoption. The candidate is local.

Added an opt-in root-mode variant to the diagnostic status-merge-screen workflow. It uses the existing D-192 staging/qualification checks plus the hash-bound root-clock patch. The staging test confirms that only trw_pin_cfg.v differs from the original D-192 trial. Both configurations remain on the same qualified 8×4, 20 ns recipe. Staged BITSYNC and configuration RTL match the isolated tested snapshot byte-for-byte. All 50 CI-helper tests and repository audit passed. No physical run or phase checkbox change. Next publish the diagnostic files and dispatch status-merge-screen with variant=root-mode, then inspect the measured margins before detailed routing.

Re-staged root-mode in a fresh directory and rechecked both patched RTL files byte-for-byte against the tested snapshot and config.json against the qualified source. Unit 44797166882 still has the Icarus RTL job in progress, with both other jobs passing. Publication remains the next dependency for the root-mode physical trial. No phase checkbox changed.

Published the approved root-mode diagnostic files as 474272a on origin/main. Dispatched pre-routing screen 44801334512 and confirmed it is running on that revision. No phase checklist item changed. Next review all-corner timing, hold, electrical, antenna and congestion results before deciding whether to route the candidate.

Root-mode run 44801334512 reached official prerequisite installation with no reported failure. The companion repo-audit and lint checks passed. Independently checked the local formal runner correction against both known RTL source states and a modified hash. Both known inputs yielded identical baseline/candidate bytes and the modified input was rejected. All 50 CI-helper tests passed. No phase checkbox changed. Next review the screen gates and compare the measured paths with the first D-192 trial.

Proved four-unit pad mux owner/readback, A-over-N and output-enable selection against a selected-owner reference after initial reset. Unbounded ABC PDR safety passed and both bounded drive covers reached. Initial AIG generation rejected undefined logic bits, resolved with symbolic setundef after mapping. This is partial F-OWN-1 evidence because open drain is a separate unit property. No phase checkbox changed. Root-mode screen 44801334512 reached engine installation without a reported failure; audit, lint, docs and formal passed. Next review the physical screen and close the remaining ownership composition proof.

The root-mode screen reached the native pre-routing physical flow. Added the open-drain composition proof for F-OWN-1 on actual pin-unit plus pad-mux RTL, covering both full and lean parameter sets. Both unbounded safety tasks and both depth-eight driven-pad cover tasks passed. The wrapper assumes initial reset and permits arbitrary config and other-unit outputs. Combined with the owner-selection proof, this supplies local F-OWN-1 evidence under the documented pin A open-drain contract. The aggregate formal checkbox remains open. Next review the screen metrics and move to other formal properties while physical qualification continues.

## 2026-11-20: Prove the two-lane SRAM rotation

Added scripts/formal_sram_rotation.py and a property include for the actual trw_chip RTL. After an initial reset, unbounded ABC PDR checks rotation order, off-slot enable suppression, the unused slot, and complete command selection. SRAM read data is symbolic after removing the hard macro, which the formal engine cannot elaborate. The original full cover task and the phase-only cover both passed, reaching all four slots within eight steps. This is F-ROT-1 slot-routing evidence with requester readiness and memory behavior outside scope. Root-mode screen was still in the pre-routing physical flow at the last check. No phase checkbox changed. Next review physical results and continue lane scheduler proof work.

Root-mode screen 44801334512 completed the physical stages and failed its fresh audit because U3 b_in driver _25615_/Y has fanout 9 with limit 8 at every corner. Zero overflow and antenna; +0.917259 ns estimated slow functional setup and +0.125274 ns fast hold. The worst setup path still starts at U0 mode, now a root-clock flop, and ends at U2 RX timer. No route launched. Also ran a scratch scheduler selection proof: lowest eligible slot and routine priority, plus EXEC handoff, passed unbounded with both arbitration covers reached. A broader standalone run hit the existing output-load/full assertion with arbitrary external fabric inputs. The narrow experiment excludes unrelated native assertions and is not evidence for the full lane integration. No phase gates ticked. Next investigate U3 B input fanout and lane interface premises.

Traced the nine U3 B-input loads in the audited netlist to seven logic inputs, one hold-delay input and one antenna diode. Compare the earlier checkpoints to locate the repair stage that crosses the limit before selecting a logic change.

Compared archived root-mode netlists stage by stage. U3 B input starts at eight loads. Post-CTS hold repair replaces one direct load and leaves eight through post-global-route timing repair. The final antenna pass adds the ninth load. The pinned Liberty defaults to eight, while the flow's design-wide target is ten. A scratch RX event qualifier rewrite passed 274 Yosys equivalence points but isolated mapping retained three B input loads and increased cell count from 667 to 701. Did not adopt the rewrite. Next evaluate a tighter implementation fanout target with one load of headroom as a scoped diagnostic, with all existing final gates kept. No phase checklist item changed.

Prepared the root-mode-fanout7 option in the diagnostic workflow. Staging changes only the isolated candidate's MAX_FANOUT_CONSTRAINT to seven, and the audit checks that the native flow resolved that value. All 51 CI helper tests, including the config-only staging regression and baseline audit during staging, passed. No production inputs, official workflows or phase checkboxes changed. Next publish the diagnostic group and dispatch the fanout-seven screen. The local project venv has no LibreLane and Docker is unavailable, so the pinned physical run remains pending.

Counted direct input loads on standard-cell-driven nets across archived root-mode checkpoints with Yosys Liberty port directions. Immediately before final antenna repair, 2,304 drivers had eight loads and none exceeded eight. Afterward, 2,303 had eight and only _25615_/Y had nine. This quantifies the potential scope of a design-wide target of seven and motivates checking repair cell count, congestion and timing against the archived run. The fanout-seven diagnostic is still local. GitHub status could not be refreshed because the API connection failed. No phase checklist item changed.

Added native implementation cost metrics to the status-merge screen result before and after final antenna repair. Validated against run 44801334512: 43,183 to 43,189 standard cells, 646,211 to 646,244 µm² of standard-cell area, 12,315 timing repair buffers at both checkpoints and six final antenna cells. All 51 CI-helper tests and git diff --check passed. The diagnostic awaits publication and dispatch; no phase checkbox changed.

Published the three approved diagnostic files as 4afb1be on origin/main and dispatched root-mode-fanout7. Run 44854556261 is in progress. No phase checkbox changed. Next compare all-corner timing, electrical, antenna, congestion and implementation cost with run 44801334512.

Run 44854556261 completed isolated candidate staging and reached official dependency installation. In parallel, reran the scratch scheduler proof with the native lane assertions enabled. Unbounded safety and both arbitration covers passed under initial reset and a fabric premise that a released token stays released while its producer sequence is unchanged. The real fabric/host configuration composition still needs to establish that premise; this result does not close scheduler verification. No phase checkbox changed.

Screen 44854556261 reached native pre-routing hardening. Proved the scheduler's fabric premise separately on actual trw_fabric and trw_chan_port RTL. With initial reset and arbitrary fabric traffic and configuration writes, ABC PDR proved for all nine producers that all_taken cannot fall while the producer's sequence is unchanged across a non-reset edge. A Z3 cover exercised enabling a blocking HOST_OUT subscriber on a valid released lane token. This discharges the standalone scheduler proof's release premise at the fabric boundary. Both scratch proofs remain local; scheduler flag dependency and the aggregate formal gate remain open. No phase checkbox changed.

Ran a scratch F-SCHED-2 proof on actual lane RTL with the proved fabric release premise. ABC PDR proved that PEND equals the flag targeted by the current EXEC write, that otherwise-eligible slots are blocked exactly when their mask depends on that pending result, and that EXEC commits the ALU flag value. Z3 reached both arbitration covers and a same-flag clear/set overlap. This checks the one-cycle pending interlock; actual eligibility afterwards still depends on the new value and other guards. No hardware change or phase checkbox change. Root-mode-fanout7 was still in native pre-routing hardening. Next make the scheduler proofs reproducible in tracked files and review the physical result when available.

Made the F-SCHED-1 and F-SCHED-2 lane checks and supporting nine-producer fabric release proof reproducible via scripts/formal_scheduler.py. Both ABC PDR safety jobs and both Z3 cover jobs passed. Covers include enabling a blocking subscriber, both arbitration outcomes, and same-flag clear/set overlap. The proof runs on instrumented copies and preserves production RTL and official workflow files. No phase checklist item changed.

Published the scheduler proof group as fd57f9b on main. A clean export of that commit passed all four proof and cover tasks using the project venv and OSS CAD Suite. The fanout-seven run remained in pre-routing hardening at the last check.

Reran and published the pad mux and full/lean open-drain proofs as f672d2a. All six local safety/cover tasks passed. Automatic review declined the separate formal workflow integration, so its draft was removed and the push contains only proof files. Reproduced the F-HOST-1 contract mismatch at the decoded SPI boundary with Icarus: with both lanes running, slots were blocked while pin configuration and SRAM write strobes were issued. Logged in BUGS.md. The top-level SPI replay and shared-resource write policy remain open. No production hardware or workflow file changed and no phase checkbox changed.

Reran SRAM rotation from the checked-in RTL and local proof runner. ABC PDR safety and the Z3 reachability task both passed. Independently reproduced the host write discrepancy over actual SPI with the chip RTL: lane 0 remained running, slot write stayed blocked, a pin-configuration strobe was observed, and a write to SRAM word 511 read back as 0x9dbc. The scratch test checks the RUN readback including LIVE. Fanout-seven run 44854556261 passed native hardening and failed only fanout checks in both repeated audit views at all three corners; detailed evidence download is in progress.

Published SRAM rotation proof and host audit evidence on main as 135e6d5 and c0b6db0. Extracted available fast and slow PnR reports from the downloading fanout-seven artifact. Each repeat lists five clock buffers at eight loads against the diagnostic limit of seven; U3 is absent. The full artifact is needed for complete cost and corner comparison. Preserve the failed screen and compare against the original qualified constraint policy on the same saved views before planning another hardening. No phase checkbox changed.

Recovered the complete fanout-seven audit summary and all twelve checks reports using ranged artifact reads. All reports agree on five clock buffer outputs at 8 loads against limit 7, with zero antenna and preceding overflow. Compared with root-mode, standard-cell count rose 1,524, including 1,436 more timing repair buffers, while slow functional setup fell to +0.206176 ns and fast hold to +0.073803 ns. Set aside routing this global fanout-seven build and prioritize a targeted U3 B-input load reduction on the higher-margin root-mode candidate. No phase checkbox changed.

Tested a targeted B-edge sharing rewrite in scratch. Yosys proved 1,659 lean and 2,868 full pin-unit equivalence points. Isolated B-input loads improved from two to one, but matched full-chip flattening left U3 unchanged and added one U2 load. No physical launch or adoption. Next look for a rewrite that reduces U3 fanout in the flattened candidate, or obtain a native checkpoint-level diagnostic for the single offending net. No phase checkbox changed.

Traced U3 B to seven logic inputs and one history-flop input in the native synthesis netlist. Reused the native archived ABC DELAY 0 script and constraints in matched local chip synthesis. B-edge sharing changed U1/U2/U3 loads from 3/4/4 to 4/4/3. This proxy still misses the exact native U3 baseline of eight, so a pinned synthesis-only comparison is the next physical dependency. Main formal, lint, repo-audit, docs and test passed on c0b6db0 at the last check; unit was running. No new physical job or phase checkbox change.

Reran the status queue and full-unit candidate proofs with the hash-bound patch direction. Safety, reachability and expected negative queue controls passed. Published the three runner files as 222de14. Official workflows and production inputs were untouched.

Published e7b3bc8 and started the pinned synthesis-only root-mode pair. Baseline 44863436159 in progress, edge-sharing 44863438174 pending in the custom diagnostic concurrency group. The two copies differ only in the equivalent pin RX/unit rewrite and use identical native config and engine. The mapped-load reader recovered 7/5/7/8 loads from the archived native netlist, and all 52 CI-helper tests passed. Next verify the new baseline against those counts and compare all four units before any routing. No official workflow, production hardware or phase checkbox changed.

Verified pinned synthesis receipts from 44863436159 and 44863438174: 7/5/7/8 versus 2/4/3/2 B-input loads, 29,656 versus 29,652 mapped cells, identical tool identities and merged config. Enabled full pre-routing for the exact B-edge synthesis input set, reran all 52 CI-helper tests, published ff4c0f5 and dispatched 44864256912. No production or official workflow changes and no phase checkbox change. Next audit post-repair fanout, timing, antenna and overflow before detailed routing.

Verified all candidate input hashes against synthesis receipt 44863438174. The exact staged B-edge source passed 60/60 lean and 60/60 full pin-unit Icarus cases. Started the 22-case chip Verilator run. The sandboxed sigrok produced an empty UART decode after the waveform checks passed; the same VCD decoded outside the sandbox. Launched an isolated rerun with sigrok enabled outside the sandbox, and UART TX/RX plus MIDI passed at the latest check. Published scheduler proof scope to CLAIMS.md in db1371d. Screen 44864256912 remains in native pre-routing hardening. No phase checkpoint changed.

Generated the F-DEC-1 field-slice assertions from YAML against the extracted lane declarations. Yosys SAT passed all 52 assertions over arbitrary slot and routine words, and an injected tag corruption failed. Published the checker and scoped claim as 4bda1dd and 1a12a66. This check does not cover execution or opcode dispatch. Exact candidate Verilator L3 with independent decoding reached its 22nd case with the preceding cases passing. Screen 44864256912 remains in pre-routing hardening. No phase checkbox changed.

Exact B-edge Verilator L3 with sigrok enabled outside the sandbox completed 22/22 with no skips. Added and ran a scoped tripc-to-tripsim campaign: 10,000 generated acyclic two-lane programs, 29,819 tagged tokens per cadence, exact outputs and per-stage firing counts at periods one and two. No general deadlock/overrun certificate or Phase 3 checkbox change. B-edge screen 44864256912 is still in native pre-routing hardening.

Published the pipeline campaign runner and scope as 90b33d9 and eb6df5f. The focused compiler suite passed 220 tests with the separate existing 10,000-snapshot test deselected. No production sources or workflows were changed.

Verified the locally saved B-edge XML receipts contain 60 lean, 60 full and 22 whole-chip passing cases with no failures or skips. Added their hashes and scope to the physical evidence report. At the status check B-edge native pre-routing, main unit, formal and test were in progress, and main repo-audit, docs and lint had passed on eb6df5f. No phase item ticked. Detailed routing depends on the B-edge screen's results.

Published the D-192 physical and RTL evidence report as b1bdd03. The push was docs-only.

Rechecked Phase 2 closure and the active Phase 3 diagnostic. The current main production RTL, macro, info.yaml and official GDS workflow match qualified revision e19556e. The BITSYNC replacement still needs fresh qualification. Run 44864256912 remained in native pre-routing, before the final audit. On b1bdd03, formal, test, docs, lint and repo-audit passed and unit 44866314391 was still running. No further candidate change or detailed route was started.

B-edge screen 44864256912 passed all pre-routing gates. Retrieved the audit summary and verified its input and engine receipt hashes. Slow functional setup reserve was +2.042368 ns and fast hold was +0.114573 ns, with zero audit failures, antenna violations and preceding full-route overflow. The screened inputs match the synthesis artifact byte for byte. Published the exact four-file RTL candidate as ad30aad to isolated branch tripwire/d192-b-edge. The unchanged official GDS workflow 44871062205 started on that push. Main remains on the qualified baseline. Next inspect detailed route, extracted timing and all official jobs before considering adoption. No phase checkbox changed.

Official candidate run 44871062205 is in Build GDS. Candidate branch lint and docs passed. Formal, test and unit were still running. Repo-audit 44871062212 rejected src/trw_pin_bs.v because the branch intentionally differs from the frozen qualified manifest. The audit is working as designed and stays in place. No candidate or workflow edits while hardening runs, and no Phase 3 checkbox changed.

Checked candidate CI while official GDS 44871062205 remained at Build GDS. Candidate formal 44871062203 failed elaboration because the RX wrapper still connected b_prev. Updated the proof-only wrapper and runner, then verified safety, reachability and all five expected fault controls on both the baseline and an isolated export of ad30aad. Pushed 6a33678 to main only. The isolated candidate's remaining formal jobs are rerunning locally with the adapter. The frozen baseline repo-audit rejection on the candidate branch still stands. No phase checkbox changed.

Finished the isolated ad30aad formal rerun with the RX adapter. RX safety and reachability, lean pin-unit tasks, status queue, and qualified full-unit safety and reachability all passed, with expected fault controls rejected. GitHub's original candidate formal result remains red on ad30aad. Main CI on b1bdd03 was all green. Candidate GDS, unit and protocol test were still running at the latest query. No Phase 3 checkbox changed.

Closed the NEC repeat case's local sigrok gap by correcting its probe to actual ui0 and decoding the captured waveform. The exact B-edge RTL passed the selected Verilator case and direct sigrok emitted one Repeat code. Published test 5764dec and decoder inventory b2dda4a. Eighteen L3 cases now invoke sigrok. DShot and HDLC remain protocol-level gaps in that suite. Compiler negative controls for host backpressure and competing urgent slots passed at both scheduler cadences along with the complete 28-case reaction suite. Published 7487a66. The official candidate GDS was still running at the status check, and no production inputs, workflows or phase checkboxes changed.

Ran the DShot and HDLC L3 cases on exact B-edge RTL with the installed sigrok timing decoder. DShot passed five packets at each of four rates, including measured bit duty, frame spacing, payload and checksum. HDLC passed the measured flag/stuffed-bit comparison with an independent CRC-CCITT calculation, plus the original model and loopback checks. Both selected Verilator cases passed and three sigrok-helper tests passed. No new gate-level result or phase checkbox change. Candidate unit, test, lint and docs were green. Official run 44871062205 remained in Build GDS.

Verified the archived official Phase 2 final netlist by its published SHA-256 (537f41ad…bcc9). Started a local gate-level replay of the updated DShot, HDLC and NEC decoder cases using this exact netlist, matching cached cell models and Tiny Tapeout Icarus 13, with sigrok enabled outside the sandbox. The compiled replay entered DShot. These checks cover the qualified baseline only. Candidate run 44871062205 remained in Build GDS at the status check. No phase checkbox changed.

Reconciled Phase 3 exit status for the project update: five of eleven boxes checked. Candidate official GDS remained in Build GDS, the qualified-netlist decoder replay was on DShot, and latest main unit 44874619199 was running with formal/test/lint/docs/repo-audit green. No checklist changes.

November 26 status review: official B-edge GDS 44871062205 failed after detailed routing on extracted slow setup (−0.890324 ns). Final routing DRC and antenna counts are zero, fast hold is +0.106438 ns, and downstream jobs were skipped. Qualified-baseline DShot and HDLC decoder replays passed. NEC has no completed local result. Latest main unit passed and nightly 45869824632 is green. No Phase 3 boxes changed.

Mapped all six B-edge extracted setup failures to U0 PERIOD[1], five fabric last_seq endpoints and one BITSYNC ts_p endpoint. All pass through hold10175. Documented the extracted path evidence. A scratch root-clock prototype for the full unit's eight fractional PERIOD bits passed 665,760 phase comparisons each for full and lean configurations against the exact B-edge reference. Production files and official workflows are unchanged. The restarted qualified-netlist NEC replay is pending. No Phase 3 box changed.

Confirmed Yosys infers direct root-clock enabled flops for all eight fractional PERIOD bits on the full-unit scratch trial and retains latches in the lean unit. The exact staged full pin RTL passed all 60 Icarus cases and all 53 CI helper tests passed. Published the diagnostic-only staging patch and inputs as 4a4fec9 and started pre-routing run 45889902134. Qualified production inputs and official jobs are untouched. NEC routed replay remains unconfirmed. No phase checkbox changed.

Added a reproducible bounded TX cursor/LATE proof for a single LEVEL or OE action, delays 0–3 ticks, prescaler encodings 0–1 and issue on active clocks 1–3. Yosys proved the 12-step checks on full and lean native TX, and rejected both one-clock-late oracle controls. The previous NEC gate replay exited without XML; started a new managed run against the verified official netlist. Fractional-period physical screen 45889902134 remained in progress at the latest check. No phase checklist item changed.

Extended the bounded TX cursor proof to a delayed LEVEL followed by a held OE command. Both full and lean variants proved exact acceptance and output edges through depth 14, and both offset-deadline controls failed as expected. NEC Icarus process 467622 was active on the qualified netlist at the status check, with no result yet. Fractional-period screen 45889902134 remained in native physical implementation. No phase checkbox changed.

Extended the queued TX proof to same-pad LEVEL arbitration. The later LEVEL wins on a shared edge without an intermediate pulse, and a positive second delay retains the first level until the next deadline. Both native configurations passed at depth 14, with shifted-deadline controls rejecting. NEC remained CPU-active at the process check and the fractional-period screen was still in native pre-routing. No phase checklist item changed.

Closed the Phase 3 protocol-level sigrok checkpoint. NEC completed 1/1 on the hash-verified official netlist, and sigrok independently emitted one Repeat code from the saved waveform. Verified all three targeted XMLs and recorded hashes alongside required-sigrok routed run 44123392388. Fractional-period screen 45889902134 remained in native pre-routing. This brings the exit checklist to six of eleven.

Extended bounded TX verification to consecutive SYNC, GAP and LEVEL commands. Both full and lean configurations passed the 18-step clock-count reference and rejected the shifted deadline. All preceding single-action and queued scenarios passed again. Screen 45889902134 remained in native pre-routing at the status check. No phase gate changed.

Proved the extracted TX cursor arithmetic with symbolic quotient, delay and all eight prescaler bits. Checked signed offset, lateness, exact-next-edge detection, underflow, remainder rollover and saturation under the normalized-remainder and admissible-delay assumptions. The shifted underflow boundary failed as expected. This complements the bounded end-to-end scenarios and leaves the unbounded scheduling gate open. Fractional-period screen 45889902134 was still in pre-routing. No phase box changed.

Ran an independent Basys 3 feasibility synthesis on the current two-lane, four-unit top using Yosys synth_xilinx for XC7, TRW_SLOTS_FLOPS and TRW_PIN_CFG_FLOPS, and an isolated synchronous inferred SRAM wrapper. Yosys completed with one RAMB18E1, 4,335 FFs, 9,380 LUT primitives and 7,669 estimated logic cells. This is a scratch resource check with I/O pads disabled. D-022 still names the earlier three-lane, six-unit target. Board wrapper, constraints, target policy, full place-and-route and 50 MHz evidence remain open. Screen 45889902134 remained in pre-routing at the last check. No phase box changed.

Validated the inferred Basys 3 SRAM wrapper against the actual ASIC macro behavioral model and a reference array. Icarus passed 11,024 read/hold observations across all 512 addresses, including writes, disabled cycles and reset-suppressed requests after initialization. Published the FPGA-only wrapper c283901 and reproducible comparison da58f5c. Screen 45889902134 remained in pre-routing. The Basys 3 target-size decision, board integration and timing still remain, and no phase gate changed.

Added a reproducible Artix-7 synthesis runner using the official source list with the tracked FPGA SRAM substitution and existing FPGA flop defines. Ran it successfully and verified one RAMB18E1, 9,380 LUTs, 4,335 FFs and 7,669 estimated logic cells. The SRAM comparison passed again. Recorded preflight scope and the remaining D-022 target-size and routing work. The ASIC screen was still in pre-routing. No phase box changed.

Fractional PERIOD screen 45889902134 passed (+1.918533 ns slow functional estimate, +0.133569 ns fast hold, zero antenna/electrical failures and preceding overflow). Verified the audit/engine receipts and reproduced every staged input hash. Published only the four staged RTL files to isolated tripwire/d192-period-root at 9d9d1e1, triggering unchanged official GDS run 45900025983. Relative to ad30aad the only physical input change is trw_pin_cfg.v. No main hardware or workflow changes, and no phase gate changed.

Added a tripc channel-graph report for blocking feedback and lane service that falls outside the single unconditional forwarding-slot shape. It respects the last binding per port and excludes tap edges from blocking-cycle detection. All 228 compiler tests passed and all 27 compiled program images had identical hashes against the previous revision. These are structural diagnostics with no deadlock or rate certificate. Official fractional-period GDS remains the physical dependency.

Implemented an exact starting-empty periodic occupancy check for one blocking channel. It models registered release, detects equal-rate phase conflicts, and certifies no overrun only on a repeated schedule/occupancy state. This is an isolated analysis kernel with explicit service/arrival schedules, not a compiled-graph certificate. All 10 focused tests passed, including 784 arrival/service phase and rate cases checked against the independent fabric model.

Connected periodic occupancy analysis to tripc via --channel-schedule. The opt-in JSON binds a declared arrival/service schedule to a compiled consumer, rejecting filtered/tap-only or multiply blocking bindings. Its report states the external timing premises and reports overrun/unknown with exit 2. The complete 243 compiler tests passed, including CLI pass and failure cases. Official GDS 45900025983 remained in Build GDS. No phase box changed.

Expanded periodic analysis evidence to 11,025 arrival/service rate and phase pairs through a real compiled one-blocking-consumer graph with an additional unserviced tap. The independent fabric model agreed on queue safety and the first losing clock. All 15 focused tests passed. This is one declared-channel analysis, not the Phase 3 10,000-random-program gate. Official 45900025983 remained in Build GDS.

Implemented two-stage periodic occupancy with a real EVAL/EXEC reservation boundary. Compared against an unconditionally forwarding compiled lane on tripsim for 882 rate/phase/cadence cases. The independent simulation matched safe cases and first overrun clocks; all 16 focused tests passed. Official GDS 45900025983 remained in Build GDS. No phase checkpoint changed.

Exposed declared two-stage periodic analysis via tripc --pipeline-schedule. It derives input/output indices from the single unconditional slot and validates both blocking host bindings. CLI tests cover pass, overrun and conditional-lane rejection, and the compiled adapter matched all 882 simulated cases. The complete compiler suite passed 247 tests; the final targeted rerun passed 19. Official GDS 45900025983 remained in Build GDS. No phase box changed.

Generalized the periodic forwarding checker to a chain of lanes with registered occupancy and EVAL reservations at each hop. --pipeline-schedule accepts an ordered lanes list, checks every binding, and retains the singular lane interface. The actual two-lane compiled chain agreed with the simulated chip across 882 schedules. All 248 compiler tests passed. Official GDS 45900025983 remained in Build GDS. No phase checklist item changed.

Ran 10,000 randomized compiled forwarding programs through the periodic compiler adapter and tripsim at seed 0x21f0. All 4,754 safe results and 5,246 first-overrun clocks agreed. This extends the randomized compiler cross-check to positive and negative declared schedules. General fixed-rate inference and the full L6 gate remain open. Official GDS 45900025983 was still running.

Added an opt-in routed X-propagation runner using the official Phase 2 netlist and Tiny Tapeout Icarus 13. All 2,418 monitored flop outputs and pads were known over 16 samples after reset, normal UART load and 32 settling clocks. The scratch preflight showed known pads but internal unknowns before firmware initialization, and unknown pads when reset was skipped. Logged the XML hash and finite scope. Official GDS 45900025983 was still in Build GDS at the last check. No phase exit box changed.

Published routed X-propagation tooling and scoped evidence as ad846a8 and 86c3f10. Official candidate 45900025983 finished with −0.831264 ns slow setup and nine violations, +0.163210 ns fast hold, and zero electrical, antenna and route/KLayout DRC failures. Retrieved the extracted report and final netlist. All nine failing paths now launch from U0 drv_b and traverse hold10980. The old PERIOD[1] latch is no longer a reported failing startpoint. No new run or Phase 3 checkbox change.

Traced the common data-path prefix across all nine extracted failures from drv_b through hold10980, fanout3044 and the distribution chain ending at net12980. Created a scratch candidate that changes only the BITSYNC self-drive comparison to use separate registered low/high masks, leaving drv and the external pin output interface in place. The scoped temporal induction check proved agreement with the original comparison after initial reset. The unrelated native assertions were omitted from that scoped invariant run. This targets one branch of the shared fanout; the actual synthesis and extracted timing effects still need measurement. No RTL adoption, workflow launch or phase box change.

Traced the net12980 fanout to the AND3/NAND3 SE0 logic for all nine failures. Proved the exact fractional-period candidate's se0_r implies drv invariant from reset, and preferred the one-line redundant gate removal over the two-register self-drive prototype. Native full pin suite passed 60/60 with assertions, and all 54 CI helpers passed. Published diagnostic-only c071211 and launched 45921497134. Compiler, FPGA and aggregate formal gate remain open. No phase box changed.

Added a compiler diagnostic for closed unconditional forwarding cycles that cannot start from empty channels. The two-lane ring stays idle in tripsim despite a host token, forwards after manual model seeding, and loses the warning when a slot input is rebound to HOST_IN. All 249 compiler tests passed. SE0 diagnostic was installing its pinned engine at the status check. Started exact-candidate whole-chip Verilator L3 with sigrok. An isolated build invocation omitted cocotb-generated compile arguments, so restarted via the standard test make target. No phase box changed.

Made the BITSYNC se0_r implies drv invariant reproducible. Both the qualified source and staged SE0 candidate passed unbounded temporal induction, and both release-state mutations failed within eight steps. Candidate Verilator compilation succeeded through the standard target and entered L3; screen 45921497134 reached native pre-routing. No production or phase checkbox changes.

Added the fully occupied unconditional forwarding-ring diagnostic and validated empty, singly seeded and full cases in tripsim. All 249 compiler tests passed; published d06e348 and 262250c. The exact qualified routed X-propagation replay passed UART, SPI and I2C startup 3/3, with SRAM read/write checks on addresses 0 and 511 in both added profiles. SE0 local L3 reached 20/22 with no reported failure at the status check, and its physical screen remained in pre-routing. No phase gate changed.

SE0 exact-candidate Verilator L3 completed 22/22, zero failures/skips, with sigrok enabled. The custom SE0 screen remained in native pre-routing and no new official GDS was running at the status check. The follow-up directly addresses the shared drv_b-to-SE0 gate dependency identified in failed official run 45900025983. Physical qualification remains open.

Started F-ISO-1 with a reproducible two-copy proof on actual fabric and consumer-port RTL. L0's input head/availability/state/drop results are invariant to unrelated L1 producer traffic when L0 chooses only pin or host sources. ABC PDR and reachability passed, and allowing L1 selection produced the expected counterexample. SE0 screen 45921497134 remained in native pre-routing. No phase checkbox changed.

Extended F-ISO-1 coverage to both L0 output release signals when L1 has no blocking subscription to L0. ABC PDR passed unbounded, both covers reached step three, and both deliberately relaxed assumptions produced the expected counterexamples. Shared SRAM and whole-lane composition remain open. No phase checkbox changed.

Extended tripc's declared single-channel schedule check to filtered blocking bindings with explicit repeating tags. Cross-checked 1,600 two-tag schedules against the independent fabric model, including same-edge overrun before a rejected token releases. Kept filtered pipelines outside the declared forwarding-chain analysis. SE0 screen 45921497134 and unit run 45922670309 were still running. Vivado was not available in the checked paths. No phase checkbox changed. Next: extend compiler coverage to firmware-dependent service and review the SE0 timing and physical metrics when available.

Verified the final filtered-schedule changes with all 255 compiler tests and all four fabric-model unit tests passing. Git diff whitespace check passed.

Added an accepted-tag stall diagnostic to the compiler channel graph. It uses encoded dequeue sources and local readiness predicates to report blocking lane inputs that can admit tags no loaded slot can consume. The model regression held HOST_IN on EVENT with a DATA-only dequeuer and showed the producer releases when the port filters EVENT. All 256 compiler tests passed. The existing 10,000-program forwarding campaign again matched the model on 4,754 safe schedules and 5,246 first overruns. General firmware-dependent progress remains open. SE0 screen 45921497134 and unit 45922670309 stayed in progress. No phase checkbox changed. Next: read the physical screen metrics and extend coverage to reachable service states.

Refined accepted-tag stall reporting using a conservative bound on each compiled lane output's tags. Verified that unrelated output ports do not cause warnings, and exercised explicit tags, preserved tags and MKCTL's CTRL override. External sources and lanes that can call routines retain the all-tags bound. Screen 45921497134 and unit 45922670309 were still running at the check. All 257 compiler tests passed. No phase checkpoint changed.

Extended the compiler's blocking-input warning to dequeue slots whose required STATE cannot be reached from reset with fixed slots and no host STATE writes. The independent model reproduced the hold and released the token after a transition was added. CALL conservatively disables state pruning. The SE0 screen and main unit workflow remained in progress. All 258 compiler tests passed. No phase box changed.

Expanded the queued TX proof to 24 steps and prescaler encodings 0–3; full and lean passed and both rejected the shifted deadline. The TX cursor is relative, so the relevant rollover is the prescaler remainder. Added a compiler warning for a head token arriving in reset STATE that prevents the transition to its dequeue state. The model confirmed the DATA-first hold and EVENT-first recovery; 259 compiler tests passed. Basys 3 SRAM comparison passed 11,024 observations and Artix-7 synthesis inferred one RAMB18E1. Documented missing board top, package-pin constraints and 50 MHz clock block. Routed FPGA timing and the aggregate compiler and formal gates remain open. No phase checkbox changed.

Added the locally verified decode, scheduler, SRAM rotation, TX arithmetic and cursor, and fabric isolation checks to the separate formal workflow with artifact paths. Ran the exact new workflow shell step locally to completion. A preliminary overlapping local rotation invocation collided on its output directory; the subsequent workflow invocation completed both safety and reachability and all later checks. The SE0 screen and unit run remained in progress at the latest check. No gate changed. Next: review screen metrics, publish the verified local changes in scoped groups and continue the open proof and FPGA work.

Added the Basys 3 board adapter and rev B XDC pin map. The MMCM derives 50 MHz from the 100 MHz oscillator, and reset release waits for lock and two clock edges. Behavioral Icarus smoke passed reset and bidirectional mapping. The reproducible --board Artix-7 synthesis preflight passed with one MMCME2_BASE, eight IOBUFs and one RAMB18E1. Vivado implementation, XDC application and routed timing remain unverified. The SE0 screen and unit run were active at the check. No phase box changed.

Added a Vivado batch runner for the full Basys 3 board target using the same source list as synthesis preflight. It stages reports in a fresh directory and checks the 20 ns generated clock and internal setup/hold slack before creating a bitstream. Tcl mock passed 26 unique package assignments and nominal, failing-hold and wrong-clock cases. Actual launch stopped because Vivado is unavailable. SE0 screen 45921497134 and main unit 45922670309 were still running. No phase checkbox changed.

Found Windows Vivado 2025.2 and added WSL batch launching with translated paths. Fixed an initial cmd.exe quoting error. The first actual run reached synthesis and exposed unsupported foreach in XDC plus MMCME2_BASE rewriting to MMCME2_ADV. Expanded XDC assignments and matched the routed MMCM family, then launched the corrected board build. Screen 45921497134 passed with +2.485875 ns estimated slow functional setup reserve and +0.120712 ns fast hold, zero electrical/antenna violations and zero prior full-route overflow. Verified all 35 candidate input hashes. Prepared and applied the exact one-file SE0 patch against 9d9d1e1 in scratch space. No repository history or remote changes made. Unit 45922670309 had two passing jobs and RTL still running. No phase checkbox changed.

Added a deterministic 1,000-program state-chain campaign for the compiler's held-tag stall warning. Every verdict matched the model and all 260 compiler tests passed. Re-ran pad ownership and open-drain proofs and covers (six passing tasks) and added them to the separate formal workflow. Formal inventory identified F-HOST-1 as a concrete next scope question: slot writes have a per-lane run guard, while pin config and host SRAM paths need comparison with the halted-write contract. No RTL changed. Corrected Windows Vivado passed XDC processing and entered synthesis timing optimization. Unit 45922670309 remained active. SE0 candidate is ready for isolated official qualification after publication. No phase checkbox changed.

Reproduced an F-HOST-1 contract mismatch through native SPI RTL with Icarus: while lane 0 ran, its slot write was dropped, pin config strobed, and host SRAM accepted and returned a new word. Logged the issue in BUGS.md. No hardware or phase gate changed. The corrected Basys 3 build remained in synthesis timing optimization. Next: audit firmware dependence on live writes and define the affected-lane policy for shared resources.

Verified all 35 screened physical inputs in an isolated worktree based on 9d9d1e1. Published the one-line SE0 follow-up as bd023fc on tripwire/d192-se0-official, which started unchanged official GDS run 45926954285. Grouped verified Phase 3 compiler, formal, Basys 3 and evidence changes for main. No phase exit checkbox changed.

Checked all active GitHub workflows. Official SE0 GDS 45926954285 reached Build GDS. Candidate repo-audit 45926954281 rejected the intentionally changed qualified BITSYNC hash, and candidate formal 45926954280 rejected applying its scratch patch to the modified BITSYNC source. Both protect the frozen baseline, and neither is a dependency of candidate GDS. Left both checks intact. Main lint and repo-audit passed at 447bd2e. Corrected Basys 3 completed synthesis with no critical warnings/errors and entered implementation. Host audit confirmed the normal loader halts all lanes before shared writes while the direct model interface allows live SRAM writes. No phase checkbox changed.

Host tools and model semantics passed 102 tests. Main docs also passed, and Vivado reached global placement with the corrected XDC. Routed FPGA timing remains pending.

Proved the host slot strobe decoder against arbitrary decoded SPI command and lane RUN inputs. Removing the RUN guard failed as expected. Added the reproducible check to the separate formal workflow. Shared SRAM and pin configuration still need a contract decision. Reviewed exact-netlist replay: the existing dispatch accepts successful main GDS only, so isolated SE0 qualification needs local replay using the candidate checkout and its official tt_submission artifact, or a dedicated candidate replay path. Main formal and test passed at 447bd2e and unit remained active. Official SE0 GDS was in Build GDS, and corrected Vivado reached route timing update. No exit checkbox changed.

Basys 3 Vivado 2025.2 on 447bd2e completed the full-design bitstream at 50 MHz, +3.063 ns setup, +0.102 ns hold, and zero route errors. Recorded hashes and ticked the FPGA gate using the published baseline. Logged REQP-1840 and started a board-only synchronous reset follow-up after its Icarus smoke passed. Added explicit source-branch and workspace selection for local exact-netlist replay, preserving CI's main default and successful official run requirement. All 13 replay helper tests passed. Official SE0 GDS and main unit remained in progress. Phase 3 is at 7/11 exits.

Confirmed main 447bd2e formal 45927006253 and unit 45927006250 passed and updated their Phase 3 gate with both IDs. Recheck on the final Phase 3 revision. Official SE0 run 45926954285 failed Build GDS after 2 h 12 min, skipping precheck, gl_test and viewer. GitHub returned empty job logs; started fetching the GDS_logs artifact for diagnosis. Main nightly 46041780893 was the only in-progress GitHub run in the repository-wide query. The reset follow-up Vivado process resumed synthesis. Phase 3 is at 8/11 exits.

Downloaded official SE0 GDS_logs and diagnosed extracted slow setup failure: −1.437336 ns WNS, −19.197251 ns TNS, 52 register endpoints; fast hold +0.150384 ns. Worst reported paths launch from U0 bitsync_active and pass through U0 a_in. Final electrical, antenna, routing and KLayout DRC were zero and LVS clear; Magic reported 10 overlaps under the existing nonfatal policy. No ASIC source, constraints or workflows changed. Next compare the matching pre-route and extracted path segments.

Matched all 152 pin transitions on the SE0 screen/extracted slow path from U0 bitsync_active to the fabric u_c8.last_seq register. The exact path fell from +2.635313 ns to −1.437336 ns. The data path gained 2.155 ns before a_in and 1.908 ns after it; the capture requirement moved 0.328 ns later. Recorded the segment budget in the official GDS report. The Basys 3 reset follow-up remained in synthesis optimization. No phase checkbox changed. Next evaluate a same-clock mode-to-feedback reduction against both segments.

Compared an equivalent late mode-select rewrite in the candidate pin output cone. SAT passed for all four outputs, but generic mapping grew from 11 to 18 cells with the same longest mode-select depth; the physical candidate was left unchanged. Added a two-lane compiler regression where L0 preserves DATA/EVENT and L1 holds DATA until EVENT changes its state. The warning and model agreed for both scheduler cadences and both arrival orders. Host audit found shared writes in the standard loader's halted initialization sequence; external direct clients remain outside the audited source. Main nightly fallback passed and full nightly continued. The Basys reset follow-up was still in synthesis timing optimization. All 261 compiler tests passed. No phase box changed.

Prototyped a decoded A-pad selector in the exact SE0 source, proved all nine pin-I/O equivalence points and mapped both full designs with matched source order. The U0 mode-to-a_in depth stayed 18 with 220 more generic cells; the generic endpoint path was unavailable. Left the experiment in scratch. Extended the two-lane stall regression to confirm a second arrival stays queued upstream only when the downstream head is held. All 261 compiler tests passed. Main nightly 46041780893 finished green in both jobs. Basys reset follow-up finished synthesis and reached implementation optimization. No phase checkbox changed.

Classified all 52 official SE0 failing endpoints: 27 BITSYNC, 14 producer, nine fabric and two RX; 49 traverse U0 a_in and all launch at the mode register. Proved a scratch fabric last_seq toggle at all 55 equivalence points, then rejected it after full-chip generic mapping added 146 cells and mode-to-fabric enable depth grew 50 to 53. The host slot proof and its negative control passed and all 13 local replay helper tests passed. Basys reset follow-up was in routing. No phase checkpoint changed.

The Basys 3 synchronous reset follow-up completed place, route and bitstream. All 12,009 routable nets routed, DRC had zero findings, and internal 50 MHz setup/hold were +3.226/+0.075 ns. Recorded result and hashes. Existing FPGA checkbox stays passed. The reset follow-up remains local.

Tested a pin-N-only refactor of the mode/SE0 output expression. SAT confirmed equivalent behavior, but full generic mapping added 67 cells and lengthened both measured timing cones, so no physical run. Added a compiler/model regression where a CALL routine changes STATE and drains the held token at both cadences; all 262 compiler tests passed. Independently verified that tripsim rejects live pin configuration, unlike SPI RTL, and that both accept live SRAM writes. Recorded the split in BUGS.md. No Phase 3 workflows were active in the repo-wide check; active jobs were on efpga. No phase checkbox changed.

Found a smaller equivalent A-pad read using the existing outer idle guard alone. All nine module equivalence points and 98,304 Icarus observations passed. Full-chip mapping reduced cells 31,843→31,807, mode-to-a_in depth 18→17 and fabric enable depth 50→47. Prepared the hash-bound diagnostic variant, verified its 35 staged inputs and passed all 24 screen helper tests. The combined compiler, host, model and replay helper run passed 377 tests. The first whole-chip attempt showed empty sigrok annotations because sandboxed libusb initialization failed; the saved UART capture decoded outside the sandbox and a separate exact-candidate run was started there. Scratch guarded host policy passed its SPI test, with failure on native RTL as control. No phase gates changed.

Extended the scratch host guard check with temporal induction over arbitrary decoded commands. Both live-write safety checks and pending-write discard passed; omitting discard produced a bounded counterexample. Qualified baseline and earlier B-edge Magic reports each also had ten illegal overlaps and clear LVS. Verilator plus real sigrok passed the first six exact A-index candidate cases and continued on servo PWM. No ASIC source or official workflow changed.

Completed the isolated Verilator rerun with sigrok enabled. Checked the XML for 22 pass, zero failures/skips and compared every simulated RTL hash with the final screen manifest. Stopped the redundant sandboxed run once its decoder limitation was established. The local diagnostic variant is ready for publication and dispatch; no physical run has yet been launched for it. No phase gate changed.

Rechecked live workflow and publication status. All seven latest main workflows at 447bd2e passed; the repository's three running workflows were on efpga. The new A-index screen remains local. Combined staging/replay helpers passed 37 tests, repo audit passed all checks, and the frozen ASIC inputs and official GDS template have no diff. No phase gate changed.

Published five scoped Phase 3 commits through 7e0cddd and dispatched A-pad diagnostic screen 46046756683 on main. The published diff contains no qualified ASIC inputs and no official GDS workflow change. Repo-audit passed on the new revision; formal, unit, test, lint and docs were starting. No phase exit changed. Next compare the screen's all-corner setup, hold, electrical, antenna and overflow to SE0 before spending an official GDS run.

In parallel with A-pad physical screen 46046756683, expanded the single-action TX deadline proof to depth 28 and prescaler encodings 0–7. Full and lean passed and both caught the shifted oracle. Added 1,000 randomized two-lane cases to the stateful compiler warning campaign and checked arrival at the receiver before using the model verdict. Second 10,000-program forwarding seed 0x5e0 matched 4,837 safe schedules and 5,163 overruns. Main test, lint, docs and repo-audit passed on 7e0cddd, with formal and unit still in progress. All 263 compiler tests passed. No gate changed.

A-pad screen 46046756683 entered native physical flow. Main official test 46047166954 failed before simulation due to a Microsoft APT mirror HTTP 403; verified retry attempt 2 was running on the unchanged workflow. Main formal and unit remained in progress. Widened the local SYNC/GAP/LEVEL proof to 29 steps and prescaler encodings 0–3. All TX scenarios passed in full and lean configurations and all shifted-oracle controls failed as expected. No phase gate changed.

Confirmed qualified main official GDS 44189196098 passed GDS, precheck, viewer and GL. The newer isolated SE0 official run failed and A-pad diagnostic 46046756683 continued through native physical flow. Main test attempt 2 recovered from the APT mirror failure and formal passed on ce5dd76; unit remained active. Published the previously verified widened SYNC/GAP proof. No phase gate changed.

Added native full/lean unbounded TX pending-record safety checks, retaining bounded deadline checks. The admission-guard mutations failed in both variants. Added periodic arrival checks to the two-lane stateful compiler/model regression: DATA-first overruns on the third arrival at all three periods and both cadences, while EVENT-first drains for the eight-arrival trace. All 263 compiler tests passed. A-pad screen 46046756683 remained in native flow. No gate changed.

Extended native TX pending induction to four dispatch outputs and applicable payloads, including immediate same-type priority. Both native configurations passed and both lost-SAMPLE and removed-admission controls produced counterexamples. All 37 screen/replay checks and repo-audit passed. A-pad screen 46046756683 remained in native flow. No gate changed.

Extended TX pending induction to burst start and cancellation; both native variants passed and both lost-start controls failed as expected. Recurring two-lane schedules passed the first-overrun oracle, with all 263 compiler tests green and 12 focused tests rechecked after cleanup. Audited in-repo SRAM initialization and live reads; the scratch halted-write guard passed the chip-level SRAM rotation test. Shared-write policy and hardware remain open. A-pad screen 46046756683 remained in native flow. No phase gate changed.

Proved the native TX OE register and the due-LEVEL update/echo effect in both full and lean. The ignored-OE controls produced counterexamples. The complete TX proof runner and all 36 focused compiler/screen tests passed. A-pad screen 46046756683 remained in native flow. Main's Python unit job at 75389cd passed and its two RTL jobs remained running. No phase gate changed.

Checked native TX pad level against its carrier mask and idle polarity using induction. Full and lean checks passed, and the full check detected removal of the cached carrier mask. The complete TX runner and 115 host, model, and replay helper tests passed. No phase exit changed.

Published the TX carrier-mask proof through b6aa6b4. A-pad screen 46046756683 completed green: slow functional setup +1.432584 ns, fast hold +0.107614 ns, zero electrical/antenna/overflow. Pre-route setup reserve was lower than SE0, but the worst endpoint moved to U1 RX timer and there were 486 fewer standard cells. Verified 35 hashes and the one-file delta against bd023fc, then published isolated candidate 250589c and confirmed official GDS 46173741326 began. No phase exit changed.

Ran exact A-pad candidate native RX/producer safety and reachability with all five negative controls, plus full pin-unit status-queue integration and covers under the existing interface premises. All intended results passed and source hashes matched the screen. Extended the compiler routine-unlock regression to show clock-one overrun at period one and all four arrivals drain at period 64 across both cadences. All 263 compiler tests passed. Official GDS 46173741326 remained in Build GDS. No phase gate changed.

Widened bounded queued TX to 29 steps and the full second-delay range at prescaler encodings 0–3. Full/lean and all controls gave their expected results. Tested countdown branches in the routine-dependent compiler regression; corrected its initial routine label indentation and verified the final 380-test compiler/host/model/replay suite. Proved sticky LIVE at the exact A-pad host's decoded-command boundary and rejected the clear-on-halt mutation. Static config and pending TX are still RX integration premises. Staged and checked official run 46173741326 metadata for exact replay; Build GDS still running. Main test and formal passed on 2dbd07f; unit remained active. No phase gate changed.

Extended native channel composition to the four blocking HOST_IN-to-pin-TX bindings and explicitly checked that an unconsumed head stays available and unchanged. The initial monitor allowed a pre-reset sample; qualifying it with prior reset deassertion resolved that harness counterexample. All seven proof/cover tasks passed and all five fault controls produced counterexamples. This discharges the stable pending-TX premise for the stated binding only. Official GDS 46173741326 remained in Build GDS. No phase gate changed.

Implemented declared multicast schedule analysis and independently validated first-overrun in 1,000 schedules with two differently filtered blocking receivers and a tap. Added CLI coverage. Extended the 10,000-program pipeline campaign to check ready urgent selection at each eligible EVAL; all cases passed and 29,819 tokens per cadence matched output. Full compiler suite passed 268. Official GDS 46173741326 remained in Build GDS. Requested a shared host-write policy decision while keeping the scratch guard out of production. No exit gate changed.

Expanded the multicast model cross-check to 4,000 schedules across disjoint, overlapping, unfiltered and all-rejected masks. All 271 compiler tests passed. Repeated the eligible-EVAL fuzz campaign with seed 0x28a4: 10,000 compiled programs and 29,950 matching tokens per cadence. At the status check, A-pad official GDS 46173741326 was running, while latest main test, audit, lint and docs passed. Shared-write policy remained open. No phase gate changed.

Compared the L6-FUZZ requirement to the present compiler scope. Broadened the pipeline generator to mixed tags and one to four urgent slots per lane with reversed priority order. The 10,000-program campaign matched 30,005 tokens per cadence and all eligible EVAL and per-slot fire checks. Added independent static tag masks to the blocking pin-TX head proof; all nine fabric proof/cover tasks passed and five existing mutation controls gave counterexamples. A-pad official GDS was still running and the shared-write policy remains open. No phase gate changed.

User approved the shared-write halt policy. Staged D-193 and the guarded RTL/model on isolated tripwire/host-halt-policy. Native 7 host and 6 chip tests, formal induction with four negative controls, and 441 compiler/model/host tests passed. The candidate awaits separate physical qualification, with 46173741326 still in Build GDS. No phase exit changed.

Extended conditional SRAM service analysis to forward in-routine branches using conservative all-word access accounting. Corrected routine fixture syntax before running the final 275-test compiler suite, which passed. Both branch paths met the bound at all four rotation offsets. Hash-verified a local host-guard overlay with trw_host.v as the sole physical change over the exact A-pad candidate. Official GDS 46173741326 was still in Build GDS; host physical qualification remains separate. No exit gate changed.

Refined forward-branch SRAM service to charge the longest weighted access path through a forward-only routine and allow early RET. Both paths met the envelope at every rotation offset, and the store premise remained even when the selected longest path had no store. All 330 compiler and CI helper tests passed. Exact A-pad plus host guard mapped to 31,791 generic cells versus 31,807 for A-pad alone with source order matched. The separate full RTL protocol run with sigrok started on the combined candidate. Official GDS 46173741326 was still running on tripwire/d192-a-index-official at 250589c. No phase gate changed.

The A-pad plus host-guard RTL overlay completed all 22 L3 cases with sigrok and no failures/skips; checked physical input hashes against the A-pad receipt and host commit. Compiler unconditional branch now excludes skipped accesses, and 331 compiler/CI helper tests passed. A-pad official GDS 46173741326 failed extracted setup at −0.855685 ns with five endpoints, an improvement from SE0's −1.437336 ns and 52 endpoints. Fast hold +0.157383 ns; electrical, antenna, routing and KLayout DRC zero and LVS clear. Matched screen and extracted endpoints for U1 RX timer and SRAM-to-L0 reservation groups. No gate changed.

Prepared two isolated follow-ups to official A-pad run 46173741326. The RX timer computes start and tracking reloads before the final select (177 module equivalence points proved, UART RX framing passed, generic depth proxy 60 to 57). SRAM arbitration derives routine take directly from urgent readiness (865 points proved, four-requester rotation passed, reservation depth proxy 28 to 27). Generic cell counts are 32,716 and 31,916 respectively versus 31,807. Discarded a parallel SRAM decode experiment after it left the reservation depth unchanged. All 26 diagnostic helper tests passed. Next compare both pre-routing screens against the exact A-pad baseline before choosing another stock GDS run. No phase gate changed.

Extended periodic compiler fuzz to check ordered, lossless drain for safe schedules under continuing host backpressure. Corrected the new oracle to expect the ADD slot's encoded zero output tag. Seed 0x73b1 passed 10,000 programs: 4,826 safe drains and 5,174 first-overrun matches. Compiler and diagnostic helper suite passed 302. Audited the formal IDs in CLAIMS.md and reran TX arithmetic and host slot guards, both with expected mutation counterexamples. Recorded the matched-endpoint comparison for the two physical screens. RX 46207119577 was running and SRAM 46207121736 queued. No phase gate changed.

Expanded model evidence for safe multicast delivery across the existing 4,000 schedules and for simultaneous SRAM routines across 128 compiled programs at four rotation offsets. Corrected test setup errors before final validation. All 303 compiler and diagnostic helper tests passed. Reran the 52 field-decode assertions and tag mutation, scheduler proof and covers, and SRAM rotation safety proof and depth-eight reachability cover. No phase gate changed.

Added 16 mixed filtered-host/SRAM traces across two arrival periods, two EVAL cadences and four rotation offsets. Corrected the modeled host polling to drain consumed output. Reproduced that the native SRAM clock envelope does not apply to two-clock EVAL and made the cadence premise explicit in compiler output. All 307 compiler and timing-helper tests passed. Native RX proof and covers passed with all five negative controls rejected. Added an unbounded queued TX countdown proof for both configurations under stable prescaler, with frozen-cursor controls. The initial induction attempt needed a global remainder range invariant, which the final proof establishes. No phase gate changed. Next complete the TX admission-to-effect proof and extend fixed-rate compiler coverage for mixed graphs.

Extended declared pipeline analysis to an input tag filter and an independent omitted lane, retaining exclusive blocking-chain validation. Confirmed mixed routine and forwarding behavior, then ran L6-FUZZ seed 0x73b2: 10,000 compiled programs, 6,481 safe ordered drains and 3,519 first-overrun matches; all 307 compiler and timing-helper tests passed. Checked the compiler exit item with scoped evidence. Extended the TX induction proof to enqueue cursor initialization and signed immediate/late classification; the complete TX suite passed, including both frozen-cursor controls. The checked TX source matches the A-pad candidate. Formal and official GDS remain open. The RX diagnostic was running and the SRAM diagnostic was queued at the last check.

Added unbounded effect checks for timed SHIFT, PULSE, CLKGEN with stretch and cached carrier, with six configuration-specific fault detections. Fixed the SHIFT cached-output harness to hold idle stable between edges. Reran shared-write induction on exact D-193 host and SPI RTL. The A-pad RX follow-up passed both RX producer and qualified full-unit proof/cover pairs after selecting the shared-edge harness interface. The isolated SRAM follow-up passed fabric and lane scheduler proof/cover pairs. No formal or GDS exit item changed. Remaining TX work is an end-to-end composition proof; candidate proofs must also be reconciled on the adopted revision.

Added the direct LEVEL/OE visible-output proof for queued and immediate actions in LEVEL mode. Both configurations passed induction and detected the suppressed-OE control. The combined formal runner includes the new mode effects and retains Yosys logs if a proof exits with an error.

Composed TX admission, pending countdown, action kind/payload, late classification, RXSET/SAMPLE and burst start against an independent queued reference. Focused induction passed for LEVEL/OE, SHIFT, PULSE and CLKGEN. Frozen, early, missing-LATE and dropped-SAMPLE faults gave counterexamples. The first in-flight combined invocation mixed two harness revisions; reran with matching files. Re-ran all five RX fault controls on the staged RX timer follow-up. Combined exact-candidate D-193 slot, pin and SRAM proofs passed and all four guard removals were rejected. No exit gate changed.

Composed the carrier phase and output mask with the LEVEL/OE, SHIFT, PULSE and CLKGEN checks, removing the carrier-disabled premise from those mode monitors. Corrected a scratch monitor name collision before regression. Updated the proof runner to exercise the cached lean instance used in production as well as the cached full and uncached lean instances. Re-ran D-193 host guard induction and all four fault controls at the qualified 2-lane/4-unit parameters. Verified that both timing candidates and the host overlay use byte-identical TX RTL. No phase exit changed.
The final combined TX regression passed in both production cached configurations and the default uncached lean configuration, including all applicable fault controls. The RX physical screen remained in its native-flow step and the SRAM screen was queued at the last check.

Made standalone RX and exact host guard proofs reproducible via candidate RTL directory arguments. Main and RX candidate safety/cover and mutation runs passed. The exact D-193 host runner passed both parameter profiles and detected all eight profile-specific fault controls. Downloaded completed RX screen 46207119577 and verified all 35 inputs. Slow setup reserve fell from +1.432584 to +0.965201 ns and moved to U0 BITSYNC to fabric channel 3; the old endpoints fell outside the five reported paths. Fast hold improved to +0.126395 ns; electrical, antenna and overflow were zero. SRAM screen 46207121736 was running. No gate changed.

Probed the RX screen's new fabric endpoint in scratch. Replacing retirement `last_seq` data with its logically equivalent toggle passed sequential equivalence at N=5/6/7 but did not shorten any measured path to the register's data/enable/reset inputs. Factoring the retirement predicate also passed equivalence at all three sizes. It shortened several generic input paths by one level, left the tag path at ten, and lengthened the source-load path from seven to nine. Retained both as diagnostics and made no production changes. Started full Verilator L3 with sigrok on the exact RX screen sources.

Built a narrower fractional RX timer reload prototype over A-pad. Sequential equivalence passed at FRAC 0/1/4/8 and the targeted Icarus UART RX case passed. Full generic mapping counted 32,247 cells versus 31,807 A-pad and 32,716 for the first RX rewrite. The RX timer depth proxy changed 60/57 to 25; the three new fabric endpoints retained A-pad's 47 levels. Prepared the separate one-file diagnostic option locally; all 27 helper tests and repo audit passed. No production or official workflow change.

The fractional prototype also passed the standalone RX overrun proof/cover and all five fault controls. The combined compiler and diagnostic-helper suite passed all 308 tests.

The exact first RX screen RTL passed all 22 Verilator L3 cases with sigrok enabled and no failures/skips. Rechecked all 35 physical input hashes after replay. XML SHA-256 c291e642c627fd77a9fe3de086910c9b2f2568bd54f91a85fc996f33fbb17d2d. Physical selection remains open.

Downloaded and compared completed SRAM arbitration screen 46207121736. All 35 inputs matched and only trw_lane.v differed from A-pad. Slow setup reserve fell to +0.708999 ns with U0 RX timer bit 20 worst, fast hold +0.120479 ns, and zero electrical, antenna and overflow counts. The previous SRAM reservation endpoint is absent from the five-path report, so the exact slack change is unknown. Both follow-ups regressed worst setup reserve; the narrower fractional RX timer remains the next isolated candidate. No phase gate changed.

Staged the fractional RX diagnostic and compared all 35 input hashes with A-pad and the local simulation design. Only trw_pin_rx.v differs from A-pad. Exact qualified full and lean pin-unit proofs and covers passed after matching the staged RTL with formal-only includes removed. Extended the formal integration runner for exact staged RTL and increased the separate diagnostic's functional setup report to 25 paths per group. All 27 diagnostic helper checks passed. The broader compiler/model/helper suite passed all 446 tests with sigrok outside the sandbox, and repo audit passed. The sandbox-only invocation returned empty sigrok decoder output and was corrected. Full exact RTL L3 replay with sigrok is running. The two prior physical screens are complete and the fractional screen option is local. No gate changed.

Exact fractional RX replay completed 22/22 with sigrok enabled and no failures/skips. All 35 physical inputs still match the diagnostic staging. Confirmed the new integration CLI passes four exact-source tasks and the default still passes both. The expanded frontier Tcl requested 25 paths in a stubbed Tcl check; OpenROAD validation awaits the screen. Fractional diagnostic publication is the next external dependency. Formal adoption and official GDS gates remain open.

Matched local fractional RX and pin-unit proof receipts to the staged screen inputs and verified the TX source matches main. Matched the host guard receipt's RTL to isolated D-193 revision e8ecf0a. Recorded scope and hashes in CLAIMS.md. At the status check, lint, docs and repo audit on 1c5d63c passed, test/unit/formal had no failed steps and were running, and screen 46232198301 was installing its qualified engine. No gate changed.

Fractional RX screen 46232198301 passed. Verified all 35 inputs against A-pad. Slow functional setup reserve improved from +1.432584 to +2.075865 ns, fast hold reached +0.123018 ns, and electrical, antenna and overflow counts remained zero. The former RX and SRAM endpoints were outside the 25 reported paths; the worst reported endpoint is fabric channel 2 last_seq. Published exact one-file candidate 2d38880 on tripwire/d192-fractional-rx-official. Unchanged official GDS 46291141079 started. Main formal, test, unit, lint, docs, audit and nightly passed. No gate changed.

Reviewed D-193 against F-HOST-1 and exact official candidate 2d38880. The approved policy covers all direct SPI clients and requires hardware rejection of shared pin/SRAM writes while any lane runs, including discard before a pending SRAM write's slot. The candidate gates slots only. A depth-three SAT check with the candidate's exact host, SPI and header reproduced a counterexample at production 2x4 parameters. The standard loader's halt sequence does not establish this hardware guarantee. The existing D-193 guard or an equivalent implementation is required under the accepted contract. No RTL changed and the current official run remains useful as isolated RX qualification.

Staged exact D-193 host RTL over the fractional RX candidate and prepared its isolated physical screen. All 27 diagnostic tests passed. Compared staged physical manifests and confirmed only trw_host.v changes versus fractional RX. The exact host guard passed both formal profiles and all guard-removal controls. Existing official fractional RX hardening remains independent.

Verified all 35 combined candidate inputs against fractional official revision 2d38880 plus exact D-193 host RTL. Exact host formal passed at both parameter sets, including all guard-removal controls. Main's legacy host test expected a live pin config write to succeed. Reran with D-193's policy-aware test and the direct SPI probe, all 8 passed. Staged the D-193 independent model and reran 124 semantics/service tests after correcting the scratch import path and firmware fixture location, all passed. Started the exact-candidate Verilator L3 and rotation replay with sigrok. Main formal passed and unit is running. Official GDS 46291141079 and host screen 46292294462 are active with no failed steps reported.

Completed combined fractional RX plus host guard Verilator replay: all 23 protocol/rotation cases passed with sigrok enabled and no skips. Matched all 35 physical inputs again after replay. XML SHA-256 750c25ef6d9deb38e0edb4cb5102f422a38613e680b6da7a3d6a1ded0f344046. Recorded the D-193 model and test files needed alongside RTL adoption to avoid promoting hardware with legacy live-write expectations. Started full staged compiler/model regression. Official fractional GDS and combined host screen remain active without failed steps.

The broader staged model/compiler run passed 420 tests with one scratch-fixture error: a profile test could not find src/config.json. Linked the staged physical source directory and reran all 26 linked-budget tests successfully. Both physical jobs still show no failed steps. Remaining decision depends on extracted fractional RX timing and combined host-screen margin.

Host screen 46292294462 passed. Verified all 35 inputs; only host RTL differs from fractional RX. Slow setup reserve +2.174902 ns, fast hold +0.127861 ns, electrical/antenna/overflow zero. Published combined official revision 456ae2f with the host guard and D-193 tests/model. Matched every screened physical input to that commit. Official GDS 46298734200 started independently of fractional-only run 46291141079, which was still active. No gate changed.

Analyzed failed fractional-only official GDS 46291141079. Extracted setup WNS -2.053646 ns, TNS -38.481951 ns, 49 failing endpoints, all launched by U0 bitsync_active. Worst endpoint is fabric channel 2 last_seq; CRC and other fabric endpoints follow. Fast hold +0.134728 ns; electrical, antenna, routed and KLayout DRC zero, LVS clear. Magic retains ten overlaps under existing policy. This regresses extracted setup despite the improved screen. Combined host guard official 46298734200 was still active. No RTL changed pending its extracted result.

Analyzed combined official failure 46298734200. Setup WNS -2.065741 ns, TNS -25.100717 ns, 51 endpoints, fast hold +0.096518 ns; electrical/antenna/route/KLayout DRC zero and LVS clear. Forty-nine endpoints launch at U0 bitsync_active, two at L1 output token bit35. Worst path ends at HOST_OUT last_seq and includes ~6.9 ns buffer arcs and ~1.93 ns hold-cell arcs. Both official candidates expose the same dominant mode-control cone. No hardware changed during failure analysis. Next investigate reducing that cone's shared fanout and late selection while preserving hold and the approved host guard.

Prototyped moving BITSYNC active gating out of early synchronization/resync terms in ignored scratch. Initial probes exposed internal differences while inactive and a SYNC join path that needed to retain its activity guard. The corrected candidate retains active at SYNC join and proved all 900 matched points at qualified cache parameters using sequential equivalence. Production RTL is unchanged. Final generic mapping is running to check whether the equivalent rewrite actually reduces the common failing launch cone before considering physical qualification.

Generic mapping finished for the corrected gate rewrite: 32,233 cells, mode-to-HOST_OUT last_seq 46 logic levels and mode-to-CRC 39. The prior fractional-only generic reference was 32,247 cells and 47/40 levels; the host guard is also present in the new map, so cell-count delta is not isolated. The one-level cone reduction is modest versus the ~2 ns extracted deficit. Need matched combined-baseline mapping and physical delay evidence before promotion.

Completed matched combined-baseline generic mapping. Baseline 32,158 cells and mode-to-HOST_OUT/CRC depths 50/43; gating rewrite 32,233 cells and depths 46/39. Both default uncached and qualified cached equivalence passed (899/900 points). Exact full and lean pin-unit proofs and covers passed on the staged rewrite. Traced the extracted launch through the TX mode output mux and pad feedback. Started 23-case Verilator protocol/rotation replay with sigrok on the corrected candidate. No production change or physical run launched yet; screening decision follows protocol verification.

Prepared the active-gating diagnostic over fractional RX plus required host guard. Manifest comparison and test confirm trw_pin_bs.v is the sole additional physical change. All 28 helper tests and repo audit passed. Published 0875548 and dispatched the diagnostic while the 23-case protocol replay continues; no new official GDS launched. Promotion requires both screen and replay evidence.

Screen 46320393715 and all main CI jobs passed. Local protocol/rotation replay passed 23/23 with sigrok and no skips. Verified all 35 physical inputs against official candidate c11d369 and replay RTL. Screen slow setup +1.827821 ns, fast hold +0.111564 ns, zero electrical/antenna/overflow and 43,088 cells. Worst path moved to U2 TX timer; mode-to-HOST_OUT +2.619181 ns. Published one-file BITSYNC delta over required host-guard candidate and launched unchanged official GDS 46339588913. Overall screen reserve is lower, so extracted timing remains uncertain. No gate changed.

Started additional exact-candidate verification while official GDS 46339588913 remains in Build GDS. Selected existing Phase 3 memory/recovery, ACK entry/edge budgets, programmed timing scale and lane/unit permutation modules. Uses the same candidate RTL and compiled Verilator design as the completed 23-case replay, with sigrok enabled. No hardware change.

Downloaded and analyzed official gating failure 46339588913. Extracted WNS improved from -2.065741 to -1.308344 ns, TNS -11.087270 ns, endpoints 51 to 26; all remaining launch at U0 bitsync_active. Worst remains HOST_OUT last_seq. Fast hold +0.179476 ns and electrical/antenna/route/KLayout DRC zero. All additional 12 Phase 3 replay cases passed. The initial combined GitHub log request timed out in approval review; independent status/artifact retrieval succeeded. No hardware changed during diagnosis. Next target remaining mode-to-fabric/producer cone without sacrificing hold.

Pad-A decode prototype passed 53 equivalence points but increased generic mode-to-HOST_OUT/CRC depths from 46/39 to 50/43 and cells from 32,233 to 32,411; rejected for physical promotion. Inspected pinned stock GRT repair log: setup margin zero and no setup moves. Prepared diagnostic setup1500 changing only GRT_RESIZER_SETUP_SLACK_MARGIN to 1.5 ns, with D-194 experiment rationale. Compared all physical inputs and config keys to confirm this sole delta. All 28 helper tests passed. No main physical input changed.

Tested eight-pad-bank and four-pad-bank selectors independently while setup-reserve screen 46469224328 runs. Both passed 53 module equivalence points. Full generic maps worsened the HOST_OUT/CRC mode cones from 46/39 to 49/42 and 47/40, with 126 and 30 added cells. Rejected both for physical promotion. The setup-reserve screen was in native flow with no failed steps. No hardware change.

Checked setup1500 screen 46469224328 after user reported long runtime. At 20:17 UTC it remained in native flow, approximately 3h12m after job start, with a six-hour timeout. The job-log API returned 6.35 MB but its final timestamp was 17:10:47 UTC during CTS, so current substep/progress cannot be established from that snapshot. Positive setup repair reserve can increase optimizer work, but the available log does not establish that setup repair is the current cause. Initial broad log request timed out in approval review; separate job/status/log API requests succeeded. No cancellation or retry launched.

Setup-reserve screen 46469224328 hit GitHub's confirmed six-hour timeout. Saved logs show it reached GRT setup repair with -setup_margin 1.5, selected 2,062 endpoints and repeatedly revisited _49962_/D at 0.000 ns slack through at least iteration 1770. The endpoint is U3 pin-configuration latch word0 bit10. Final all-corner audit was skipped. Blanket margin applies to constrained latch inputs as well as functional paths, so this run provides no completed timing result and is rejected. No rerun or hardware change made.

Rejected blanket setup-margin experiment after six-hour timeout on a pin-config latch endpoint. Built ignored merged-output-level prototype that selects TX/BITSYNC next values before a new shared output register, using predicted post-write mode. Scoped pin-unit proof passed with next-mode correspondence assumed; swapped selection fault failed. Generic full map saved 90 cells but retained 46/39 mode-to-HOST_OUT/CRC depths. Traced the remaining generic longest cone through pad feedback, a_in, resync selection and producer load. The prototype does not yet eliminate all mode-dependent pad effects (SE0/output-enable paths remain), and is not ready for physical promotion. No production RTL or new workflow changed.

Extended merged pad-level prototype to register the complementary output with SE0 folded into its next value. Scoped full/lean pin-unit PDR passed; suppressing SE0 failed. Separately proved post-write BITSYNC mode prediction by induction at both FULL settings using the actual mode-cache update block. Generic map 32,231 cells, mode-to-HOST_OUT/CRC 19/12 versus 46/39. Checked new launch points too: merged A output reaches 45/38 and merged N output 48/41. This may move the critical path rather than reduce overall depth, and needs physical evidence. Started 35-case protocol/rotation/Phase3/ACK/metamorphic replay with sigrok. No production changes or physical run launched.

Resumed Dec 3 status audit. Main c457d98 is synced; only WORKLOG is modified. Current main test/unit/formal/lint/docs/audit and latest nightly 47071497169 passed. No in-progress workflows; two stale Oct7 runs 37655518919/37655518925 remain queued. All 35 merged-pad/SE0 local cases completed without failures/skips, XML SHA256 3ae249cbded0906581ad2c62614528ec7ba43c1380caa6b7e9e4518ec198cd1f. Full/lean scoped proofs PASS, SE0 fault control FAIL as intended. Isolated c11d369 formal CI failed in the historical scratch-candidate step. Reproduced the receipt guard rejecting its modified BITSYNC hash; this historical harness needs reconciliation when adopting the final candidate. GDS still fails extracted setup at -1.308344 ns; no final gate changed.

Audited hardware freeze risks after the user's request to avoid late required RTL changes. Confirmed merged-output prototype has exactly four source changes over c11d369 and already includes D-192 queue and D-193 host fixes. Added exact-candidate queue proof entry point; merged prototype and original default both pass proof/cover, original failing baseline and all three semantic controls. Reviewed Phase4 freeze prerequisites and documented the distinction from Phase3 physical qualification. Preserved known one-unit I2C recovery limitation and guarded firmware evidence. Final CI historical-baseline binding remains a pre-adoption tooling task.

Prepared the D-195 merged-output/SE0 physical screen over active gating plus required host guard. Hash-bound patch changes exactly chip, pin unit, TX and BITSYNC source files. All staged source files match the 35-case-tested prototype. Original physical config is retained, including zero setup repair margin; no repeat of the timed-out blanket-margin trial. Added one focused staging regression for the four-file boundary.

Published merged-output screen tooling at c383108/8e20a14 and launched 47183695685 on main. Initial publication request timed out in automatic review; smaller retry succeeded. Staged physical inputs match the tested prototype. Exact modified TX passed bounded, inductive and fault-control cases in split runs; updated its carrier-mask mutation guard to account for the intentionally duplicated next-level expression. Independent I2C peer verification is running. No new official GDS or Phase3 gate closure yet.

Merged-output exact candidate passed both independent I2C controller peer cases with sigrok enabled and no skips. XML SHA256 19f9884a6cafb1daca92e2f513a2719ad125567e953f2f7a2a8eb2e3a062d0f1. Screen 47183695685 is installing the physical engine with no failed step.

Analyzed successful merged-output screen 47183695685. Setup reserve +2.924184 ns, fast hold +0.130740 ns, electrical/antenna/overflow zero; 43,167 cells. Old mode-launched failures absent from top25. Published exact four-file optimization as 704d243 on tripwire/d195-merged-pad-official and launched official GDS 47197304610. All 35 physical input hashes match screen. No acceptance gate changed; extracted result pending.

Investigated isolated merged-output branch audit and lint failures. Repo audit 47197304555 rejects trw_chip.v against the historical qualified-input manifest, as expected for this unadopted candidate. Lint 47197304817 fails three UNUSEDSIGNAL warnings for lvl_t, lvl_b and se0, which are unused in merged-output mode but used by the retained alternative configuration. This strict-lint gap must be cleaned and validated before final promotion. Main audit/lint remain green. Official GDS continues independently; no running hardening inputs were changed.

Checked all Dec3 notification failures on candidate 704d243. Official GDS 47197304610 failed before placement/routing at OpenROAD.GeneratePDN: PSM-0069 VPWR connectivity failure, with four PSM-0043 SRAM Metal4 shorted-shape reports. Thus there is no new extracted setup measurement. Formal 47197304687 stops at historical BITSYNC hash guard, not a property counterexample. Unit 47197304710 has failed whole-chip lint and Verilator RTL jobs while Python tests remain running; exact lean pin compilation warning inspected separately. Candidate docs/test passed, main latest CI remains green. Next: diagnose actual official PDN/toolchain/config difference against green screen before rerunning; reconcile candidate lint/test harness and immutable proof bindings without weakening gates or editing official jobs.

Prepared D-196 correction after full failure diagnosis. The official action advanced to LibreLane dev8/support-tools53ac72e/PDK e73adb, while the successful screen pinned dev4. Generated separate SRAM LEF with exactly four stripe-width OBS apertures; real hierarchical Metal4 has0.21µm clearance, removed abstract area51.408µm², vendor/GDS unchanged. Strict whole-chip lint passes; fixed harness tests production merged/cache parameters and Verilator lean/full each pass60/60. Exact queue proof/cover, baseline/three mutation controls, and full/lean integration proof/cover pass. Helper tests66/66 pass. Historical qualification audit deliberately retained pending actual fresh physical qualification. Official workflow YAML unchanged. Preparing short current-engine PDN check before a long rerun; no checklist box ticked.


Published main support fixes at001abd3 and isolated candidate54ec314. Its push triggered officialGDS47200778860 automatically, so no redundant PDN workflow was launched. Candidate lint47200779089 is green; both RTL jobs have progressed past former lint/compile failures. Local Icarus lean/full each60/60 pass. Native26Q4 replay reproduces original PSM failure and passes both grids with the derived LEF, preserving actual checks. Formal rerun found a missed helper dependency; restored formal_pin_unit.proof_inputs on the candidate and reran its exact integration CLI with all four proof/cover results passing. Added import/interface regression; maintained helper tests67/67 pass. Main hardware and official workflow bytes unchanged; qualification audit remains a deliberate dependency on physical success.

Latest confirmation: candidate formal47201706777 is fully green at2d9bf03; missing helper deployment is resolved. Latest candidate repo-audit47201706904 fails specifically at Changed approved SRAM signoff config because D-196 selects the new derived LEF, while the frozen manifest still describes the old qualified config. No qualification receipt was falsified or gate weakened. OfficialGDS47200778860 now actually passes GeneratePDN for both VPWR and VGND (PSM-0040) and reached detailed placement; the physical blocker is cleared in the real official engine, not only the local replay. Remaining audit reconciliation requires complete fresh physical qualification and reviewed input/evidence binding. Physical inputs remain identical across54ec314 and the formal-only2d9bf03 follow-up.

OfficialGDS47200778860 fully succeeded on54ec314: gds, precheck, gl_test and viewer all green. The gds job took2h44m53s; the official gate-level smoke suite passed3/3. Signoff logs report clear routing/KLayoutDRC/LVS and no setup/hold/slew/cap violations. Exact final metrics and input inventory are downloading before qualification/adoption. Prepared existing manual protocol replay to take an explicit expected branch, preserving exact official workflow, successful status, commit and artifact identity checks; default remains main. This enables full22-protocol qualification of the successful isolated candidate without modifying any official workflow or starting another hardening.

Final official metrics verified: allsetup/hold/electrical/antenna/power-grid/routeDRC/KLayoutDRC/LVS counts0; raw Magic overlaps0. Fast hold+0.146526906ns; typical+0.340438909ns; slow+0.696669187ns. Aggregate setupWS0at allcorners, with all1000standard paths ending at latches, so no positive functional margin inferred. Bound36physical inputs and finalODB/NL/GDS/SPEF hashes in the official-green receipt. Launched exact-source full22-protocol replay47230863512. Prepared separate read-only current-engine extracted functional setup audit; it must reproduce official corner slack and preserve input hashes. Main adoption and qualification audit remain pending downstream evidence; no phase gate ticked prematurely.

Published green-run evidence and read-only audit tooling at4c34b80. Launched official-timing-audit47231546777 for exact successfulGDS47200778860. Protocol-replay47230863512 is executing allfour shards. These are read-only timing/functional checks, not new physical runs. Stopping point: their results are needed before final qualification/adoption and closing the historical-input audit gap.

Checked all workflows: officialGDS47200778860 remains fully green. Protocol replay47230863512 is running allfour shards; latest main lint/test/docs/repo-audit pass while formal/unit continue. Read-only audit47231546777 failed before STA due to eager Docker option order, not timing: no-TTY must precede dockerized. Reused the established invocation helper and corrected the standalone PDN diagnostic's same ordering. No official workflow or physical input change. Preparing corrected audit rerun.

Workflow audit: corrected timing47232256501 and full replay47230863512 both PASS. Source-bound extracted functional setup reserve fast+11.726777ns/typical+7.594975ns/slow+0.359268ns; actual endpoint inventory2435flopD+24outputs,25worstpaths percorner. ODB/NL/SPEF hashes independently match official47200778860. Full replay22/22, zero failures/skips, exact official netlist and required sigrok. Saved compact receipts and updated green-run evidence. Latest main formal/lint/test/docs/repo-audit pass; four main unit runs remain in progress, with latest Python/Verilator jobs passed and Icarus chip/Phase3job running. No new failure beyond the superseded audit launcher and expected old candidate qualification guard. Main adoption/checklist closure not performed in this status-check turn.

Started the approved parallel Phase3qualification work. Prepared five-group exact-official-netlist replay for28port-level cases: memory/ACK4,extended personalities6,recorded captures3,metamorphic13,independent peer2. Explicitly exclude RTL-internal ACK entry and SRAM rotation monitors from GL, retaining their separate RTL/formal evidence. Exact-source preflight binds candidate54ec314, all relevant software/program/vendor files, official artifact and current PDK model hashes; helpers81/81pass. Local routed startup checks3/3pass with known pads and2435monitored resettable flop outputs after load. Current-main compiler and candidate produce identical27default program images and complete host load sequences. Staged D-193matching model/test semantics74/74pass when isolated from main pytest's pythonpath; no main model/RTL adoption yet. Initial local peer wire traffic completed correctly but sandbox libusb initialization yielded empty sigrok decode; same saved trace decodes outside sandbox. Running corrected local peer preflight with sigrok available. No official workflow or physical input changed.

Launched five-group Phase3netlist replay47237528033. Local exact-netlist peer rerun2/2PASS with both400kHz-class and measured1MHzprofiles and sigrok, no skips. Source-bound production merged-output integration now passes full/lean unbounded safety and depth16covers; separate maintained output/mode proofs4PASS and all3fault controls rejected. Formal source hashes match official54ec314; no RTL changed. Helper tests83PASS. Restored missing approved D-193record from host-halt-policy branch, explicitly retaining pending main adoption. Started isolated final-core Basys3mapping and WindowsVivado build using maintained board adapter/FPGAstorage substitutions, so this gate can be refreshed without another ASIC change. Current replay jobs are reported in progress but GitHub has not exposed step logs yet; no result claimed. Main physical inputs and official workflows remain untouched.

Final-core Artix7 board synthesis preflight passed. WindowsVivado2025.2 is running from isolated build/final-basys3-candidate, with output under build/basys3-vivado-ixqgkm77 and exact input hashes saved before launch. No board is programmed. Published verification updates will preserve native ASIC inputs; pending dependencies are the28-case routed showcase workflow and final-core Vivado implementation, followed by reviewed main integration.


All five Phase3routed groups and aggregate47237528033 PASS:28/28 with zero selected failures/skips. Final-core Vivado bitstream PASS:20ns,+3.157nssetup,+0.037nshold,zero routing/DRC findings; input hashes unchanged. Prepared exact36-input integration from successful official54ec314 with matching D-193model/tests/contract and all newer main tooling preserved. New qualification record retains the old manifest and admits only reviewed D-185/D-196settings;103helper tests pass, including20new qualification controls and29historical staging tests on pinned old source. Strict lint, generated files,74model semantics and native host guard induction/fault controls pass. L2smoke2048clocks passes; million-clock refresh is running with no divergence through300000clocks, and both priority/cursor injections are detected after clean baselines. Official jobs unchanged. Preparing main publication; final main GDS/CI and formal checklist reconciliation remain required before Phase3closure.

Final integration L2 refresh completed: 1,000,000 clocks compared with zero divergences; one test passed, no failures/skips. Compact source/model/scoreboard/XML/log hashes recorded in docs/reports/phase3_final_l2_result.json. All36 physical inputs still exactly match qualified54ec314; all four official workflows and historical manifest unchanged. Latest main CI remains pending Icarus unit jobs; no GDS currently running. Integration remains isolated and unpublished. No phase-exit box ticked. Next: final formal source/evidence reconciliation, integration publication by the user under the current Git rule, and official main GDS/CI.

Continued independent formal reconciliation on the integration checkout: native SRAM rotation safety passed ABC PDR; its cover plus scheduler/decode refresh are running sequentially in local session78129. This does not depend on old main unit/docs jobs and changes no RTL or official workflow. Final aggregate formal gate remains open until receipts and source bindings are reviewed.

Completed local integration formal refresh: SRAM rotation plus cover; scheduler lane/fabric plus covers;52decode fields and corrupt-tag control; channel and RX suites with fault controls;6pad safety/cover tasks;TX cursor/effect suite and shared host induction on2x4/3x6with8guard-removal controls. Compact source/property/log receipts saved in docs/reports/phase3_final_*formal.json and phase3_final_scheduler_rotation_decode.json. No RTL, official workflow or phase-exit checkbox changed. Exit checklist9/11marked passed; aggregate formal and final-mainGDSremain open, and final CI must be refreshed after integration. Next: review property coverage/premises, then publish reviewed integration under the current user-run Git policy.

Formal coverage review found the lane-register halted-write rule was not explicitly covered by the shared host runner (the guard lives inside trw_lane). Added source-extracted combinational proof scripts/formal_lane_host_guard.py: native guard passes for arbitrary prior register/state values, running writes have no effect, halted writes preserve unselected registers, and removing RUN protection gives a counterexample. Added it only to our formal workflow and saved phase3_final_lane_host_formal.json. No RTL or official workflow changed. Repo audit and whitespace checks pass. Phase3exit count remains9/11; final main adoption/CI and aggregate scope acceptance remain required.

User explicitly approved agent publication after the current AGENTS Git restriction. Preparing separate scoped commits for exact qualified RTL, derived SRAM abstract/config, matching model, qualification/formal tooling, our CI, and evidence/docs, followed by fast-forward main and push. Pre-publication check confirms all36 physical inputs byte-identical to official54ec314 and all four official workflow files unchanged. No active hardening will be canceled. Final main GDS/CI and aggregate formal acceptance remain pending; no new phase box ticked.

Verified publication: six scoped commits were pushed to main through aa4a243; official GDS47246278170 is running. Formal47246278262, test47246278152, lint47246278144, docs47246278350 and repo-audit47246278241 pass. Unit47246278322has both RTL jobs failing at the same stale pin-config write expectation. Recovered omitted policy-aware L1 host tests from the D-193 branch; all7cases now pass on Icarus and Verilator, with source/XML receipt and BUGS entry. Preparing test/docs-only publication. No physical input changes, so the current hardening is retained. Final acceptance remains pending GDS/unit and formal scope review.

Completed final-main formal acceptance review on aa4a243/run47246278262. Downloaded actual CI artifacts; all recorded native source hashes match adopted production RTL. Reviewed63 expected SBY outcomes (native PASS / fault counterexamples) and68 TX outcomes with per-property scopes, unbounded proofs versus bounded covers/scenarios distinguished. Saved phase3_main_formal_acceptance.json and updated CLAIMS/VERIFICATION/current summaries and historical-report status notes. Ticked only the aggregate formal exit gate with that evidence:10/11 exit boxes marked passed; final GDS and full unit refresh remain required. Host-test fix published separately at 258f1f4 without physical changes; current GDS 47246278170 is retained. Next: validate main artifacts when available, verify refreshed unit CI, then reconcile final checklist/summary.

Prepared the final-main artifact acceptance sequence in the official-GDS report: verify all jobs/violations/routing time and source inventory, compare actual netlist/ODB/SPEF and model/constraint identity, measure functional setup through the read-only audit, and choose replay reuse only from exact identity (otherwise rerun both suites). Corrected unit 47247559767 is running; existing GDS 47246278170 remains running. Final artifact-dependent checks are deliberately not claimed complete.

2026-12-04 04:32UTC workflow status check: latest-main0f4f57c unit47248042105is fully green across Python, Icarus and Verilator; formal47248042232, test47248042252, lint47248042167, docs47248042291 and repo-audit47248042116also pass. The restored host policy tests resolved the previous unit failure in both corrected runs. Official mainGDS47246278170is still in progress in BuildGDS, approximately2h46after start. Its API log snapshot ends at01:51UTC detailed placement, so the actual current routing substage cannot be established from that stale snapshot. No new failure reported; remaining dependency is complete official GDS and final artifact acceptance. No phase checkbox changed and no status-only push made.

04:35UTC runtime comparison: successful candidate GDS job47200778860took2h44m53s; main47246278170has run about2h49, only several minutes longer so far. Logs confirm same official action commit, LibreLane dev8, support-tools53ac72e, PDKe73adb and Ubuntu image20261129.29.1; early placed instance area also matches497205.48um². Main log API still stops at01:51 detailed placement, so a stage-specific slowdown/hang is not established. Hosted runner/runtime/I/O variation is a possible explanation, not a diagnosed cause. No cancellation, rerun or source change.

Main GDS47246278170fullyPASS: all four jobs, 10/10prechecks,3/3officialGLtests; GDS2h48m41s, actual detailedrouting1h22m15.154s. Independently checked all required violation counts0; all36physical input hashes and25embeddedsourcefilesmatch. Netlist/ODBbyteidentical to47200778860; normalized GDS differs only in BGNLIB/BGNSTRtimestamps, SPEFonlyDATE. Fresh extracted timing audit47268837447PASS: functional setupfast+11.726777/typ+7.594975/slow+0.359268ns; fast hold+0.146526906ns. Saved compact main official/timing receipts. Four compiler files differ from prior replay inventory, so launched22protocol47269784566and28showcase47269784558with officialmainidentity. Ticked the GDSexitbox and refreshed finalunit/formalevidence:11/11exititemsnowhavepassing evidence, but phase3remainsopenuntil new replay workflows pass under the phase-endgreenCIrule. NoPhase4started, noRTL/config/officialworkflowchanged. Next collect bothreplayreceipts, publish one final evidence group, verifyCIand closephase.

Verified both final-main replay workflows succeeded: protocol47269784566=22/22, showcase47269784558=28/28, no selected failures/skips. Downloaded real aggregates; checked protocol XML coverage, all five showcase case inventories, exact official source/netlist/PDK/model identity and all current software hashes (185 entries; count corrected during repository review). Recorded two compact receipts and refreshed the active qualification manifest to actual main official/timing/replay evidence. Historical records remain unchanged. Repo audit and103helpertestsPASS. Latest-main6f9c4aa unit47270260626has Python/VerilatorPASS and Icaruschip/Phase3jobrunning; all other latestpushCIpasses. Consolidated closure evidence is prepared locally without another status-only push while that last job runs. Phase3remainsopen solely for finalgreenCI; noPhase4started, noRTL/config/officialworkflowchange. Next collect lastunitresult, publish final evidence group and closephasewhenallrequiredCIisgreen.

Continued phase-end review: latest unit47270260626 still runs the Icarus chip/L3/rotation/Phase3 suite after successful Python and Verilator jobs. All other latest-push CI is green. Latest scheduled nightly47071497169also passes (historical sourcec457d98; no fresh nightly result claimed). Consolidated main replay receipts, qualified-input manifest, claims and summary are ready locally; audit and103helpertests pass. No additional hardware/code change is justified. Holding the single closing evidence publication while the remaining unit result is pending, avoiding another status-only CI cycle. Phase3not declared closed; noPhase4work started.

2026-12-04 Phase3exit accepted: latest-main6f9c4aa unit47270260626fullyPASS (Python, Icarus, Verilator), alongside test47270260586/lint47270260766/formal47270260680/docs47270260616/repo-audit47270260665. OfficialmainGDS47246278170, freshSTA47268837447, protocol47269784566=22/22 and showcase47269784558=28/28 allPASS with source/input bindings. All11exitboxes have evidence; recorded closure at validated6f9c4aa, updated active qualification manifest, closing receipts/CLAIMS, README/overview and replaced the accumulated milestone narrative with a plain-language final PHASE3summary (detailed history remains in WORKLOG/reports/Git). Preparing one consolidated documentation/evidence commit; noRTL/config/officialworkflow changes or newGDS. Next verify ordinaryCIonclosingpublication, then begin Phase4verification/coverage/freeze under existing entry rules; optionalRTLexpansionheld.

## December 4 — Repository readability review before Phase 4

Audited the 541-file main tree, documentation entry points, active versus historical evidence, qualified-input dependencies and current workflow descriptions. Found an unconditional seven-clock claim, stale Phase 2/3 status, an obsolete decoder-gate statement, an old PDK default hidden by the GL instructions, outdated FPGA plans and generated-encoding descriptions, and densely formatted audit helpers. Rewrote the reader-facing introduction, navigation, protocol guide, datasheet and physical-flow guide; added development, script and evidence indexes; updated ledger reading notes and two package/example READMEs. Preserved badge bar, contract, immutable receipts and fixture paths. Reformatted only two audit helpers with AST equality verified.

All 36 physical inputs and four official workflows remain byte-identical. Only two Markdown files differ within the 185-entry main replay inventory; executable sources are unchanged and old receipts are not relabeled as new runs. Repo audit, generated/source checks, documented UART compile/help and 103 helper tests pass. The review report and compact validation receipt record findings and source hashes. No Phase 4 implementation or exit item started, no new hardware or GDS run, no dependency update. Next publish the scoped cleanup groups, verify ordinary CI and begin Phase 4 only when required main checks are green.

Count correction from this review: the older candidate showcase receipt has 180 software entries; the final main receipt has 185. Earlier validation loops checked every dictionary entry, but recent explanatory prose reused the older number. Corrected the current claims/summary and annotated the affected log statement. The cleanup changes two README entries; all 183 other inventory files, including executable software, remain byte-identical.

## December 4 — Phase 4 entry

Cleanup commit e357898 has green test47279779371, repo-audit47279779458, lint47279779279, docs47279779429, unit47279779339 and formal47279779315. Recorded D-197 CAN expansion deferral under the existing late-entry rule and ticked only that Phase 4 exit item. Audited existing infrastructure: nightly runs Python/alternate firing-period tests, not long RTL lockstep; current L2 is a deterministic four-byte RX-priority workload. Starting source-bound seeded campaign preparation rather than treating repeated short tests as a completed 100-million-clock gate. Started the full existing Verilator chip/protocol suite with line/toggle coverage in build/phase4-coverage, required sigrok retained. No RTL, physical config or official workflow changed.

Phase 4 implementation progress: added optional seeded 8N1 payload stimulus while preserving the old default stream; added a source-bound shard runner/aggregate and separate manual workflow for20×5million compared clocks (max4parallel). Native seeded smoke and the wrapper smoke each pass2048clocks; the dirty local wrapper receipt is deliberately ineligible for campaign acceptance. Fourteen new stimulus/accounting controls pass; maintained helper suite now117PASS. Existing L2 baseline/fault-control run and the coverage-instrumented55-case chip suite are running locally. User explicitly approved D-198; updated I2C setup-before-rise/hold-through-high wording in phase/verification docs without RTL changes. The preflight report separates existing evidence, missing functional collectors, program-environment assumptions, partial reaction/isolation proofs and unresolved conditional L9 from passing gates. Only CAN decision1/9is ticked.

Pre-publication Phase4checks: native final-seed smoke passes2048comparedclocks; both legacy clean baselines pass, priority fault detected at99 and cursor fault at326. Seed tests also reject adjacent seeds that merely shift one common payload stream. Campaign receipt validation rejects short/missing/duplicate/dirty/wrong-seed/divergent shards, changed source identity, skipped XML, NaN time and mismatched actual logs; all117maintainedhelperspass. Prepared current compiler images/reports and exact53-bit slot words for UART/SPI-target/guarded-I2C proof inputs; no L5bpass claimed. Coverage suite is still running with no observed failure. Publishing separate test/tool/CI/docs groups and launching only the separate long lockstep workflow; no hardware/GDSchange.

Phase 4 follow-up: published campaign preparation at3cf2871 and launched47367321046;
four shards are running, with the remaining16queued behind max-parallel4.
Latest main test/lint/docs/repo-audit/formal are green; unit remains in progress.
D-198 approval is applied to the I2C proof wording. Added the actual compiled UART
lane service lemma: native unbounded PDR PASS, depth16cover PASS, scratch
missing-dequeue mutant FAIL at step10with a concrete SMT trace. The first mutant
run hit an ABC witness-converter ERROR; logged the tool issue and retained the
strict status/witness requirement. Added the runner to our separate formal
workflow and recorded local source-bound evidence. Full UART wire-level L5b
remains open; no exit checkbox was ticked. Coverage suite is still on case12/55
with earlier cases passing. Next: finish campaign/coverage collection and compose
pin/fabric/program proofs under explicit legal environment assumptions. RTL,
qualified physical inputs and all four official workflows remain unchanged.

Follow-up validation: repository audit and diff whitespace checks pass. Maintained
helper suite passes117/117using its required immutable historical checkout at
fc1e7a1. The first local invocation omitted TRIPWIRE_HISTORICAL_ROOT and correctly
rejected12historical staging checks against today's changed baseline; reran with
the same historical-source setup as CI, without weakening those checks.
Campaign47367321046still has4running,0completed and0failedshards at the final
status check. The new UART runner, our formal workflow update and its evidence
are local changes; no publication or CI execution of that new step is claimed.

Progress check: local coverage has advanced to case22/55(SMBus), with the first
21passing and no observed failure. Campaign47367321046still has four active
shards and sixteen queued; no completed shard is credited yet. Main3cf2871
formal/test/lint/repo-audit/docs are green; unit47367297215and scheduled
nightly47369969876are running. No additional Phase4gate closed in this check.

Later progress check: nightly47369969876is now green. Local coverage has passed
26/55cases and is running case27(NEC infrared), with no observed failure.
Campaign47367321046continues four active shards and sixteen queued, with no
completed or failed shards. Main unit47367297215remains in progress. Coverage
percentage and the long-campaign gate remain pending; no new exit item ticked.

Progress check: campaign47367321046has three successful five-million-clock jobs
(shards2,1,3), four running and thirteen queued, with no failures. The successful
jobs took approximately34,40and41minutes including setup. Final receipt aggregate
is still pending. All six main push workflows plus nightly are now green at
3cf2871. Local instrumented coverage has passed28/55cases and is running the
I2C memory case29; no coverage percentage or additional gate completion claimed.

Next progress check: first four campaign shards0–3allpass, representing20million
compared clocks before final aggregate validation; shards4–7run and12remain
queued, with no failures. Local coverage has passed31/55cases, including I2C
memory/recovery/guard, and is executing the RTL ACK-entry monitor(case32).
All six main push workflows and nightly remain green. No additional Phase4
exit gate is credited; coverage data is written when the simulation completes.

Parallel Phase4formal work: replaced the UART service harness's abstract mailbox
with the native producer and blocking consumer. Expanded symbolic raw words to
cover both good framing(DATA byte)and malformed framing(raw ERR), keeping the
six-clock service and nine-clock arrival premises. Native PDR passes; both
second-delivery covers reach step17at depth24, and missing-dequeue fails at10.
Added native115200-baud receiver cadence proof with arbitrary synchronized input,
including no completion during initialization; PDR passes and publish-every-clock
fault is rejected with a concrete SMT trace. Refreshed the general native RX
contract/cover on current sources rather than using a mismatched old local receipt.

The source-bound composition runner reruns all prerequisites, verifies matching
U1images and hashes, and records the assume/guarantee no-overrun derivation.
Final local run: service safety5.869s, two covers7.368s, dequeue control6.130s;
cadence safety0.964s, cadence control0.765s; RXcontract safety3.566s and covers1.087s.
Two monolithic combined attempts hit180swithout pass or counterexample; retained
under ignored build output and not credited. The maintained formal workflow now
runs the composition, with all artifacts retained, and the new Phase4summary and
reports record scope/limits. UART L5bacceptance and every other open gate remain
unticked. Repo audit and diff whitespace checks pass: physical inputs and all
four official workflows unchanged. Coverage reached45/55passed, case46running.
Next: fixed-config wire-frame evidence/review, then the remaining I2C/SPI proofs
and coverage gaps; long campaign and local coverage still run independently.

Final parallel-work checks: helper suite117/117PASS with the required historical
checkout. Added fail-closed checks for the exact compiled UART connections/tag
masks and U1receiver declaration, then reran the complete proof chain: all native
safety/cover tasks pass and both fault controls produce the required FAIL/traces.
Refreshed both local receipts and independently checked every composition source
hash. Repository audit and diff checks still pass. Coverage has passed47/55and
is on I2C LOOP/IDLE(case48). Latest campaign refresh attempts encountered GitHub
API connectivity errors, so no newer remote status is inferred. Prepared changes
remain local; no new formal CI result or Phase4gate completion is claimed.

Continued parallel work: native compiled-config I2C linked TX now passes
unbounded ACK/NACK setup/hold for Fast(30/65clocks, setup5)and Fast-mode
Plus(13/25, setup3), including native SCLsynchronization. Both levels have
completed covers. Scratch suppressed-ACK and high-phase-release faults fail
with concrete traces at steps42and46. Required timing profiles and the
no-carrier/no-preload/no-stretch premises are checked, with unchanged hardware
and official workflows. The separate formal workflow includes this conditional
lemma; program/RX/guard/memory delivery remains open, not an I2Cgate pass.

Local instrumented chip suite finished55/55PASS,0fail/skip, in7164.91s. First
unfiltered LCOV summary94.23%was mislabeled line coverage; audit found combined
toggle/expression counters in DArows. Logged the reporting bug and filtered by
native counter type before native LCOVconversion, retaining every line/branch
basic-block span and every zero-hit project line. Correct chip result915/987
(92.71%). Launched existing FULL1/FULL0pin,host,lane,pad component suites with
coverage in parallel:60+60+7+9+1allpass,0fail/skip. Source-checked combined
coverage984/987(99.70%),192totalcases. Explained two cached-BITSYNC fallback
lines and one assertion-failure diagnostic without removing them. Pad component
uses its existing generic NU6; host and chip use generated2lane/4unit counts.
New collector rejects missing/duplicate/failed/skipped tests and verifies every
literal parameterized variant; rawdatabases/logs remain ignored build artifacts.

Prepared coverage/I2C receipts and reports, updated Phase4summary and recorded
the numeric line-target result under the task list. Functional coverage remains
open and no complete exit checkbox was ticked. Latest live remote read, outside
the network-restricted sandbox: campaign47367321046has8successful shards
(40millionclocks),4running,8queued,0failed. Final aggregate remains pending.

End-of-session validation: all 132 maintained CI-helper tests pass, including
15 new coverage accounting/rejection checks. The final repository audit and
diff whitespace checks pass. Coverage receipts retain every original source
hash and identify all six passing simulation runs; I2C proof receipts match
the final local runner. No physical input or official workflow changed. All
new tools, our separate formal workflow changes and reports remain local.
Next: functional covergroup collection, UART acceptance/integration review,
I2C program-delivery composition and SPI program proof, alongside the remote
lockstep campaign. Numeric line coverage is complete; the combined coverage
gate and L5b gate remain open.

### December 4 — Phase 4 long campaign accepted; conditional proofs and runtime bins

Applied the user's explicit approvals of D-199 (shared-boundary isolation),
D-200 (immediate-action reaction premises) and D-201 (defer optional Hardcaml).
The bound, hardware, qualified physical inputs and official workflows are fixed.
No H0/H1/H2 pass is claimed.

Campaign47367321046 finished all20distinct seeded5-million-clock shards and
its aggregate successfully. Downloaded every XML/log/receipt and reproduced
aggregation locally:100,000,000compared clocks,zero divergences. The local
aggregate exactly matches the published summary, and every bound campaign
input still matches the current file. Recorded phase4_lockstep_100m.json and
ticked that exit item. Phase4now has2/9exit items complete. This is twenty
seeded RX-priority workloads, not arbitrary-program or whole-chip proof.

Expanded native reaction proof to both external edge polarities and all12
symbolic highest-priority reflex positions. Each polarity passes16-step BMC,
unbounded PDR and first/last-slot covers; deliberately scheduled100-clock
responses fail with actual witnesses. Native lane isolation passes unbounded
SMT induction with full-state equality and asserted pipeline invariants; the
16-step check uses that independently proved invariant. Input, backpressure
and SRAM entry-response controls each fail the observation assertion with
concrete traces. Reports name all matching-input premises. Combined reaction/
isolation exit item remains open for the complete evidence/CI review.

UART composition now uses the full native fabric and registered HOST_OUT
consumer. Host reads may stall between replies; the previous reply must be
consumed before the next arrival. The compiled selectors come from legal-source
tables. Native service PDR and covers pass; a scratch DATA-only subscription
rejecting ERR fails with a real SMT trace. Cadence proof, cadence mutation and
native RX contract/covers all pass in a fresh source-bound composition run.
The earlier isolated ideal-sink lemma remains separate evidence. UART L5b
acceptance still needs fixed-config wire/acceptance review; no physical host
SPI service guarantee is inferred.

Corrected an off-by-one I2C harness phase counter and added four exact SCL
witness-checker tests. Native proofs pass at exact low/high65/30and25/13clocks,
with symbolic command delivery0..8clocks into preceding high and latest-delivery
ACK/NACK covers. Suppressed ACK and early-release controls fail at steps40/44.
Logged the harness bug; no native RTL fault was observed. Compiled I2C address/
write and SPI payload-service lemmas pass native PDR/covers. Native SPI sample
proof checks all8bits at rising edges and rejects a wrong-bit scratch mutation.
Program/RX/guard/memory composition obligations are explicitly retained.

New runtime lane collector observes all4,096encoded field crosses,4tag/head
combinations,12ready counts,12priority positions,4urgent/routine combinations,
and4implicit block causes. New native channel monitor observes all15blocking/
tap topologies on accepted loads, actual producer stalls and tap drops. All
four lane/channel × Icarus/Verilator cases pass,0fail/skips, including replay
of the exact prepared CI shell commands. Compact source-bound receipts retain
artifact hashes, not raw logs. Pin-unit, rotation and protocol functional
accounting remain open. Native toggle review preserves per-run hierarchy and
parameter identities and does not pool missing directions across instances;
remaining zero-hit classification stays open.

Prepared a separate Phase4job in our formal workflow and a new phase4-functional
workflow, keeping every official template job unchanged. Local YAML parsing
caught and corrected missing steps keys; command replay caught/confirmed each
module's required output environment. All146CI-helper tests pass. Repository
audit confirms qualified inputs, official workflows, source lists, generated
files, documentation links and vendored packages match. Diff whitespace checks
pass. Every change remains local under the current user-supplied Git rule;
no commit, push or new remote CI success is claimed. Raw proof/simulation data
remain ignored under build/.

Next: complete pin/rotation/protocol functional groups and zero-toggle review;
finish the native I2C/SPI composition and UART wire-level acceptance obligations;
review reaction/isolation together with existing fabric/rotation evidence.
Then publish verification changes through the user's Git process and require
CI on the eventual freeze revision before final physical qualification/tagging.

### December 4 — Publish verification; accept reaction/isolation and add pin bins

User explicitly approved pushes again, overriding the supplied AGENTS Git rule
for this work. Made four concise group commits077404f,11c55b6,7a22ce1,6d07380
and pushed them to remote main. No src/info/macro change was pending; checked
remote main before publication. Seven expected push workflows started.

Formal47422478258 passes both jobs at6d07380, including native reaction,
isolation, fabric and SRAM rotation checks. Downloaded Phase4artifact and checked
current source hashes plus every reaction/isolation proof-log and witness hash.
Reviewed the matching local fabric-boundary receipt and the native rotation
runner/properties against the same committed sources. Recorded combined
acceptance receipt and ticked F-SCHED-3/F-ISO-1 under D-199/D-200. Phase4now3/9.
Unconditional latency and shared-memory protection remain unclaimed.

Phase4-functional47422478327 passed both Verilator jobs but failed both Icarus
jobs before simulation: bundled OSS CAD Suite libm cannot satisfy GLIBC_2.38
needed by hosted Python3.11.18. Downloaded both actual failed logs to pinpoint
the environment mismatch. Corrected our separate workflow to install and assert
system Icarus/vvp selection, matching existing unit CI. Added failure-log tails.
No official workflow, acceptance gate or hardware was edited.

Added read-only native pin coverage over the existing60full-unit oracles, with
an additional final bin gate. Both Icarus and Verilator pass61/61,0fail/skips.
All11TX CTRL operations are taken in meaningful modes, all4RXmodes covered,
both linked edges, native LATE/stretch wait/OVERRUN and consecutive autorearmed
words observed. Ignored commands in inappropriate modes earn no bin. Existing
source tests/drivers are unchanged. The wrapper rejects incomplete or changed
oracle inventories and verifies source hashes before accepting the report.

Expanded our functional workflow to six block/simulator variants. Replayed its
exact corrected shell commands locally: lane1+channel1+pin61 per simulator,
126testcase executions,allpass,0fail/skip. Compact receipt binds final command
results and workflow hash. These are replays of existing pin oracles with new
coverage, not122extra unique line-coverage cases. Rotation/protocol accounting
and zero-toggle classification still remain open.

Added real wrong-response controls to all three compiled SPI/I2C service lemmas.
Native PDR and covers pass again; changing one SPI length-constant bit or the
relevant I2C ACK immediate in scratch images produces a concrete SMT FAIL for
each case. Updated the receipt/report. XFER entry state now derives from the
compiler image instead of a duplicated numeric state encoding. This does not
close wire-level L5b composition obligations.

Final local checks: all146maintained CI-helper tests pass; repository audit and
whitespace checks pass. Qualified physical inputs and official workflows remain
unchanged. Prepared the pin-test, formal-control, CI-environment and evidence
follow-up in separate publication groups. Next: inspect follow-up functional
CI, complete rotation/protocol functional accounting and native protocol proof
composition. Final freeze CI/GDS/tagging remains later, with no new physical
qualification claimed by verification-only changes.

### December 4 — Expand firmware coverage on the qualified hardware

Added separate SPI controller mode/word-size and UART even-parity firmware.
The original examples, RTL, physical configuration and official template
workflows remain unchanged. SPI uses five reflex slots, two constants and four
existing pin units. UART 8E1 uses four TX slots and five RX slots across the two
existing lanes; neither image adds a routine or hardware.

SPI modes 0–3, 8/16-bit words and periods 20/50 pass 18 model checks and 17/17
checks on each of Icarus RTL, Verilator RTL and the exact qualified netlist.
UART 8E1 TX/RX at 9600, 115200, 460800 and 1 Mbaud pass four model cases and
9/9 checks on each native simulator and the qualified netlist. Independent
edge/frame peers and sigrok check the captures. All 24 matrix captures match
across the three native replays at 20 ns sampling resolution. Additional actual
default-image and legacy 8N1 RX endpoint witnesses pass 7/7 per simulator/netlist,
including bad-stop recovery. Finite 1 Mbaud bursts do not establish sustainable
host throughput. Receipts and limits are in PHASE4_FIRMWARE_MATRIX.md.

The SPI draft needed a native completion barrier and CS-qualified receive clock
handling; retained the failing-barrier control and independent expected data.
An initial gate replay selected an older cached cell model. Hash validation
rejected that result; stopped its UART follow-up, fetched the exact qualified
PDK revision and reran both matrices successfully. The maintained preflight now
checks the netlist, physical inputs and all four cell/SRAM model hashes before
acceptance. Only the correct-model replays count. Both issues are in BUGS.md.

Completed native coverage for all eight SRAM requester combinations under both
RTL simulators. Corrected toggle reporting to describe Verilator's merged
hierarchy groups; no new toggle-closure claim. Accepted the conditional default
8N1 receive-only no-overrun composition with a 256-frame full-chip wire witness,
including four bad stops, host-drain checks and independent decoding. Corrected
the formal startup premise to require three quiet clocks consistently. The new
8E1 image is explicitly outside that accepted theorem.

Added native compiled SPI lane-to-transmitter one-byte composition, an I2C
START/guard/first-ACK prefix lemma, and an I2C memory-lane delimiter-consumption
lemma. Native proofs and covers pass; real corrupted-image/subscription controls
produce counterexamples. Arbitrary-gap I2C timed out and is not accepted. These
scoped results do not close the full SPI/I2C target proof obligations.

Expanded our separate functional workflow to eight blocks on two simulators,
with explicit model tests, completeness receipts and decoder artifacts. Added
SPI composition, delimiter and default UART wire acceptance to our separate
formal workflow. The fixed-gap I2C diagnostic remains local evidence. All seven
push workflows on prior main c92e59d are green, including formal 47424011030 and
functional 47424011141; this expanded package still needs fresh CI.

Final local validation: 185 helper/model checks pass, workflow shell syntax and
Python compilation pass, source-bound receipt hashes match, repository audit
and whitespace checks pass. No physical-input or official-workflow differences.
Publication uses the user's standing explicit commit/push approval, with scoped
commits and no attribution trailer. Phase 4 remains 3/9: no compound exit box
was ticked from partial evidence. Next: inspect the expanded CI, implement/test
I2C controller arbitration loss, finish program-proof composition and classify
toggle gaps before the final freeze qualification, tag and release.

### December 4 — Advance arbitration, coverage review and freeze readiness in parallel

Reviewed the seven b7e2746 push workflows. Expanded formal 47462612109 and all
16 functional jobs in 47462612158 pass. Downloaded the formal artifact and
checked proof source manifests, native SPI/delimiter logs, covers and deliberate
fault witnesses, plus conditional UART acceptance. Unit's Python and Verilator
jobs pass; its Icarus job is still finishing at this checkpoint.

Added a separate write-side I2C arbitration prototype using existing
LEVEL/WAIT/SAMPLE commands. Cost: one lane, 12 reflex slots, two existing units,
135 SRAM words including entries, no hardware change. All 16 model cases and
17/17 cases under each RTL simulator pass. Each loss bit is exercised at two
timing settings; tests verify ERR, released outputs through the winning byte,
STOP-to-START bus-free time, queued retry and independent target/sigrok recovery
without reset or reload. Qualified-netlist replay is running against the exact
official netlist and matching four models; it is not accepted yet. Host use is
one outstanding byte, writes only; no reads, repeated START or arbitrary
multi-controller clock synchronization claim. D-203 and the arbitration report
record that scope; no protocol requirement or exit gate was waived.

The draft's stale-cursor/incorrect-SYNC recovery wait failed the tBUF oracle.
Fixed the firmware using a re-anchored timed release and completion handshakes.
The rival now finishes its remaining byte/ACK clocks before STOP. Retained the
strict waveform and decoder assertions. BUGS.md records the firmware issue.

Classified only exact structural/invariant zero-toggle identities, preserving
all original counters and unresolved points. Chip has 125 classified and 3,675
unresolved zero directions; analogous per-run counts are reported separately.
A directed live-owner reset test passes both simulators and records both reset
directions in its additional Verilator dataset. Original coverage is not erased
or pooled across unrelated native groups. Added five classifier tests.

Two-byte SPI and arbitrary-gap I2C scratch proof experiments each passed safety,
covers and a real fault control, but maintained reruns hit tool budgets. Kept
I2C wait-state changes in ignored build prototypes and retained the accepted
fixed-prefix runner unchanged. Added optional two-byte generation to the SPI
runner, kept it out of required CI, and reran the default one-byte proof/covers/
control successfully. Generator tests caught a word-count shadowing mistake in
the draft; corrected names and checked both generated proof problems. No expanded
L5b acceptance is claimed from the intermittent experiments.

Expanded our separate functional matrix with arbitration and pad-reset jobs.
Prepared a freeze-readiness report identifying every remaining exit obligation.
Local final checks: 208 helper/model tests pass, workflow shell syntax passes,
repository audit and whitespace checks pass. Physical inputs and official
workflows match the qualified baseline; no unpushed hardware changes. Publishing
verified groups uses the user's standing commit/push approval. Phase 4 stays
3/9, with no newly ticked compound item. Next: collect the arbitration qualified
replay and fresh CI, then finish remaining toggle/program-proof composition
before selecting the freeze revision and running official GDS/Basys 3 on it.

## December 4, 2026 — Parallel verification and clean handoff

Phase 4 remains **3/9**; no exit box was newly ticked. The qualified hardware,
physical inputs and official workflows remain unchanged. All seven push
workflows at the previous revision a7a58a9 pass; the changes below need fresh CI.

Fixed firmware timing found by stronger independent I2C edge checks: observed
SCL-rise anchoring after stretching, queued START completion before SCL timing,
and STOP-to-START spacing. The write-side arbitration image now costs 153 SRAM
words, one lane, 12 slots and two existing units. Changed the original
controller default PERIOD from 124 to 130 for Fast-mode tLOW. BUGS.md records
the findings; D-203 records the cost and limited write-side scope. Final model
matrix passes 36 checks, including fault controls; both RTL simulators pass
35/35 native checks with independent decoding. Logs and receipts are under
build/phase4-i2c-final-{icarus,verilator}. Qualified gate replay of the final
image is still running under build/phase4-i2c-final-qualified-gl. Historical
17/30-case passes are not qualification of the final firmware.

Added a stable native two-byte SPI proof using a separately proved publication-
timer refinement. Added native memory-lane CTRL-only and full-fabric/guard
first-ACK composition. Their safety, covers and deliberate-fault counterexamples
pass. A premise audit exposed a conservative nine-clock ACK command window;
the new native transmitter proof covers it with unchanged setup/hold gates.
The wire RX premise, later memory transactions and recovery remain open.
Source-bound receipts and exact scope are in the protocol-composition and
compiler-premise reports. D-204 records the decomposition; no spec was changed.

Directed host readback checks pass on both simulators. Exact native counter
comparison exercises 255 of the previous 694 zero directions, leaving 439
unobserved in both datasets. Original counters and unresolved obligations stay
visible. Added six comparison tests. Final helper/model regression passes
241 tests; compiler regression passes 36. Expanded only our separate formal
and phase4-functional workflows to reproduce the new checks.

Prepared docs/HANDOFF.md with baseline hashes, local output locations,
reproduction commands and remaining gates. The user's request is a clean,
committed and pushed handoff, using the standing publication approval. Next:
collect the final qualified replay and fresh CI, then complete remaining L5b
composition and coverage review before selecting a freeze revision. No Phase 5
work, hardware improvement or automatic monitor/launcher was started.

## December 5, 2026 — Accept final firmware replay and green CI checkpoint

The six scoped groups were committed and pushed to main at 7defd5d, leaving a
clean worktree. All seven push workflows pass at that revision, including
expanded formal 47474187970 and phase4-functional 47474188013; nightly
47541352963 passes too. The exact run list is retained in
reports/phase4_checkpoint_7defd5d.json. This is verification CI evidence, not the
final freeze's official GDS/Basys acceptance.

The final qualified-netlist I2C replay completed **35/35, zero failures/skips**
in 1,640.99 seconds. Rechecked exact official netlist 47246278170, all four
models and physical inputs after completion. Validated complete XML, all
16 loss/12 normal/4 standard timing functional case identities, all three
collectors and current source hashes. The progress receipt now accepts the
final firmware matrix across model, both RTL simulators and qualified netlist.
This is functional simulation without SDF, with no new physical timing claim.

Updated HANDOFF.md, claims, reports and summary to distinguish this accepted
matrix from the earlier 17/30-case history. Phase 4 remains **3/9**, no new exit
box ticked. No local test or watcher remains running. Next substantive work:
prove native wire-RX publication/framing and connect selection/queued responses
to the existing I2C prefix/ACK lemmas; finish wider composition and toggle
review before choosing the freeze revision. Keep the qualified hardware fixed.
This documentation-only checkpoint needs its own CI after publication.

## December 5, 2026 — Prove native sampled-pad RX before further composition

Continued L5b work on unchanged hardware. Added formal_i2c_wire_rx.py and a
native synchronizer/pin-I/O/full-U0/producer harness using the target's compiled
configuration and current top-level unit parameters. An independent raw-pad
monitor checks START/STOP polarity, DATA, exact token publication at the
three-clock observer boundary and 8/1 framing across two arbitrary bytes and
ACK samples. Continuous selection, no TX/restart and immediate producer drain
remain explicit premises; EVENT timestamps and analog behavior are unclaimed.

Final unbounded safety passes in 97.732 seconds; both complete transfer covers
pass at step 170 in 5.911 seconds. Wrong order, lost framing alternation and
corrupted publication each fail with an actual counterexample. Preserved the
initial paused-cover timeout under ignored build history; BUGS.md explains the
fixed-witness optimization, which does not restrict safety.

The compiler-premise audit now checks this receive-only bound, both covers,
three controls and separate safety/cover configurations. Seven additional
negative/acceptance tests pass; the complete helper/model regression is 248/248.
Repository audit, formal workflow shell syntax and whitespace checks pass.
Only our separate formal workflow gains the new proof and artifact directory.
Source-bound receipts and PHASE4_I2C_WIRE_RX.md record the accepted local scope.

At the latest observation, main 4885822 has formal, test, docs, lint and
repo-audit green; unit is running and phase4-functional queued. New source/CI
commits need their own fresh CI. Updated HANDOFF.md and reports before publishing
small scoped groups under the user's standing approval. Phase 4 remains 3/9;
no exit box was newly ticked. Next: connect guard selection, actual fabric
release and TX echo/framing to this RX lemma and the first-ACK/hold proofs,
then finish later memory/recovery and remaining SPI/coverage obligations.

## December 5, 2026 — Use CI time to compose native ACK TX and RX

Main 71a7200 now has six push workflows green, including formal 47548138591
and functional matrix 47548138574. Unit 47548138552 still runs its Icarus
chip/protocol suite; its Python and Verilator jobs pass. No GDS run was launched.

Added formal_i2c_ack_rx.py: native U0 TX drives digital open-drain SDA feedback
into native RX. Two arbitrary incoming bytes receive independently delayed
single-bit ACK/NACK commands within 3–9 clocks. The proof checks byte contents,
token timing, 8/1 framing, drive during ACK-high and suppression of self-echo
ACK samples. It assumes continuous selection, immediate RX drain and supplied
commands. Timestamp values, guard/fabric/memory delivery, read-data transmission
and full transaction recovery remain outside this lemma.

PDR attempts exceeded the local budget. Induction diagnostics identified
unreachable monitor/queue/TX states; added asserted width, phase and state
relationships instead of assumptions. Read-only observation ports in scratch
RX/TX/unit copies expose native state; reversing the added exports restores
each source byte for byte. No repository RTL or physical input was changed.
Rejected timeout/error attempts remain only in ignored build history.

The final independent-delay run passes unbounded k-induction in 2.915 seconds,
both complete transfer covers at step 190 in 8.254 seconds, and two deliberate
faults with actual reset-reachable counterexamples in 5.385/5.236 seconds.
The compiler-premise audit accepts the combined window without promoting it
to full wire/program composition. Seven new acceptance/rejection tests bring
the helper/model regression to 255/255. Source bindings, repository audit,
workflow shell syntax and whitespace checks pass. Our separate formal workflow
now reproduces the proof and uploads its artifacts; official workflows stay fixed.

Updated reports, claims, summary and HANDOFF.md. Publishing four scoped groups
under the user's standing approval, preserving a clean handoff. Phase 4 stays
3/9; no exit box ticked. Next: establish guard selection, actual producer
release and lane/fabric command delivery for the combined lemmas, then finish
read-data/later-memory/recovery, SPI composition and coverage review. Fresh CI
on the new checkpoint is required; no local proof or watcher remains running.

## December 5, 2026 — Complete host and pad-owner baseline zero review

Continued independent coverage work while CI runs. Added real SPI host
transactions for every owner register/legal owner, protected pads, IRQ masks,
all HOST_IN payload/tag bits, refusal while blocked, RUN/live, both SRAM
endpoints, four unmapped addresses and each lane's slot/register/STEP strobe.
The combined old-extremes/new-transactions suite passes 2/2 on Icarus and
Verilator. The new test performs 80 owner readback checks, 14 IRQ masks,
15 accepted tokens, one blocked push and both lane masks. No RTL changed.

The exact counter reviewer accounts for all 694 host baseline zero directions:
422 observed in directed runs, 124 structural/invariant, 128 constant host
fixture directions, eight parameter-dependent IRQ zeros and twelve guarded
padding directions. Raw 272 zeros remain; none is relabelled a hit or removed.
The standalone pad-owner component similarly accounts for 17 baseline zeros:
one reset direction observed, sixteen structural/invariant. These two component
reviews are complete, not full-chip or per-physical-instance toggle closure.

The reviewer binds actual native identities and source/parameter/harness
dependencies, rejects collapsed or changed inventories, and preserves historical
firmware hashes. Its baseline annotation check caught the documented local-only
label difference; only that exact annotation is permitted. Fifteen new tests
cover false-acceptance cases; the full helper/model regression passes 270/270.
Repository audit, workflow YAML/shell syntax, source hashes and whitespace pass.
Our separate functional workflow runs both host cases and retains raw Verilator
coverage for future review. No official workflow or physical input changed.

All seven push workflows now pass at 71a7200, recorded in the checkpoint receipt.
At 61755ee, six pass including formal/functional; unit remains running at the
last observation. Updated HANDOFF.md with evidence retention and remaining work;
publishing small scoped groups under the standing approval. Phase 4 stays 3/9,
no exit box ticked. Next: finish chip, full/lean pin-unit and lane review and
the wider protocol matrix, plus remaining I2C/SPI composition. New coverage/CI
changes need fresh CI. No local simulation or monitor remains running.

## December 5, 2026 — Bounded lean constant review

Kept this session to one short independent review without a new CAD/simulation
campaign. Added a source-bound classifier for the exact integrated FULL=0
baseline. It checks the generated/spec core mask, optional cfg slice bindings,
native no-BITSYNC literal assignments and configuration/unit/TX connections.
Only known lean hierarchy/parameter identities qualify; full/chip/vendor and
wildcard contexts are not credited. Timers and other state remain unresolved.

Of the original 1,395 lean zero directions, 596 are now explained: 524 masked
field views, 62 no-BITSYNC outputs and ten disabled cache-flag views. All 4,404
direction counters and raw hits are preserved; 799 zeros remain unresolved.
This is source review, not new simulation coverage or a formal proof.

Ten new rejection/width/source tests pass; the full helper/model regression
passes 280/280. Source hashes and immutable raw baseline hash match. Updated
the report, summary, claims and handoff. No RTL, configuration, workflow or gate
changed; no Phase 4 checkbox ticked (still 3/9). Next: review the remaining lean
state and chip/full-pin/lane gaps, and continue the pending I2C/SPI composition.
Keep the tree committed and pushed under the user's standing approval before
starting another experiment; no local long-running task was started.
At the final CI observation, bf39e1b has six push checks green, including
formal 47556134942 and functional 47556134933; unit 47556134983 is still running.


## December 5, 2026 — Repeated SPI proof and committed handoff

Extended the default SPI target proof from fixed one/two-byte arrivals to an
unbounded number of complete bytes. The native path includes compiled L0,
U0 RX contention, U1 TX, channel endpoints, two-flop pad sampling, selection,
C_OE and the four-unit owner mux. Payloads, MOSI and pauses remain symbolic in
safety. HOST_OUT drainage, eight-clock first-sample setup, two-clock minimum
high/low phases, and five tail plus five interbyte gap clocks are explicit.
No unrestricted host throughput, partial-byte recovery or analog claim.

Final safety passes unbounded ABC PDR in 92.754 seconds. Both complete-transfer
covers pass in 10.849 seconds at steps [108, 151]. Four separate Z3 BMC controls produce
real FAIL/VCD witnesses: inverted shifted bit, ignored C_OE, early sample and
unrestricted fast-CS abort. The latter preserves a one-clock selection pulse
that overruns the firmware's bounded event path; it is outside acceptance,
not a claimed qualified RTL defect. An exploratory PDR witness-converter error
and a 180-second unrestricted cover timeout were not accepted. Covers now use
a fixed admissible schedule in separate scratch sources; safety remains fully
symbolic within its stated environment. No gate or timeout was weakened.

Receipt/report: phase4_spi_transactions.json and PHASE4_SPI_TRANSACTIONS.md.
The separate formal workflow now reproduces the command and uploads all proof
output; official template workflows, RTL, macros, info.yaml and physical config
are unchanged. Helper/model regression passes 280/280. Updated claims, summary,
bug/premise notes and HANDOFF.md. All seven push workflows pass at f031210,
including unit 47558360630 and formal 47558360658; this new checkpoint needs
fresh CI after publication. No Phase 4 checkbox ticked: still 3/9.

The user explicitly requested all work committed for another collaborator.
Commit proof/tools, our CI addition and documentation/evidence in separate normal
commits, then push together under the standing authorization. No local test or
watcher remains running. Next: inspect publication CI, then compose I2C guard,
actual producer release and lane/fabric ACK delivery, followed by memory/read
responses and recovery. Finish the remaining chip/full/lean/lane toggle review
and protocol-matrix audit before selecting a freeze revision for official GDS,
Basys 3, release assets and viewer. The hardware baseline remains qualified;
no fresh hardening was launched in this session.


## December 6, 2026 — Restore raw coverage and verify the published proof checkpoint

Inspected actual main/remote d1bfc163 and all eight current CI conclusions.
All seven push workflows pass, including unit 47602504614, formal 47602504580
and functional 47602504522 (22 jobs); nightly 47672397838 passes too. The
repeated-SPI artifact's 57 source bindings, safety/cover/control logs and six
VCD hashes match. Recorded compact checkpoint and SPI CI acceptance receipts.
This qualifies that published source, not the subsequent local additions.

Restored 41 top-level evidence files from the user's coverage ZIP. All 25 raw
artifact/LCOV hashes match the committed combined receipt; the documented
local-evidence annotation is preserved. Raw files remain unchanged under
build/phase4-coverage; archive is build/phase4-coverage-source.zip. No binaries
were extracted. Reconstructed the historical test root from exact Git revision
fc1e7a15bc669505062754cd57a57c519b94d02e, verifying all 521 exported blobs.

Extended the exact lean source review by 99 checked combinational explanations:
695 of 1,395 zeros explained, 700 unresolved, all 4,404 directions preserved.
New lane review explains five of 677 zeros (one previously known mask bit and
four enabled assertion diagnostics), leaving 672 of 4,670 directions unresolved.
Full-pin review explains 36 of 1,473 zeros, leaving 1,437 of 7,426 directions
unresolved. Source hashes, original raw/XML identities and negative controls
are checked; no source explanation becomes an exercised hit or per-chip credit.

Added native compiled-L0 EVENT timestamp equivalence. Unbounded ABC PDR passes
in 14.054 s, both polarity covers at step 7 pass in 9.187 s, and losing polarity
or erasing DATA produces actual FAIL/VCD controls. Added only this accepted
lemma to our separate formal workflow. Initial arbitrary-release input failed
a native assertion; the maintained proof names the real static-fabric monotone
release premise. Production RTL, physical inputs and official workflows stay fixed.

Retained an explicitly unaccepted raw-wire first-address integration draft.
It validates the CTRL-only L1 and EVENT-projection receipts, checks transport
placement, preserves actual producer release and asserts raw RX/data/selection
premises. A startup BMC trace caught the draft's too-short reset; four quiet
reset clocks and post-reset register loading now have regression coverage.
The integrated induction still times out at the unchanged 180-second budget.
No accepted final integration receipt exists; older covers and passing short
base cases do not substitute for safety. Both compiler composition flags and
the aggregate L5b exit remain open. An automatic approval review rejected an
engine-switch edit that removed an induction-specific check; retained the
existing engine and explicit success check rather than weakening acceptance.

The protocol audit now records exact remaining rate/error gaps. PERIOD=50
arbitration model exploration misses SCL rise because WAIT_RISE arms eight
clocks after its observed edge: four normal and eight loss/recovery cases fail.
Accepted 35-case native/qualified evidence at its recorded settings is unchanged.
Fast arbitration and native SPI-flash maximum-rate evidence remain obligations,
not waived requirements or new RTL bugs. Updated BUGS, CLAIMS, phase summary,
readiness and HANDOFF with these limits and the restored evidence locations.

Final checks: 394 helper/model tests pass; all three restored raw reviewers
reproduce their receipts; separate workflow YAML and 12 shell blocks parse;
repository audit and whitespace checks pass. No Phase 4 checkbox ticked: 3/9.
No commit/push, GDS, Basys build or unchanged long campaign was launched. No
local solver or agent remains running. Sandbox command startup stalled; approved
outside-sandbox commands completed the checks. Pending sandbox read requests
had no visible local shell/solver process and were not used as evidence.

Next: finish I2C composition through proved interfaces, including actual ACK
command delivery before later read/memory/recovery behavior. Close the explicit
rate/error matrix and chip/full/lean/lane toggle gaps. Then select and qualify
one freeze revision with required CI/GDS/Basys before tagging/releasing/viewer.
Local additions need user-authorized publication and fresh CI; prior-session
commit/push approvals were not reused.


## December 6, 2026 — Native configuration observations and first-address proof

Added native inactive-unit configuration tests on Icarus and baseline-matching
Verilator 5.053. The pin bench checks 201 writes/1,206 observations for each
full/lean parameterization; every 307/119 stored bit rises and falls. Sample-
delta and missing-bit scratch mutants fail actual assertions. The chip bench
checks 28 host-SPI bursts, 616 counted pattern writes and 464 observations across
all four banks, including caches and bank isolation. Both simulators pass.

Exact original native inventories match. Full: 871 of 1,473 original zeros now
hit, 36 separately explained, 566 unresolved of 7,426 directions. Lean: 237 of
1,395 now hit, 695 explained, 463 unresolved of 4,404. Chip separately observes
462 of 3,800 original zeros, leaving 3,338 still zero of 26,312 native-group
directions. No pooling or wildcard per-instance credit; raw counters unchanged.
Strict acceptance helpers, 40 focused tests and compact source/XML/raw receipts
are recorded in PHASE4_CONFIG_COVERAGE. Separate functional CI adds six jobs.

Native compiled guard completion passes unbounded PDR (1.723 s), covers and two
actual fault controls. Exact-driver pause monitor passes unbounded PDR (0.524 s)
and covers; the old equality has a real step-119 counterexample. The correction
uses min(response_age,3) without changing the nine-clock ACK deadline.

First-address native integration now passes unbounded Z3 k-induction (16.230 s),
three covers at 123/123/126 (47.477 s), and three semantic FAIL/VCD controls
(guard suppression, RX corruption, START dequeue removal). Independently checked
all 65 source hashes, proof logs and witnesses. It connects actual wire RX,
producer release, compiled L0/full fabric and guard to first ACK availability.
Read-only ROM, pipeline, idle TX and cursor refinements eliminate unreachable
induction histories. Earlier converter ERRORs, failed induction and the stale
fault-control anchor were not accepted. The dequeue mutant's ROM binding
matches its changed fixture, so its failure is a real release mismatch.

Report/receipt: PHASE4_I2C_FIRST_ADDRESS and phase4_i2c_first_address.json. The
separate formal workflow now includes event projection, guard completion,
driver monitor and accepted first-address proof. Direct guard feedback and
proved CTRL-only L1 reduction remain explicit. Endpoint precedes native U0 ACK
consumption/waveform; later reads, SRAM, queues and recovery remain open.
Neither compiler composition flag changes. No Phase 4 checkbox ticked: 3/9.

Final helper/model regression: 436 pass. Repository audit, separate workflow
YAML/17 shell blocks and whitespace checks pass. Protected RTL/physical inputs
and official workflows unchanged. Local additions uncommitted/unpublished;
no Git history/remote mutation, GDS, Basys or unchanged long campaign launched.
No local solver remains running at this checkpoint. Old defunct curl processes
are app-parented zombies with no work/CPU; the app server was not terminated.

Next: connect the real first-address availability endpoint to native U0 ACK
consumption/wire behavior, then later target read/data/memory/recovery. Continue
remaining toggle/matrix review and the fast-arbitration firmware gap. Publish
only with current-session authorization, then require fresh CI before any gate
acceptance that depends on it; no freeze GDS until proof/coverage gates close.


## December 6, 2026 — Cold cached reply, finite ACK wire and coverage closure work

Accepted the native cold L1 first-reply lemma: unbounded PDR 2.791 s, three
covers 4.894 s, real wrong-reply FAIL/VCD 4.347 s. Input CTRL3009 and direction
are consumed immediately under arbitrary gaps/monotone release. The endpoint
precedes SRAM access; later routine behavior is not claimed. Report/receipt:
PHASE4_I2C_FIRST_CACHED_REPLY and phase4_i2c_first_cached_reply.json.

Added a separate actual-L1/native U0 RX/TX/fabric/guard ACK draft with digital
open-drain feedback and the exact 304 loaded SRAM words at the documented
synchronous read boundary. Reads outside loaded words and writes before the
endpoint are assertions, not silently supplied contents. Three strengthened
fixed-schedule covers reach clock 140. Independent wire decoding confirms
A0 write ACK, A1 read ACK plus cached DATA70FF, and 00 nonmatching NACK; real
consumer sequence/release and own-ACK suppression match. Eleven checker tests
reject corrupted or incomplete evidence. Report/receipt: PHASE4_I2C_ACK_WITNESS
and phase4_i2c_ack_witness.json. This remains finite existential evidence.

Rejected early driver-only covers whose native waveform cone was absent.
Retained a real clock-119 failure of the old age helper after extending the
high phase; the exact corrected driver independently proves saturation at 12.
The wire/deadline oracle was not relaxed. Actual/reduced symbolic ACK attempts
have timeout or induction/converter ERROR outcomes, not accepted safety.
The composition prototype validates the cold lemma, asserts actual input
premises and permits unrestricted later producer outputs rather than assuming
silence. Read-only native cache, framing, RX-override and static-fabric
refinements address specific induction histories. Both compiler flags stay false.

Accepted native lean disabled carrier/PULSE state: PDR 0.621 s, two covers
1.021 s and three actual reset/carrier/pulse FAIL/VCD controls. Exact post-reset
state proof explains 94 additional lean zero directions, not exercised hits.
Twenty-two reviewer tests validate scope/width/evidence. Separate aggregate chip
review checks actual FULL/cache/FRAC/reset mapping and exact metadata equality
except hierarchy, explaining 94 chip group records once without physical-instance
inference. Thirteen tests reject cross-scope/mapping errors or contradictory hits.

New native 16-bit RX tests pass on Icarus and matching Verilator for FULL=0/1
and both orders: eight cases total, exact payloads/publication clocks and no
late/overrun. Source stamps stable. Eighteen acceptance tests preserve original
inventories and disjoint accounting. Full: 7,426 directions, 1,473 original
zeros = 871 configuration hits + 60 additional RX hits + 36 source explanations
+ 506 unresolved. Lean: 4,404 directions, 1,395 zeros = 237 configuration hits
+ 66 RX hits + 695 source explanations + 94 proof explanations + 303 unresolved.
Chip stays 26,312 records/3,800 original zeros: 462 observed, 94 aggregate proof
explanations, 3,244 unreviewed. Lane stays 672 unresolved. Raw counters and the
original source-line receipt are unchanged. Reports: PHASE4_RX_WORD_COVERAGE,
PHASE4_LEAN_DISABLED_STATE and PHASE4_CHIP_STATE_REVIEW, with compact receipts.

Our separate formal workflow adds only accepted cold-cache/lean-state proofs;
unaccepted ACK prototypes stay out. Separate functional workflow now has 32
jobs including RX-word cases and retains order collectors/raw coverage. Final
helper/model regression: 512 pass. YAML/17 shell blocks, repository audit and
whitespace pass; qualified inputs, official workflows and source lists match.
Read-only remote recheck confirms main d1bfc16, all seven push workflows and
nightly 47672397838 green. Local changes are unpublished and need fresh CI;
no commit/push/history mutation, GDS, Basys or unchanged long campaign launched.
No Phase 4 checkbox changed: 3/9. The latest ACK solver status is recorded in
the continuation immediately below; no watcher/automatic launcher was created.

Next: close first-ACK symbolic safety with real covers/controls, then later
read/write/SRAM/queued-response/recovery composition. Continue the remaining
component/chip/lane/matrix review and fast-arbitration firmware gap. Publish only
with current authorization; freeze CI/GDS/Basys and release/viewer remain later.


### ACK continuation outcome at this checkpoint

The latest maintained reduced ACK harness still has no accepted safety result.
Standard 32-step base checks pass; induction attempts either fail with
unreachable-state traces followed by witness-converter ERROR, or exhaust the
unchanged 180-second limit. A separate single deepest query (`-i -t 32:32`)
retains all 32 hypothesis states and assertions but skips shallow attempts;
it also times out at 180 s (exit 124), so no scheduling change is accepted.
No result.json is produced and this prototype remains outside required CI.

Specific traced corrections retain the original ACK oracle: native RX override,
OE and linked-TX timed-idle state are asserted via reversible observation ports;
static fabric/decoder assertions now persist beyond prefix completion. Driver
byte-finished/phase and response-age bounds prevent fictional completed prefixes.
Producer/consumer sequence and output reservation/EXEC relationships are asserted
in both directions. These are research refinements, not new accepted theorems or
qualified hardware fixes. Some earlier harness mistakes and weak covers consumed
time; rejected runs are not relabeled as new chip evidence.

All four accepted coverage/wire review receipts reproduce byte-for-byte from
retained raw evidence. Final repository and whitespace audits pass. No local
formal solver remains running. The old app-parented defunct curl terminal has
no live work or CPU; the application server was not killed. Remote main remains
d1bfc16 with previous DV CI green; new work remains local/unpublished.

Next proof step: separate actual command delivery/consumption from the longer
wire interaction, extend the native ACK interface to the queued eight-bit cold
read response, and prove the connecting premises. Do not infer completion from
separate latency numbers or finite traces. Later memory/read/write/recovery and
all remaining coverage/freeze gates remain open; Phase 4 is still 3/9.

## 2026-12-06 — Configurable formal budgets and checked passive pad inputs

Added a separate `formal_task_runtime.py` runner with a configurable 900-second
per-task default for the unaccepted composed-ACK prototype. It retains proof
depth/premises, explicit induction/PDR success checks, real FAIL witnesses,
stale-status removal, timeout rejection and process-group cleanup. Thirteen
runner tests pass, including parent/child cleanup. The shared formal runner
and accepted source-bound receipts remain unchanged.

A longer ACK attempt completed after approximately 234 s with basecase PASS
but induction failure/witness-converter ERROR; it is rejected, not proof
acceptance. Subsequent diagnostics exposed a missing guard-consumer relation
and then an incorrect harness assertion: native tag filtering also advances
consumer sequence. That assertion was corrected to relate producer token/tag
and consumer history. A later trace permits an unreachable cold-memory stage
zero after address completion; an asserted monotone history condition is now
under diagnostic check. Each rejected source/log/trace is retained separately
under ignored `build/formal_i2c_first_ack_composed_*_induction/`. No accepted
result receipt or compiler-composition flag is changed. The prototype remains
outside required CI.

Added `test_pin_pad_inputs.py`: all 24 native external inputs, 50 checked vectors
per run, NONE pin selectors and inactive unit, exact settled synchronizer/line
values and no RX/TX/late/overrun. Full/lean both pass Icarus and matching
Verilator (four runs). Exact original inventories match. Disjoint configuration,
RX and pad observations add 32 full/34 lean directions, leaving **474 full and
269 lean unresolved**, with 36/695 source explanations and 0/94 proof
explanations separate from exercised traffic. Original raw counters and line
receipt remain intact; no chip/wildcard/per-instance credit is inferred.

The compact pad-input receipt reproduces byte-for-byte. Fourteen acceptance
checker tests reject wrong/partial vectors, parameters/sources, inventory
changes, wildcard credit and duplicate accounting. Our separate functional
workflow now has 36 jobs with the added full/lean checks and raw artifacts.
These additions are local and have not passed remote CI. All protected official
workflows, RTL and qualified physical inputs are unchanged.

Validation: **539 helper/model tests pass** (17.75 s); repository audit passes
qualified-input, official-workflow, source-list, documentation, generated-file
and vendor checks. Functional workflow YAML/shell syntax and `git diff --check`
pass. HANDOFF, current claims/readiness/phase summary and report index updated.
No phase exit checkbox is ticked: **3/9**. Chip remains 3,244 unreviewed aggregate
records and lane 672 unresolved. Next coverage work is native timer/RX override/
BITSYNC review; next I2C work is checked command delivery/queued-read interaction,
then later SRAM/transactions/recovery. No commit or push performed.

Final ACK diagnostic outcome: the monotone cold-memory-stage refinement still
ends at 89 s with basecase PASS, induction failure at the requirement that the
read command be queued by the ACK high phase, and witness-converter ERROR.
This is not an accepted counterexample from reset or an accepted safety proof.
No stale accepted receipt is retained, no composition flags change and no
TRIPWIRE proof solver remains running. Preserve the generated native sources
and trace for the next smaller command-delivery/consumption proof; do not
repeat this graph unchanged or raise its budget as a substitute for the
missing inductive relationships. The new 900-second configurable budget
remains available for justified larger queries.

## 2026-12-06 — Native command delivery and broader checked coverage

No exit box is ticked: Phase 4 remains 3/9. Production RTL/spec/qualified physical
inputs and the four protected official workflow jobs remain unchanged. Work is
local; no commit or push was performed.

New accepted program evidence:
- `formal_i2c_first_command.py`: unbounded induction PASS 31.973 s, three
  endpoint covers PASS 50.100 s (steps 124/124/127), and actual blocked-TX,
  wrong-command, missing-consumer-release FAIL/VCD controls (47.300/62.721/
  65.768 s). Extends START/address visibility through real native U0 command
  take and L0 producer release. All 72 source/dependency bindings, logs and
  witnesses independently rechecked; native cover VCDs show DATA0, one actual
  take for matching A0/A1, no take for a nonmatching address, and release.
- `formal_i2c_first_read_command.py`: unbounded induction PASS 36.370 s, three
  covers PASS 53.518 s (steps 124/127/133), actual blocked cold reply, corrupted
  native OR forwarding, missing second-consumer-release FAIL/VCD controls
  (70.271/87.892/108.775 s). The initial cached FF is forwarded as DATA70FF
  and actually admitted by U0 TX. All 72 bindings/logs/witnesses rechecked.

Both retain explicit static/timing/direct-guard and proved cold-L1 reduction
premises. Later L1 outputs are unrestricted. They do not prove read-byte wire
transmission, later SRAM/queued/repeated/warm transactions or recovery. Whole
L5b and both compiler full-composition flags remain open. The wire-ACK release
extension is being checked separately; no result is accepted prematurely.

Receipt review caught the first command draft's incomplete dependency inventory.
That result was preserved separately as unaccepted receipt evidence; the full
hardware/prefix closure was added and all tasks rerun before acceptance. Read
continuation induction also exposed an impossible consumed-input/no-published-
producer state; the sticky native producer-valid/EXEC relationship is asserted
and proved, not assumed. A later wire extension exposed a ghost second-command
acceptance before the synchronized ACK falling edge; its phase relationship is
now asserted. These are harness issues, not qualified RTL bugs.

New directly checked native coverage:
- RX SETN: all 32 encodings, both orders, full/lean and both simulators (eight
  passing cases). Exact command/publication clocks and two persistent override
  words per encoding. Adds 20 full/20 lean directions to prior disjoint union;
  unresolved totals now **454 full / 249 lean**. Fourteen checker tests pass.
- Lane payloads: both simulators pass 20 host writes, 960 forwards and 1,440
  constant operations across every reflex index and both input/output ports.
  Exact take/EXEC-load/result checks add **334** original zero directions;
  **338** remain unresolved, with five separate source explanations. Nine
  checker tests pass.
- Chip lane stores: both simulators pass 130 actual SPI pattern bursts,
  520 word writes and 524 all-bank slot/K checks while halted. Masking and
  bank isolation checked; adds **553** chip aggregate directions beyond pin
  configuration. Combined observed original zeros are 1,015; 2,785 remain
  zero, of which 94 have separate lean-state proof explanations, leaving
  **2,691 unreviewed**. Thirteen checker tests pass. Wildcard groups counted
  once; no per-instance multiplier or component credit transfer.

All three compact coverage receipts reproduce byte-for-byte. Original raw
counters, denominators and 984/987 combined line receipt remain unchanged.
Separate functional CI now has 44 jobs, and accepted command proof scripts are
in separate formal CI. Current additions still need publication and fresh CI.
Regression: **575 helper/model tests pass** (21.73 s); repo audit, workflow
YAML/shell syntax and whitespace checks pass. Source-bound reports, claims,
HANDOFF, readiness and Phase 4 summary updated.

Compiler-premise audit initially found missing ignored prerequisite output.
Downloaded published formal artifact 15968097902 from green run 47602504580
(d1bfc16), restored 826 missing files across four prerequisite directories,
with zero existing-file conflicts. The ignored restoration record binds every
restored hash; existing files were preserved. Audit now passes isolated compiler/
native bounds and RX/ACK reconciliation. Both full-composition flags remain
false. No completed old campaign or qualified gate replay was rerun. Local
formal uses the workflow-pinned OSS CAD Suite release marker 20260629; coverage
uses the separately extracted original-matching 20260914 Verilator.

Remaining: finish wire-ACK acceptance honestly, then first read-byte wire and
later memory/response/recovery composition; review remaining exact component,
chip and lane gaps and the documented fast-arbitration/SPI maximum-rate matrix
obligations. Freeze revision/CI/Basys, GDS/AREA, release/tag and viewer follow
only after proof and coverage gates actually close.

### Final first wire-ACK acceptance

`formal_i2c_first_ack_release.py` now passes unbounded base/induction safety
(30.075 s), all three native write/read/nonmatching covers (64.068 s, each
step 140), and actual suppressed-ACK, own-ACK-publication and corrupted-native-
forward FAIL/VCD controls (122.262/156.972/82.702 s). All 73 source/dependency
bindings and every proof/control log/witness hash independently match.

The maintained independent wire decoder also accepts all three new cover VCDs:
A0/A1 ACK=0, nonmatching 01 NACK=1; actual command sequences DATA0 and, for read,
DATA70FF; producer/consumer release; native RX publication counts 2/2/3; exact
wire framing and ACK setup/hold/release. A separate compact wire-review receipt
binds those VCDs, decoder and proof receipt. This is a conditional first-prefix
composition with real RX/L0/fabric/guard/TX and the proved cold-L1 boundary,
not a full I2C theorem. Static configuration/timing/direct-guard limits remain;
read-byte completion, later SRAM/queued/repeated/warm transactions and recovery
remain open. No compiler flag or phase checkbox is changed.

The wire-ACK script is now in our separate formal workflow/artifact list. Final
repo audit, workflow syntax and whitespace checks pass; 575 helper/model tests
remain passing. No TRIPWIRE proof/simulation/coverage job remains running.
Current changes have not passed fresh remote CI and remain uncommitted; no
history/remote publication was performed. Phase 4 stays 3/9.

## December 7, 2026 — Cold read-byte acceptance and exact native coverage

Phase 4 remains **3/9**; no exit checkbox changed. The conditional cold first
read-byte theorem now passes unbounded safety (completed SBY log: 62 seconds),
three native covers (89.226/50.895/50.830 s) and three actual FAIL/VCD controls
(203.666/208.829/76.562 s). All 76 source/dependency bindings match. Independent
wire decoding checks initial A1/ACK/FF-byte/release, actual native command history
and own-read suppression, plus write/nonmatch endpoints. Reports:
`PHASE4_I2C_FIRST_READ_BYTE.md` and both compact JSON receipts. Safety remains
symbolic; covers/controls use admissible fixed schedules/addresses.

A runtime reset removed temporary tool/fixture caches and interrupted later
stages after safety completed. Strict stage recovery verifies exact SBY config,
all declared native source/ROM snapshots, status, footer, induction marker and
hashes before reusing completed evidence. Covers checkpoint separately. No
interrupted result or earlier failed draft is accepted. New checkpoint/decoder
checks pass; old accepted formal runtime/source bindings were preserved.

The cold byte uses the proved cold-L1 interface and direct guard feedback. It
ends before controller ACK/NACK. Later memory/queued/warm/repeated transactions
and recovery remain open; both full compiler-composition flags stay false.
The next native pad-owner integration is under active verification, unaccepted
until its safety/cover/control and independent witness review complete.

Coverage additions on unchanged native hardware: 695 exact chip lean constant
explanations (source review, not hits); 104 additional full-pin timer directions
(14 native Icarus/Verilator cases; prefix/restart scope); and all-nine-port tap
saturation/clear/refill passing both simulators against an independent F4 event
history. The tap run exercises 553 original zeros, 550 additional to prior chip
traffic. Chip union is now 1,565 observed plus 695 source and 94 proof explanations,
leaving 1,446 unreviewed of 3,800 original zeros. Full/lean/lane unresolved counts
are 350/249/338. Original counters/denominators remain intact; wildcard records
count once with no per-instance inference. New reports and receipts bind sources,
collectors, XML, raw native counters and retained matching compiler provenance.

The original-matching compiler cache disappeared, so the tap Verilator test used
a fresh process of its retained matching compiled bench (runtime 5.053 devel),
with binary/manifest and all 23 project compile inputs bound to earlier evidence.
No older compiler was substituted. Restore the exact compiler before rebuilding
that local coverage bench; CI's pinned native runs remain separate evidence.

Validation: **655 helper/model tests pass**, including 18 tap-evidence rejection
tests, after restoring the immutable historical fixture and verifying all 521
blobs against Git objects. Initial regression setup errors from missing fixture
revision metadata were fixed without bypassing the revision guard. Main history
and remote were unchanged. Our separate workflows now include the cold byte plus
decoder and tap traffic (48 functional jobs); no fresh remote CI exists for local
changes. Qualified RTL/physical inputs and official workflow jobs stay unchanged.

Remaining next steps: controller-response/later-memory I2C composition, exact
remaining chip/full/lean/lane review and wider protocol matrix, then freeze
revision/CI/Basys, official GDS/AREA, tag/artifacts and viewer only after gates
actually close. No commit/push/publication is authorized or performed.

### Native pad-owner extension accepted

The next integration completed in this continuation: actual four-unit pad owners
now route both SDA and internal guard feedback in the accepted cold FF-byte graph.
Native owner writes match the compiled map; other unit outputs/enables/selectors
are symbolic. Safety passes in 46.519 s; the complete native read cover passes in
89.261 s at step 204; deliberately stealing SDA ownership produces actual FAIL/VCD
in 20.478 s. All 79 sources/dependencies and complete task snapshots/logs/status/
witnesses match. Independent native mux and wire decoding pass, as do eight new
checker tests. Compact reports: `PHASE4_I2C_READ_PAD_OWNERS.md` and proof/wire JSONs.

This closes the direct guard/SDA pad-mux gap for the cold prefix, not controller
response/later transaction or full-L1 composition. The parent direct-feedback
report remains unchanged historical evidence. No compiler flag or gate was ticked.

Our separate formal workflow now runs first command/read-command/ACK/byte/owners
as five independent matrix jobs, each retaining the same 30-minute limit. This
avoids serial aggregate timeout as evidence grows; every check and artifact is
retained. YAML and embedded shell syntax checks pass. No official workflow edits.
No solver, native simulation or coverage job remains running after this proof.

Final validation after owner integration: **663 helper/model tests pass** in
34.40 seconds. Repository audit confirms qualified inputs, official workflows,
source lists, generated files, links and vendor packages; workflow YAML/embedded
shell and `git diff --check` pass. Compact owner and tap receipts match their
validated local result summaries. All verification processes have exited. Local
changes remain uncommitted and unpushed, without fresh remote CI.

## December 7, 2026 — Lane baseline review closes

Phase 4 remains 3/9. The native lane-component baseline zero review is now
complete: 672 of 677 original zeros exercised plus five retained source/fixture
explanations, zero unresolved. Original 4,670 directions/counters are unchanged.
New source-bound report/receipt: `PHASE4_LANE_SLOT_COVERAGE.md` and
`phase4_lane_slot_coverage.json`.

Native Icarus and original-matching Verilator each pass both maintained tests.
They check 1,536 all-slot action-field cases, 768 state/flag/tag/head conditions
(192 firing/576 blocked), four wide SRAM store/load/output routines, GETK/LDIH,
all-slot busy-CALL exclusion, urgent fetch preemption with real RIR retention,
F-selected EXT/SHOR and final synchronous reset. They add 338 observations beyond
the previous 334 payload hits; source explanations are not new hits. Sixteen
acceptance tests reject incomplete/wrong observations and changed identities.
Retained compiled bench provenance binds its binary/manifest, five project RTL/
bench inputs and prior compiler receipt; no older tool substitution.

Our separate functional workflow adds both native lane-slot runs, now 50 jobs,
with collectors/XML/raw toggle artifacts. Qualified hardware, protected template
workflows and existing accepted proof source bindings remain unchanged. No
commit/push or fresh remote CI for these local changes. Full/lean/chip remaining
reviews stay 350/249/1,446; the wider protocol matrix and whole coverage gate stay
open.

In parallel, `formal_i2c_native_read.py` now replaces the proved cold L1 reduction
with the actual compiled native L1 and one-clock exact SRAM reads in the full
RX/L0/fabric/guard/TX/pad-owner read graph. Initial base checks pass; unbounded
induction is research and must not be accepted without a complete result, covers
and actual fault controls. The script deliberately writes no accepted result.
Controller ACK/NACK and later response/memory/recovery remain open.

### Wide timed SHIFT prefix/restart evidence

All sixteen full/lean Icarus/Verilator cases pass with exact command/pad/restart
checks, no unexpected publication or late/overrun. Four large period encodings
exercise four additional full and 78 lean directions beyond prior unions. Full
now has 1,091 observed +36 source explanations +346 unresolved; lean has 435
observed +695 source +94 proof explanations +171 unresolved. Original inventories
and raw counters stay intact. Report/receipt: `PHASE4_LONG_PERIOD_COVERAGE.md`,
`phase4_long_period_coverage.json`. Ten acceptance rejection tests pass. Evidence
uses fresh processes of retained matching compiled full/lean benches, with all
project compilation inputs, binary/manifest and prior compiler receipts bound.
These are finite 270-observation prefixes/restarts, not completed long bursts.
Our separate functional workflow now has 54 jobs; qualified/protected inputs
remain unchanged. No new gate ticked, history change or publication.

Validation after both coverage acceptances: 689 helper/model tests pass. Repository
audit, accepted-receipt byte comparisons, workflow YAML/embedded shell syntax and
whitespace checks pass. Our separate functional matrix contains 54 jobs.

Actual-L1 research status: the first two induction attempts pass their 32-step
base checks but fail induction; both finish ERROR on witness-export sort errors,
so neither is accepted as a pass or a reset-reachable chip counterexample.
The preserved induction traces expose invented pre-direction routine activity
and an invalid later RPC/data-access history. The current draft asserts native
pre-direction state/register/pipeline history plus compiled advance-read RPC,
operand, register and output bounds. No assumptions or wire/timing oracles were
weakened. Current safety and separate complete-read cover tasks use independent
source snapshots; inspect their final raw status before any continuation.

### Finite actual-L1 cold-read witness passes

The native complete-read cover reaches step 204 and independently decodes the
FF wire byte, real mux/guard routing, native commands/releases, no own-read
publication and exact one-clock SRAM returns: entry2->299, instruction reads
299/300/301/302, data33->FF, instruction303/RET. Native advance_read returns to
M_WAIT with pointer1/cacheFF/RB0/RPC304. The maintained observed cover retains
write enable and no-write history; both are checked. The first cover had optimized
out write enable and was not sufficient for that additional memory claim. The
observed cover passes, and source regeneration reproduces every snapshot/config
exactly, allowing checked reuse of its completed stage. Ten checker tests reject
wrong memory/history/endpoints. Receipt/report: `phase4_i2c_native_read_wire_review.json`
and `PHASE4_I2C_NATIVE_READ_WITNESS.md`. This is explicitly finite evidence.

The third symbolic native-L1 attempt also fails induction and ends ERROR on
witness-export sort mismatch. No unbounded acceptance is claimed. Its trace
returns an impossible literal-ROM value and invalid RPC. A separate unchanged-
function `proc -norom` lowering variant is running under
`build/formal_i2c_native_read_logic/`; preserve/check that result before reruns.
The old draft sources and finite-witness bindings remain unchanged.

699 helper/model tests pass in 17.99 s. Our separate formal workflow now includes
the finite native-memory cover/decoder as a sixth cold-I2C job; the unaccepted
symbolic drafts are not required CI. Whole gate flags remain false and Phase 4
remains 3/9. Local changes remain uncommitted and unpublished.

Final checkpoint checks pass: repository audit, compiler-premise audit (both full
composition flags still false), workflow YAML/embedded shell syntax, accepted
receipt comparisons and whitespace. 699 helper/model tests pass. Qualified RTL/
physical sources and protected official workflows remain unchanged. Current exact
coverage remainders: lane0, full346, lean171, chip1446. Phase 4 remains 3/9.

One intended formal process remains running: unified session 88773,
`formal_i2c_native_read_logic.py`, raw safety log under
`build/formal_i2c_native_read_logic/safety.log`. Its base check passes and induction
is still pending at this checkpoint. No acceptance is recorded from it; check
its eventual conclusion before any rerun. Native simulations and other proof/
cover jobs have exited; no watcher was started. Local additions remain
uncommitted/unpushed and have no fresh remote CI.

## December 7, 2026 — Continue native L1 proof and wide framing coverage

The prior `proc -norom` attempt ended ERROR after induction failure. Model
inspection showed the ROM still existed: `read` deferred elaboration, so the
pass ran before the module existed and PREP subsequently inferred it. The current
unaccepted research variant explicitly elaborates hierarchy before lowering.
Its generated SMT model no longer contains the inferred literal ROM. No native
hardware, SRAM image, timing premise or oracle is changed. Check the running
source-matched result before any further rerun.

Wide BITSYNC frames now pass eight configurations on each native simulator: max
FRAME2047, lengths1365/682/31, SETN0/5/10/31, both orders, exact DATA/verdict
payloads and publication clocks. Fourteen evidence rejection tests pass. The
source-bound exact union adds 118 full-pin directions: 1,209 observed, 36 source
explanations, 228 unresolved of 1,473 original zeros. Raw native 7,426-direction
inventory and counters remain unchanged. No wildcard chip transfer or deferred
expanded CAN claim. Report/receipt: `PHASE4_BS_WIDE_COVERAGE.md` and
`phase4_bs_wide_coverage.json`. Separate functional CI adds both native cases,
now 56 jobs; local additions still need publication/fresh remote CI.

Wide LEVEL/GAP prescaled cursor checks are also running natively against exact
pad/command/restart oracles; their coverage is unaccepted until the completed
full/lean runs, exact union and checker validation are reviewed. Phase4 remains
3/9, with qualified hardware and protected official workflow jobs unchanged.

## December 8, 2026 — Publish the approved rc1 physical experiment

The user explicitly approved publication after the scoped Git-rule override
request. Publish only the separate rc1 trial workflow/helper/tests and D-210
failure evidence. Main RTL, src/config.json, info.yaml, macro collateral and
all four official workflows remain unchanged. The experiment checks out the
combined candidate f4d7aba3 and requests only GRT setup repair margin0→2ns in
an isolated checkout, using action715292c3/tools1ab70c74/LibreLane3.1.0rc1.
Its strict checker retains all corner counts,≥50ps hold reserve and positive
functional setup in a read-only extracted audit; no signoff gate is weakened.

Official48120028489 failed slow setup−1.433854ns/eight paths; fast hold
+0.120082ns and required electrical/antenna/routeDRC/KLayout/LVS counts0.
The older dev8 native layout is not rc1 qualification. See D-210 and
reports/PHASE4_OFFICIAL_RC1_REGRESSION.md. Additional verification work remains
local on fix/bs-sram-closure; it is not included in this scoped publication.
Tool/parser tests and YAML/shell syntax pass. Next push these reviewed groups,
dispatch phase4-rc1-setup-margin on main, and record the resulting run ID.

## December 8 — Bounded rc1 margin screen prepared

Confirmed trial 48168609766 stopped inside 2 ns post-global-routing setup
repair. Prepared separate 0.5 ns and 1.0 ns screens with a 75-minute
physical budget and a stop at post-repair STA. Official workflows and
production configuration are unchanged. Sixteen helper tests passed.
The screen remains local and has no physical result yet.

## December 9 — rc1 screen results and placement follow-up

Both jobs in 48224326873 exhausted the physical invocation budget inside
post-GRT setup repair. Both returned exit 137 and uploaded recipe artifacts,
without post-repair STA. No full trial is justified by these results.
Prepared a placement-margin variant at 0.5 and 1.0 ns. It changed the placement
target but ran through `STAMidPNR-3`; both jobs later timed out before producing
STA. See the December 9 result below. This was a separate diagnostic and is not
the official acceptance flow.

## December 9 — rc1 placement-margin screen failure analysis

Screen run 48358808653 completed with both 0.5 ns and 1.0 ns jobs failing at
“Run stock flow through post-repair STA.” The immediate failure is the screen's
own GNU `timeout`: the LibreLane process ran for the configured 75 minutes and
was killed (exit 137). In the available 0.5 ns log tail, OpenROAD was still
printing optimizer iterations (around iteration 2,910), not reporting a timing,
DRC, or RTL failure. Thus these jobs establish that this repair target did not
finish inside the experiment budget; they do not establish whether repaired
timing would pass. The 1.0 ns job failed at the same step with the same elapsed
runtime, but a separate API log extraction was unavailable, so its exact kill
line is not independently verified.

The experiment also was not bounded to placement: dispatch input selected
`stage=placement`, but the invocation targeted `OpenROAD.STAMidPNR-3`, running
many later stages before stopping. This made the test expensive and obscured
whether placement repair itself completed. The downloaded artifacts contain
the trial configs and merged config, but no intermediate flow state or failing
step log; the configured upload globs only selected state files and the post-GRT
resizer log, so they did not preserve enough evidence to name the exact OpenROAD
substep responsible for the long optimization. This is an observability gap in
the experimental workflow, not the official GDS workflow. Neither job
produced a timing result or qualifies a full trial. No source or signoff
configuration changed. Do not rerun these margin tests. Per the user's
direction, future physical qualification will use the unchanged official GDS
workflow, not a margin-modified proxy.

## December 9 — Align timing work to official GDS

Compared `.github/workflows/gds.yaml`, `src/config.json`, the failed-screen
workflow and run 48358808653. Official GDS uses its unchanged `ttihp27a` action
and production config (20 ns clock, placement/GRT setup margins 0, existing
hold repair and all signoff gates). The auxiliary screen changed placement
margin and invoked standalone LibreLane through `OpenROAD.STAMidPNR-3`; its
result cannot predict official timing. D-210 now records the failed experiments
and the decision to stop margin screens.

From the actual official report 48120028489, evaluated a transient general TX
logic candidate: compute the `late` predicate by direct comparison rather than
using the widened subtractor sign bit. No cycle, constraint, register, primitive
or physical setting changed. `scripts/formal_tx_arithmetic.py` proves the native
cursor arithmetic property including the `late` relation and detects its
expected boundary mutant. Pin TX Icarus tests pass 19/19 for both lean and full
units; whole-design Verilator lint passes. The source file now matches `HEAD`
again and the candidate is not retained; no reason for that concurrent revert
was visible in this workspace. No physical evidence exists for the candidate.

The top-port Icarus suite failed at its maximum-rate UART/SPI/I2C cases. Running
the same suite against the unmodified HEAD `trw_pin_tx.v` in an isolated source
copy reproduced the same three failures. Thus this comparison does not isolate
a candidate regression, but those local Icarus-12 results are not counted as a
pass. Main's prior CI applies to the pre-candidate source. No physical evidence
exists for this RTL candidate yet; only the unchanged official GDS workflow on
the exact candidate revision can establish its setup, hold, route and signoff
result. No official workflow/config was edited and no run is currently pending.

## December 9 — Prepare one official-flow RTL timing candidate

After confirming the worktree was still at `3af4d7e1` with no source/config
changes and the latest main CI jobs green, reintroduced the TX late-predicate
candidate described in D-211. It removes the widened subtractor sign bit from
the `late` decision cone while retaining the original subtractor for cursor
arithmetic and underflow detection. This targets seven endpoints in official
GDS report 48120028489. The candidate remains a one-file hardware change; the
official GDS workflow, `src/config.json`, clock and all signoff checks are
unchanged.

Validation on this candidate: `scripts/formal_tx_arithmetic.py` reports native
proof SUCCESS and its expected `wrong_boundary` negative control FAIL; Icarus
pin TX is 19/19 for both FULL=0 and FULL=1; whole-design Verilator lint passes.
The local top-port Icarus max-rate failures previously observed reproduce with
the baseline RTL, so they remain an environment/baseline discrepancy, not a
candidate pass or failure. At this checkpoint no exact-candidate CI or physical
result existed; publication followed as recorded below.

Publication checkpoint: RTL commit `347d4a8e` and evidence/docs commit
`d59d5154` are on `origin/main`; the worktree is clean. The unchanged official
GDS workflow is queued as run 48388995179 on `d59d5154`. Candidate CI is also
queued or starting: test 48388995497, repo-audit 48388995239, lint 48388996044,
unit 48388995533, formal 48388995220, Phase4 functional 48388995331, and docs
48388995388. No phase gate was ticked by these in-progress results. Next: review
those CI results and the exact official GDS output; accept no timing claim until
the official run completes all its unchanged gates.

## December 9 — Review official D-211 GDS result

Official run [48388995179](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48388995179)
completed on `d59d5154` and failed the final slow-corner setup gate. Extracted
slow setup WNS is −0.7894858324 ns with four paths, versus −1.433854 ns/eight
paths on 48120028489: a +0.644368 ns improvement. Fast hold is +0.1213778001 ns
with zero violations; slow hold is +0.7151315 ns with zero violations. Routing
DRC, antenna, KLayout DRC, LVS, max slew and max capacitance checks pass with
zero reported violations. Precheck, gate-level tests and viewer did not run
because GDS hardening failed.

The remaining four worst paths launch from U0 pin-config word 4 bit 8 (period
bit 8) and end at fabric consumers c2/c1/c8/c3 `last_seq`, with slacks
−0.789486/−0.246875/−0.099234/−0.018471 ns. These are now the timing target;
the seven U2 cursor paths targeted by D-211 are no longer the reported worst
paths. Do not false-path pin-config latches: live reconfiguration is legal and
timed by the architecture. The retained post-GRT netlist confirms the same
source and endpoint flops and exposes a shared launch prefix through a hold
cell, a buffer tree and multiple logic stages, followed by consumer-specific
logic. This structural walk is not routed delay attribution; retrieve/review
the exact final max report before choosing another RTL change.

The GDS log reports the power-grid violation checker clear, 47 `DRT-0418`
warnings for SRAM macro terminals with no pins on the routing grid, then
successful LVS and KLayout DRC. I compared the complete warning inventory with
successful official run 47200778860: all 47 terminal names match exactly.
These recurring macro pin-access warnings are not a new SRAM regression or
reported fatal violation. Magic DRC is explicitly skipped by D-185 due to
unsupported macro abstract markers; this run does not claim zero raw Magic
markers. See [run evidence](reports/PHASE4_OFFICIAL_GDS_48388995179.md).

Next: retrieve/review the exact routed setup report and map the remaining
configuration-to-fabric path through RTL, then validate one focused equivalent
candidate locally. Keep official workflow, SDC, frozen physical config, SRAM
policy and all acceptance gates unchanged. No phase gate was closed.

## December 9 — Trace setup path and prepare BITSYNC boundary candidate

Reviewed the final slow-corner routed max report for official run 48388995179.
The four failing paths share U0 PERIOD[8] as launch and end at c2/c1/c8/c3
`last_seq`. The c2 path is 21.889063 ns against 21.099577 ns required. The
data cone runs through the BITSYNC resync and corrected boundary predicate,
SYNC-start status event, producer load and fabric tap update. Four inserted
hold-delay cells on the worst path contribute 2.633 ns; their presence is
recorded as path evidence, not a recommendation to remove hold repair.

Prototyped a single rewrite in `src/trw_pin_bs.v`: compute the branch-specific
boolean “corrected timer is below 256” instead of sending a 25-bit `tb_r` mux
through a wide comparator. A Yosys SAT miter proves exact equivalence to the
original predicate for all 25-bit timer and input values, including wraparound.
Generic mapping with the top's sample-delta and level-cache parameters changes
the pin BITSYNC module from 3350 to 3358 generic cells and reduces period-bit
logic depth 36→31 to `bnd`, 35→33 to `smp`, and 48→46 to `rx_load`. These are
screening numbers only, not PDK timing evidence.

The candidate passed all 21 FULL-unit BITSYNC tests on Icarus 12 and Verilator
5.053; it passed top-level UART/SPI/I2C replay on Icarus with
`TRIPWIRE_SKIP_SIGROK=1`; whole-design Verilator lint passes. The same top-level
tests without that flag fail their optional external decode assertions on
baseline RTL too: this machine's `sigrok-cli` exits 0 but emits no version or
decoder output. That local tool issue is separate from the hardware candidate.
No official workflow, SDC, SRAM policy or physical config changed. No Phase 4
gate closed. Latest main workflow check shows nightly run 48419685107 in
progress; official GDS 48388995179 is completed failure. Next: review nightly,
then publish this one-source candidate and run the unchanged official GDS flow
on the exact revision. Treat setup as open until final PDK routed WNS is
positive and all preexisting hold/electrical/physical gates remain green.

## December 9 — Candidate pushed; official GDS qualification started

The user pushed RTL commit `aaeaeaf7` and documentation commit `63ccf2af` to
main. Official GDS run [48423713607](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48423713607)
started on that revision and was at Build GDS when checked. Lint, unit, test,
formal, docs and Phase4-functional runs were launched; their results were still
pending at the check. Repo-audit 48423713633 failed at its qualified-input
check because `scripts/ci/verify_integrated_candidate.py` intentionally pins
the previously qualified `src/trw_pin_bs.v` hash. This is a physical
qualification guard, not a reason to update the manifest before evidence; keep
the audit strict until the candidate's official GDS completes. No Phase 4 gate
is closed by a running job. Next: monitor run 48423713607 through final routed
timing, inspect all candidate CI results, and update the qualified-input
baseline only after a fully green official run and review. No official
workflow, SDC, SRAM policy or physical configuration was changed.
## December 9 — Review of official BITSYNC/SRAM candidate hardening

Reviewed downloaded artifacts for official GDS run [48423713607](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48423713607), whose final commit receipt and source match main `63ccf2afaa0c6e50671043a945aedaaf4ad34c0e`. GDS, precheck, gate-level test and viewer succeeded; precheck is 10/10 and gate-level UART/SPI/I2C is 3/3. Final metrics: setup/hold violations 0 at all three corners; hold slack +0.160344 ns fast, +0.367798 ns typical, +0.753568 ns slow; route DRC, antenna, slew, capacitance, fanout, power grid, KLayout DRC and LVS errors all 0. The artifact BITSYNC RTL hash matches the pushed source. Current source, SRAM macro views and D-196 abstract match the reviewed artifacts; the D-185/D-196 signoff config verifier passes. Detailed route emits 47 DRT-0418 SRAM pin-grid warnings; Magic DRC remains explicitly skipped under D-185.

Important limitation: ordinary setup WNS/WS is 0 ns due a same-clock register-to-latch setup path at exactly 0 ns. Setup violation/TNS counts are zero, but this does not prove positive functional flop/output setup reserve. Local read-only STA is unavailable because matching LibreLane/Docker are not installed. The existing manual audit helper/workflow was pinned to `3.1.0.dev8`, but this official artifact records `3.1.0rc1`; updated them to validate and install the version recorded in the exact official artifact. The new validator tests pass 5/5 and workflow YAML parses; an explicit check against the downloaded artifact accepts its `3.1.0rc1` config/PDK pair. The active integrated-candidate manifest's physical source hashes differ only for `src/trw_pin_bs.v` and `src/trw_pin_tx.v`; do not update it until exact-run timing and routed protocol/showcase receipts are bound and validated. No official GDS workflow, config, constraints, SRAM policy or RTL changed. Added `docs/reports/PHASE4_OFFICIAL_GDS_48423713607.md` and updated the handoff so the completed run supersedes the older failure. No phase checklist box is newly closed. Next: publish the scoped helper/workflow/docs changes, run exact-revision timing and replay workflows, then reconcile the strict manifest and resume remaining Phase 4 proof/coverage work. Remote dispatch is currently blocked: `gh auth status` reports the configured token invalid, and GitHub API calls fail. No commit/push performed.
## December 10 — Exact-candidate timing audit passed; routed replays running

After reauthentication in the GitHub-enabled environment, confirmed official GDS 48423713607 is completed success on source `63ccf2afaa0c6e50671043a945aedaaf4ad34c0e`. Published the artifact-version-aware read-only timing audit and qualification documentation as separate commits `0be62247` and `87cf9ec3`; no RTL, physical inputs, constraints, or official GDS workflow changed. The timing workflow succeeded as run [48448285080](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48448285080). Downloaded and reviewed its receipt: exact official ODB/netlist/SPEF hashes, official metrics reproduced, no failures; positive functional setup reserve is +11.991773 ns fast, +0.827814 ns slow, +7.881153 ns typical over 2,435 flop-data endpoints and 24 outputs/corner. Thus the aggregate 0 ns setup WNS remains latch-limited, while the audited functional endpoint set has positive reserve. Started protocol replay [48448050845](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48448050845) and showcase replay [48448054962](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48448054962) on the exact official artifact; as of this entry both are still running (protocol serial/frames/debug/pulse/metamorphic/memory/personalities shards in progress, captures and peer complete; showcase groups in progress). Strict manifest remains unchanged until aggregate receipts arrive. CI repo-audit currently fails on the expected old `src/trw_pin_bs.v` physical hash; the other main workflows triggered by the documentation push are being monitored. Next: inspect both replay aggregates, bind exact receipts, update active qualification manifest, rerun repo-audit, then resume Phase 4 proof/coverage failures. No checklist item newly closed.

## December 10 — Exact-run replay complete; refresh source-bound I2C evidence

Verified the official artifact's read-only extracted timing audit 48448285080
and both exact-artifact replay workflows. Protocol replay 48448050845 is
SUCCESS, 22/22 passed, 0 failed/skipped. Showcase replay 48448054962 is
SUCCESS, 28/28 passed, 0 failed/selected-skipped. Both bind to official GDS run
48423713607, source 63ccf2afaa0c6e50671043a945aedaaf4ad34c0e, and final netlist
SHA-256 2ad10eb68598d531959d22bbb7b639877afab0abb82587f232daa69f16e61a69.
These are gate-level functional replays without SDF.

Current Phase 4 checklist remains 3/9: CAN deferral, 100M-clock lockstep and
F-SCHED-3/F-ISO-1 are complete; L5b, coverage/toggle closure, freeze commit CI
plus Basys 3, freeze-commit GDS/runtime/AREA, tag/release and frozen Pages
viewer remain open. On 87cf9ec3, test/docs/lint/phase4-functional passed; unit
48448256343 later completed successfully (verified at 02:38 UTC). Formal 48448256451 failed on stale
source guards; repo-audit 48448256391 failed on the old physical-input
manifest. No failure indicates a positive-proof counterexample. Do not weaken
either guard.

Refreshed the actual I2C prefix-composition, first-address, first-command,
first-read-command and first-ACK-release receipts against the current RTL.
Positive safety/reachability proofs and endpoint covers pass; expected mutated
fault controls each fail with witnesses. The source hashes were current in those initial five reports. At this first
checkpoint, `formal_i2c_first_read_byte.py` was still running and the dependent
pad-owner/native-read receipts had not yet been rebound. The later December 10
entry below records completion and the refreshed receipt chain. The previous UART
native RX proof and SPI sample/program/transaction proofs completed earlier in
formal run 48448256451, but its final full-chip UART acceptance step was skipped
after the I2C guard failure; the existing UART acceptance receipt is stale and
must be refreshed before treating that L5b subitem as closed. No Phase 4 box
was newly checked. No hardware, physical config, constraints or official
workflow changed; no commit or push was made.

At that checkpoint, the next actions were to finish the read-byte and dependent
owner witnesses. The later entry below records those completions. Remaining
work is current-source full-chip UART acceptance, strict physical-manifest
reconciliation from exact-run evidence, and a fresh full CI run. Coverage and
freeze gates remain outstanding. Local proof output remains in ignored `build/`;
reproduce from `.venv` with OSS CAD Suite appended to PATH.


## December 10 — Rebind current Phase 4 receipts and clarify remaining L5b work

Updated `HANDOFF.md` with a nine-item Phase 4 table and separate UART/SPI/I2C scope. Refreshed source-bound SPI receipts from formal run 48448256451 after checking their input hashes. Rebuilt the dependent cold-I2C receipt chain in order: first address, cached reply, first command, read command, ACK release, read byte, four-unit pad ownership and native-L1 wire/memory decoder. The first-byte chain passes its safety tasks, covers and deliberate controls. Its finite native-L1 trace observes seven exact SRAM address/data returns and ends at pointer 1/cache FF/routine return. Five focused receipt-checker modules pass 110 tests. No whole-I2C L5b gate is claimed.

Latest main workflow snapshot: timing audit, phase4-functional, lint, docs, test and unit pass at 87cf9ec3; formal and repo-audit fail at stale receipt/physical-manifest guards. These local receipt updates have not been pushed or checked by a new CI run. The Phase 4 checklist remains 3/9; no gate was closed. No hardware, physical configuration, constraints or official workflow changed.

Next: close the profile-to-compiler timing composition and later I2C transaction/recovery cases; refresh current-source UART full-chip acceptance; resolve the strict physical manifest from exact qualified-run evidence; then rerun full CI before considering a freeze revision.


## December 10 — Review CI after receipt commits

Confirmed the user's two documentation/evidence commits are on `origin/main` at
`5e1bc34a`; working tree was clean before this follow-up. Latest CI is complete:
formal 48462937586, lint 48462937610, test 48462937606, phase4-functional
48462937559, unit 48462937566 and docs 48462937499 passed. The formal workflow
includes the full-chip UART acceptance (`uart_l5b_accepted: true`) and all
Phase 4 component jobs, including cold-I2C read-byte/native-owner witnesses.
Repo-audit 48462937555 still fails because `phase3_integrated_physical_manifest.json`
has the old `src/trw_pin_bs.v` hash. The official GDS/timing/protocol/showcase
evidence remains green for the exact artifact; no hardening reran for these
docs/evidence commits.

Reviewed the formal artifact rather than treating the green workflow as proof of
full I2C closure. `phase4-compiler-premise-audit.json` has
`phase4_gate_complete: false`: required command availability is 9 clocks, the
original proven window is 8 (uncovered), the wider 9-clock case is covered but
its entry premises are unproven, and native wire-RX/later-memory composition
flags remain false. Thus Phase 4 remains 3/9, and L5b remains open. Next: bind
the real compiled/fabric/guard/memory response to the I2C timing windows, complete
the later-transaction composition, then update the qualified-input manifest
from the exact official GDS plus timing and replay receipts and rerun repo-audit.
No RTL, physical configuration, official workflow or gate was changed.

## December 10 — Refresh physical evidence manifest and reconcile UART/SPI compiler reports

Bound the active Phase 3 physical-input manifest to exact official GDS run
48423713607, extracted timing run 48448285080, and exact-netlist protocol and
showcase replay runs 48448050845 and 48448054962. Added compact source-bound
receipts for the official result and both replay aggregates. Updated the
qualification test fixture to build from the current manifest rather than the
older historical baseline. The manifest verifier continues to check the
unchanged official workflow, signoff policy and all physical source hashes.

Fresh local `repo_audit.py` passes, including `qualified_inputs_match` and
`official_workflows_unchanged`. The focused qualification tests pass 27/27;
`git diff --check` is clean. This is only local validation: the last remote
repo-audit run 48462937555 failed against the old manifest on `5e1bc34a`, so a
new CI result requires the user to commit/push these changes. No physical
source, RTL, GDS workflow or signoff configuration changed, and no Phase 4
checklist item was closed.

Compared fresh `tripc` reports against formal run 48462937586. SPI's embedded
compiler report matches fresh output exactly for one-word, two-word and
repeated-transaction proofs. UART's fresh report keeps general L0 service
unclassified; the current conditional receive-only UART acceptance does not
contradict that classification because it adds explicit host-drain and
fixed-configuration premises. Recorded the comparison and scope in
`docs/reports/PHASE4_TRIPC_RECONCILIATION_48462937586.md` and updated the
handoff. The same formal run still leaves aggregate L5b open: I2C's original
8-clock proven window does not cover the 9-clock requirement, and its native
wire-RX/later-memory composition flags remain false. Phase 4 remains 3/9.

## December 10 — Clean stopping point before publication

Confirmed the working tree holds only the manifest refresh, its test fixture,
the four new evidence receipts/reports and docs; a later coverage-reviewer rerun
wrote only ignored `build/` outputs. Re-validated before commit: focused
qualification tests 20/20, local `repo_audit.py` all true
(`qualified_inputs_match`, `official_workflows_unchanged`, source lists, links,
generated files), JSON receipts parse, `git diff --check` clean. No RTL, physical
configuration or official workflow changed, so no hardening is triggered. No
checklist box ticked; Phase 4 remains 3/9.

Next: after publication, confirm remote repo-audit passes on the new revision;
then resume the I2C 9-clock window/compiler composition (L5b) and the remaining
chip/full/lean/lane coverage review.


## 2026-12-10: RX contract fix and cloud requalification candidate

Read current main and public CI, confirmed the P8/P38 event/sample phase-reset
bug remains in qualified RTL, and adopted the one-assignment fix on
`fix/rx-phase-reset-current` from `8d2a95c3`. Physical config and official workflow
jobs are unchanged. Default pin tests now include twelve length/order cases;
72 test functions pass on each of full/lean Icarus/Verilator. Removing only the
fix causes twelve real assertion failures. Current-source native RX producer
safety/covers/five controls and scoped framing PDR/both-order covers/two
controls pass. Compact source-bound receipts accompany the RX report; raw
artifacts remain ignored. Added framing proof to our formal workflow.

Inspected main repo-audit 48709872349: physical/repository audit passes, but a
helper rejects the stale TX hash in the lean-state receipt. Reran the actual
current-TX proof, covers and three controls, refreshed that receipt, and passed
45 focused helper checks. Main formal and phase4-functional are green on
`8d2a95c3`; those runs precede this RX change.

Affected I2C receipt refresh is running in dependency order. Physical
qualification is pending; the strict manifest is retained and must reject the
changed RX until genuine new official evidence exists. GDS/screens will run in
cloud CI per the user's instruction. No exit boxes ticked (3/9 documented).
Next: publish candidate, inspect its CI/GDS, finish source-bound I2C refresh,
and continue current-source coverage checks without transferring old counters.


### December 10 continuation — native cache advance, recovered BITSYNC blocker

Published current RX candidate as `fix/rx-phase-reset-current` at `62bd4bf4`.
The first push name collided with an older remote RX branch; inspected and
preserved it without force-pushing. Official cloud GDS48714772345 is building;
no local physical jobs or duplicate GDS were launched. Its repo-audit correctly
rejects the RX hash. Candidate lint/docs/test pass; unit/formal/functional are
still pending. Main stays on its qualified source. The decoder-enabled local
whole-chip trial was stopped and excluded after confirming the sandbox makes
sigrok return empty output; the same smoke passes outside the sandbox.

Added a genuinely new native-L1 cache-advance theorem: ABC PDR safety18.817s,
two covers11.019s, bad-return/bad-increment actual FAIL/VCD7.096/8.512s.
Independent cover review checks all seven compiled one-clock SRAM returns,
four-clock grant cadence and pointer1/cacheFF/M_WAIT/PC304 endpoint, including
held/released output. Eleven acceptance tests pass. Initial arbitrary-grant
harness error and real17-step diagnostic are retained, not accepted as chip
failure. Added the proof and independent reviewer to our formal workflow.
Both aggregate I2C compiler flags remain false. Wire-component receipt refresh
has completed first address, first command and read command; ACK release and
its descendants are still running.

Recovered the older branch's P27 STUFF_N15 defect: current RTL passes7/14 but
fails15 for both orders. Fresh isolated !f6 candidate passes78 full pin tests on
each simulator and unbounded pending-decision safety/two covers/two controls.
Saved the exact patch, sources and receipts; qualified src is unchanged for
this second bug. It requires separate adoption/qualification, not a freeze
claim from RX-only GDS.

Twelve current-source fractional CLK extension/backpressure cases pass across
both simulators and FULL variants. Added them to cloud functional CI without
changing historical counters. Separated helper CI from the unchanged strict
physical audit, with immutable positive qualification fixtures pinned to
8d2a95c3. All706 maintained helper tests pass; official workflow hashes,
generated files, docs links and diff checks pass. No exit boxes ticked.
Next: finish affected wire-proof refresh; inspect cloud results; qualify RX
before the separate BITSYNC fix, then close remaining I2C/matrix/toggle gaps.


### December 10 publication checkpoint — complete cold-source refresh

Completed current-RX first-address, first-command, first-read-command,
ACK-release, first-read-byte and four-unit pad-owner safety/covers/all semantic
controls. Independent read-byte/owner reviews pass. Reran and decoded the actual
native-L1 finite cold-read wire witness: seven one-clock SRAM returns,
pointer1/cacheFF/M_WAIT/PC304. Saved source-bound current receipts and
phase4_i2c_rx_fix_refresh.json; none claims later transactions or whole L5b.

Downloaded formal-phase4 from cloud48714772513 and checked actual source,
log/status and waveform hashes. Its passing component job revalidates scoped
SPI sample/one-word/two-word/repeated-byte properties, conditional default UART
RX acceptance and reaction/isolation under D-199/D-200 on physical source62bd4bf4.
Fresh compiler reports match all three SPI program variants. Overall formal
CI is red: all six failed cold-job logs reject stale prerequisite receipts;
the repaired receipts are now ready for publication. A local wire-RX rerun
hit the existing180s runtime limit and is excluded; the matching cloud proof
is used directly, preserving old local output and all theorem/timing gates.

The compiler audit now requires the actual native first-cache-advance component
and independently reviewed endpoints while retaining both aggregate composition
flags false. --component-root reviews source-bound cloud prerequisites without
overwriting local artifacts. All715 maintained helper tests pass. Clock CI now
retains native Verilator raw counters; no historical coverage denominator or
classification changed. Current BITSYNC maximum-run failures were independently
reproduced on Verilator too: four passes/two STUFF_N15 failures per simulator;
its isolated fix remains staged, not adopted. Official workflows and physical
configuration remain fixed. Phase summary/readiness/claims/checklist notes now
state the RX candidate, separate BITSYNC blocker and final-source100M requirement.

No additional exit boxes ticked. Next: inspect fresh candidate CI and cloud
GDS48714772345, then its exact extracted audit/netlist replays if GDS succeeds;
qualify the separate BITSYNC fix before final-source100M/coverage and freeze.
No local proof, simulation or watcher remains active at this checkpoint.


### December 10 — advance I2C while cloud physical qualification runs

Confirmed GDS48714772345 remains in progress and formal48719398852 is queued.
Prepared a focused actual-L1-to-wire PDR investigation, independent of GDS.
It preserves the original native graph and all prior assertions, adding an
actual pointer/cache/return-at-first-wire-completion obligation. Uses the exact
compiled read-only SRAM and native owner path; proc-norom and ABC PDR replace
the earlier induction backend without changing hardware or protocol premises.
The safety-only result remains explicitly unaccepted until covers/controls and
independent review are complete. A failure/ERROR/timeout is retained as such.

Added a separate cloud workflow with pinned OSS CAD Suite2026-06-29 and a
30-minute solver resource budget (unbounded property, not a clock bound).
No local solver/physical job launched. All716 maintained helper tests pass;
after adding the endpoint assertion the targeted preparation test still passes
and verifies original graph/oracle preservation. Documentation and workflow
syntax checks pass. No gate ticked. Next: inspect the cloud integration result,
then add its full acceptance package or diagnose the actual failure before
proceeding to later I2C transactions/recovery and compiler reconciliation.


### December 10 — native I2C queued ACK and NACK followup

User asked to continue I2C actively while GDS runs. Rechecked cloud: GDS48714772345
is still in Build GDS; wire/native-L1 PDR research48720827534 is in its solver
step. Prepared a separate actual compiled L1 component for CTRL/read/queued ACK,
second reply/cache advance and NACK return. It holds pending ACK/NACK until
native consumption, permits output backpressure, checks fourteen ordered SRAM
accesses and final pointer2/cacheFF/M_IDLE/PC304, and requires an actual busy-time
queued ACK in both completion covers. Uses original cold/read-only one-clock
SRAM/four-clock grant premises; no wire delivery or recovery claim.

Added a preparation test guarding native instantiation, pending-token behavior,
the two request sequences, busy-queue covers and unbounded proof mode. Native
Yosys frontend/check reports zero problems. No local solver/physical run was
started. A dedicated cloud workflow will run PDR safety, completion covers and
two real bad-return/increment fault controls; independent review remains pending.
No phase gate ticked. Next: inspect both cloud I2C attempts and actual diagnostics,
complete their cover/control/independent-review packages, then extend later
transactions/writes/recovery and compiler reconciliation.

All717 maintained helper tests pass in8.10s; diff checks pass. Physical inputs
and protected workflow jobs remain unchanged.


### December 10 — queued-read proof passes; native service deadline next

Cloud48722024561 at7fb58155 passes native compiled-L1 queued ACK/second reply/
NACK safety59.243s, covers141.887s and real bad-return/increment FAIL/VCD
7.131/67.921s. Downloaded raw artifact without replacing local evidence;
independent review validates two actual FF responses, fourteen ordered one-clock
SRAM returns, busy-time queued ACK and final pointer2/cacheFF/M_IDLE/PC304.
Fifteen reviewer tests pass, including used-bit unknown handling, consumed-head
progression, corrupt returns and unfinished endpoints. Saved raw receipt and
separate accepted component review; raw pending-review metadata is preserved.
No actual wire delivery, writes/recovery or whole-L5b acceptance is inferred.

Prepared the next independent timing obligation: actual return within40 observed
clocks after each accepted read token. Existing native graph/assertions remain;
a saturating timer cannot wrap, and a new request cannot erase unfinished work.
Both covers require two returns; too-short-bound and starved-grant controls must
produce real failures. Finite covers show31/32 clocks but are not a worst-case
proof. Dedicated cloud job prepared; no local solver/physical run launched.
All733 maintained helper tests pass in7.83s. GDS and the first full wire/native-L1
PDR attempt remain running at last check. No gate ticked. Next: inspect those
results, independently review the service deadline, then connect the actual
wire/fabric timing and proceed to writes/recovery/compiler composition.


## 2026-12-11: I2C integration split and artifact-retention repair

Inspected full wire/native-L1 PDR48720827534: actual1800.032s TIMEOUT, no accepted
aggregate proof or counterexample. Downloaded preserved inputs/logs and checked
all current source and timeout-log hashes; saved compact unaccepted receipt.
The separate reviewed queued-read component remains accepted; no hardware bug
is inferred from timeout.

Prepared a smaller actual wire/fabric premise proof: exact CTRL3009/read direction
delivery, no later memory input before first-byte completion, actual monotone
release, and48-clock direction-to-wire-end observer window. Original graph and
all assertions/assumptions retained; new predicates are assertions. Cold-L1
reduction stays explicit. A finite prior cover shows81 clocks and no extra input,
but its unused memory-head bits were optimized away and not taken as payload
witness. New covers keep those values through explicit observer goals. Native
frontend/check has zero problems; preparation test passes. No window acceptance
or matching-number composition claim is made.

Deadline job48724479693's solver steps passed, but its upload path named the prior
runner's folder and no artifact exists. Caught the actual upload warning; this
result is unaccepted. Fixed deadline and pre-publication wire-window paths and
made missing files an error. AST-to-workflow output-path regression failed on
both wrong paths and passes after correction. A deadline rerun is necessary to
recover genuine evidence, not a speculative duplicate campaign. Physical inputs
and protected workflow jobs remain unchanged. No phase gate ticked. Next:
inspect corrected deadline/window cloud results and independent traces, discharge
composition premises, then continue later wire/memory/recovery obligations.

All738 maintained helper tests pass; the new upload regression first failed
on both incorrect paths and passes after repair. No raw deadline proof is
accepted from the artifact-less run.


## 2026-12-11: native service bound accepted; physical failure diagnosed

Downloaded corrected deadline48726954985 raw artifacts. Independent reviewer
checks native requests/returns, the full queued-read witness, exact40-clock
bound, both completion alternatives and real too-short/starved-grant failures.
Cover latencies30/32 are observations; unbounded PDR proves the stated bound.
Added four reviewer tests, including delayed-return rejection, and compact
source-bound receipts. All742 helper tests pass. The earlier missing-artifact
run stays unaccepted; no whole-wire composition claim or phase box ticked.

Downloaded official RX-only GDS48714772345. Two failing setup paths launch
at U0 OD config and end at fabric last_seq; worst−0.398676658526ns. Reported
route/KLayout/LVS/antenna/power-grid counts are zero under unchanged policy,
which does not qualify setup. Preserved raw evidence and compact mapped-path
receipt without changing the strict physical manifest or official workflows.

Inspected wire-window48726955009 ERROR: induction starts from inconsistent
observer history (memory_stage1/delivered0), not a reset-reachable bug witness;
converter error also preserved. Next: prove history/progress invariants and
rerun in cloud; adopt independently reproduced BITSYNC flag correction on a
separate branch for fresh qualification while root I2C work continues.
Formal/functional/unit/lint/docs/test at318219b6 pass; repo-audit still rejects
unqualified RX. Phase4 remains3/9; no raw logs committed.


### Wire-window induction continuation

Preserved an unaccepted source/log/induction-trace receipt for48726955009.
The revised harness asserts observer agreement with the existing memory_stage
and a phase/index/age lower bound on elapsed service clocks. Original wire
and cold-memory graph/oracles remain text-identical; no assumption added.
Restored the parent's32-step induction depth to avoid the prior costly64-step
base search. Preparation/source-preservation test passes; safety still requires
unbounded induction PASS plus covers/real controls and independent review.
No timeout/error is treated as hardware failure or proof acceptance.


### Continued independent work while cloud qualification runs

Published revised wire window78febbf5: cloud48824481316 started. Combined
RX/BITSYNC branch7c75db9e launches unchanged official GDS48824673378 and own
formal CI. Fresh adopted-source full78/lean72 pass both simulators; no local
physical run or duplicate GDS. Separate worktrees preserve root I2C bindings.

Prepared native L1 write-byte/page-wrap research: cold CTRL/write direction,
arbitrary8-bit pointer/payload, queued write during pointer refresh, sixteen
exact SRAM accesses with one write and cached next pointer within8-byte page.
Native lane/config images retained; one-write SRAM shadow restriction is
asserted on actual address/data/count. Covers require actual queued completion
for wrap/nonwrap; store-offset/page-mask controls are firmware mutations.
Preparation and Yosys frontend report zero problems. No solver/whole-L5b
acceptance inferred. Added graph-preservation/shadow-restriction and artifact
path checks. Next: cloud proof, independent witness decoding, and inspect
wire-window/GDS results before any new hardware step. No gate ticked.


### Write witness review prepared before solver execution

Cancelled still-queued write run48825609231 before execution to strengthen
cover predicates: stored payload, actual register/cache state and routine
return must survive cover optimization. Safety assertions are unchanged.
Prepared independent SRAM address/data/one-clock-return and native-take/queue
reviewer with nine passing positive/negative tests, including page wrap at255,
wrong write data, extra write, corrupt read return, fake queue and endpoint.
No write result accepted. This avoids accepting optimized-away witness fields
or repeating a completed solver campaign for missing review evidence.


## 2026-12-11: wire/fabric service-window component accepted

Cloud48824481316 at78febbf5 passes unbounded induction39.625s, cover53.752s,
and actual erase_window/self-publication FAIL/VCD220.655/161.314s. Downloaded
all raw evidence and independently checked source/log/snapshot/config/status
hashes, actual CTRL3009/DATA1 native takes, no subsequent input, release
monotonicity, timer consistency and81 actual direction-to-done clocks. Existing
wire/owner decoders verify addressA1/ACK/FF and native four-unit mux feedback.
Eight reviewer tests cover short window/fake timer, wrong input, extra available
input, invalid release/unknown and legitimate sequence-change release reset.
Raw pending-review field remains unchanged; separate acceptance is saved.

The48-clock observer theorem and separate40-clock native return theorem still
need checked native-L1 interface refinement; no matching-number composition
claim. Whole I2C, controller/warm/write/recovery/compiler and coverage remain
open. Both aggregate flags false; no exit box ticked. Combined-fix GDS remains
running, channels formal passes; cold BS jobs fail stale-source receipt checks
(actual log identifies src/trw_pin_bs.v). No physical gate weakened.


### Checkpoint validation and adopted BITSYNC evidence

All761 helper tests pass in7.25s; diff checks pass. Downloaded formal48824673504
channels artifact. Adopted BS source matches native instrumented functional
text exactly; all source/config/status/log/witness hashes check. PDR1.167s,
both covers11.994s, original_due/bad_word_reset real FAIL/VCD7.982/7.779s.
Saved explicit combined-branch source receipt; root BS RTL remains RX-only.
GDS48824673378 and native-write48826202694 are still in cloud at this checkpoint.
No local solver/simulator/physical process remains. All changes are scoped;
existing unexplained tt is preserved. Next: actual native-L1 interface refinement,
write/GDS result review, then genuine affected-source proof/coverage refresh.


## 2026-12-11: connect the native memory lane to the wire boundary

Continued both active cloud tracks; GDS48824673378 and write48826202694 remain
running at check. Prepared focused refinement instead of repeating the full
native-wire PDR timeout. Actual compiled L1/one-clock read-only SRAM retains
all existing first-advance assertions. The comparison boundary is extracted
from the actual accepted owner/wire generator; later abstract responses choose
zero, an allowed behavior. Same supplied CTRL/read gaps and native release:
assert matching take/load/valid/sequence and active O0 payload forever, plus
actual first-cache routine return within40 clocks. No equality assumed.

Both covers now require actual cache/register/return endpoint and observed
routine completion, with held/released alternatives. Wrong-boundary-word and
blocked-boundary-take controls must produce FAIL/VCD. Two graph/extraction
checks and upload-path regression pass; preparation/Yosys reports zero problems.
No native RTL/config/official job change, no theorem accepted or gate ticked.
Next: cloud refinement and write review, inspect GDS result and only then act
on measured physical failures without cancelling its current hardware run.


## 2026-12-11: native boundary refinement accepted; finish cut premises next

Cloud48828449246 at3533ecb5 passes PDR18.170s, covers9.642s and real wrong-word/
blocked-take FAIL/VCD4.779/4.427s. Downloaded full inputs/logs/witnesses and
independently checked hashes, two actual input takes, two-clock first response,
seven one-clock SRAM returns and pointer1/cacheFF/M_WAIT/PC304. Both native
returns take31 clocks; held/released alternatives are checked at actual cover
after the first completed return. Eight reviewer tests pass, including timing,
late return, SRAM corruption, fake completion and release-at-cover distinction.
Boundary-only unused cover wires are not used as invented waveform evidence.
Raw pending-review metadata stays intact; separate acceptance receipt saved.

Prepared next cold-interface cut checks: arbitrary heads on unavailable native
ports, actual time/grant phase equality, absent real L1.I0 input and >=2-clock
CTRL/read spacing. Existing native/wire oracles remain; new premises are
assertions, including START-history relations for induction. Both positive
covers and wrong-word/erased-gap real controls required. Native frontend zero
problems; all775 helper tests pass. No whole-L5b/composed compiler flag claimed.

Preserved active write48826202694 and GDS48824673378. Cancelled five more
superseded generic CI copies on unchanged hardware/workflows, freeing runners
for focused research. No current dedicated proof/GDS was cancelled. Inspected
earlier actual OD-to-fabric path; prepared only an unadopted owner-mux OR
candidate. Local combinational SAT proves all NU4 owner/selector/level/OE cases,
including invalid/unattached/A-N collisions; lost-A-priority control has actual
FAIL/VCD. Production RTL/config untouched, no timing gain measured. Candidate
is a fallback only after current GDS result, not justification for another run.
Phase4 remains3/9. Next: review cold-cut/write cloud results and measured GDS,
then connect the checked interface contracts before any stronger program claim.


### Native-write positive proof succeeds; finish one fault-control search

Inspected failed cloud48826202694 raw logs: safety117.961s and both covers198.179s
PASS, bad_store_offset actual FAIL/VCD124.289s, bad_page_mask TIMEOUT900.032s.
Independent native cover decoder verifies byte5A atpointer6 ->7 and byteA5 at7
->0, one real SRAM write and busy-time queued service. No chip counterexample
or complete write acceptance inferred. Saved precise partial/unaccepted receipt.

Restricted only the page-mask negative search to legal pointer6/byteA5/publish1,
which exposes mask6 vs correct7. Unbounded symbolic safety and positive covers
are unchanged. Download/recover workflow uses old raw artifact48826202694 and
strict checkpoint verification. Independently regenerated current configs/inputs
and successfully recovered exact safety, covers and store-offset control;
no blind rerun or old-source relabel. New fixture regression passes. Broader
cold-interface48830431663 also passes cloud and is being independently reviewed;
GDS48824673378 remains running with its source/config unchanged.


## 2026-12-11: cold first-byte composition and native write accepted

Reviewed cold-cut48830431663 atb27916a0: native PDR22.530s, wire induction41.673s,
native covers12.293s, wire cover55.496s; real wrong-word/erased-gap FAIL/VCD
6.181/12.595s. Checked all raw snapshots/logs/statuses and decoded actual native
inputs/two-clock first response/seven SRAM returns/31-clock return, both release
alternatives, and raw address/ACK/FF byte/owner routing. Wire cover has103
CTRL-to-direction and81 direction-to-end clocks. These examples do not replace
unbounded safety. Regenerated actual native-L1 context only for cut mapping:
24 functional ports, native RTL/config/host initialization,512-word literal SRAM,
one-clock returns, proved grant phase, unavailable-head qualification and exact
admissible wire boundary match. Eight mapping/corruption tests pass; all784
helpers pass. Conditional compositional first-byte result accepted; not a
monolithic full-design or complete I2C/L5b claim. No aggregate flag or gate ticked.

Resumed write48831390997 at85d246f3 passes: old completed stages recovered only
with exact regenerated input/config/log/status checks, new page-mask firmware
control actual FAIL/VCD9.487s. Unbounded symbolic safety/covers unchanged.
Independent decoder verifies both actual write/page-wrap/cache/return witnesses;
full package accepted under supplied-token/one-clock/four-clock/one-write-shadow
premises. Old failed-run timeout remains separately preserved. This does not
compose wire writes/STOP/recovery. GDS48824673378 is still active, unchanged.
Next: actual controller ACK/NACK delivery after first read byte, connect queued/
later native responses and write paths, then affected final-source/coverage refresh.


### Continue through actual controller ACK/NACK delivery

Prepared controller-response suffix on native RX/TX/compiled L0/fabric/guard/
owner context. Live hardware and external clocks continue beyond the original
first-byte endpoint while all old assertions keep that endpoint scope. SDA may
now take the controller bit during the low tail; target release/bus agreement
and all eight FF sample assertions remain. This generalizes a stimulus-only
SDA=1 restriction to legal I2C ACK setup, not a weakened data/output oracle or
spec/RTL change. Source test checks preservation of every original assertion
with that single documented bus-input generalization.

New safety asks actual native RX publication -> L0 consumption -> memory-I1
payload delivery for both controller values, within20 clocks after raw sample.
Covers retain captured real payload, earlier address/ACK/data witness and both
controller choices. Wrong forwarded bit and blocked memory take must yield
actual FAIL/VCD. Native memory response after delivery remains outside scope.
Preparation/Yosys frontend reports zero problems; all787 helper tests pass.
Next: inspect cloud safety/cover/control logs before acceptance, independently
decode controller wires/delivery, connect native queued-read consumer readiness,
and continue later response/warm/write/recovery obligations. GDS source remains
untouched. No Phase4 gate ticked; accepted cold composition/write checkpoints
are committed, with no claims beyond their named premises.


### Controller wire reviewer ready; both cloud tracks remain active

Prepared independent controller decoder with11 passing tests: both ACK/NACK
including legitimate low-tail SDA0, bad delivered/native RX payload, missing
native take, target contention, fake endpoint, pipeline order, excessive latency,
corrupt FF sample and early address-ACK release. The reader checks raw eighteen
wire samples, START/SCL/address-ACK/data hold, native RX -> L0 -> memory tokens
and actual latency; it does not rewrite tail samples to fit the older decoder's
SDA=1 fixture. Both native mux ownership and raw proof snapshots/logs are checked
when a completed proof package exists. No controller acceptance yet.

All798 helpers pass in7.21s and diff checks pass. Active cloud controller run
48834323721 and official GDS48824673378 remain in progress at last check.
Both accepted cold-composition and write reports/receipts are now published in
the same verification branch; no Phase4 gate newly complete, no protected job,
RTL/config/signoff change. Next: inspect controller solver/covers/controls,
connect native wait/readiness and queued response, then later/warm/write/recovery
and final-source coverage/CI qualification. Preserve active GDS; only after its
result decide whether the formally equivalent, unadopted timing fallback is needed.


## 2026-12-11: controller timeout diagnosed; stage the strengthened proof

Actual cloud48834323721 at5f6b9f0e timed out in ABC PDR1800.032s. No aggregate
proof or reset-reachable counterexample accepted; covers and controls had not
run. Downloaded raw artifacts, checked source hashes against that revision and
saved exact source/config/log/timeout receipt. Did not repeat unchanged PDR or
infer a hardware defect from partial-output progress.

Added asserted suffix invariants relating actual RX frame/producer/history,
L0 state/action/pipeline/outputs, fabric consumers/releases, guard state and
controller timing milestones. Read-only sync/pin history ports are reversible;
all original functional text and prior assertions retained. No new assumptions.
Source/extraction tests and Yosys frontend pass. Updated separate research
workflow to independent witness,250-clock fixed-schedule diagnostic, unbounded
induction and fault-control jobs, retaining artifacts even if another fails.
Fail-closed assembly requires exact stage source/config/snapshot matches and
completed unbounded induction; BMC/cover/timeout alone cannot count as safety.
All799 helpers pass in9.21s; no RTL/config/official workflow/signoff change.

Physical GDS48824673378 still builds unchanged7c75db9e at last check; closure
is not established. Earlier RX-only setup failure remains historical evidence,
not a reason to cancel the current run or adopt a timing fallback prematurely.
No Phase4 gate ticked. Next: inspect each new stage's actual traces/logs, fix
any reachable issue or missing induction invariant, independently decode the
controller path and connect native queued-read readiness; inspect final GDS
setup/hold/DRC/LVS/precheck/gate-replay before qualification.


### Controller witnesses decoded; native wait/readiness prepared in parallel

Downloaded completed witness/diagnostic artifacts from48846256656 at08989692.
Verified matching source manifests, raw logs/config/status/snapshot/witness
hashes, both wire/owner contexts and actual RX -> L0 -> memory packets. Covers
PASS76.636s; ACK0/NACK1 each deliver in5 clocks after sampling, retaining
addressA1/ACK/FF and true low-tail controller setup. Bounded fixed-schedule
250-clock diagnostic PASS134.906s. Neither substitutes for pending unbounded
induction or real controls; provisional receipt explicitly leaves acceptance
false. No reset-reachable failure or hardware defect inferred from the old
PDR resource timeout.

Prepared independent native read-return persistence/free-output ACK admission
proof on actual compiled L1, arbitrary publication gaps/unavailable heads and
monotone release. All prior queued-read assertions/covers remain; extra covers
require actual idle-ready wait then late ACK for both final release choices.
Corrupt-return and blocked-ready-take controls must produce real failures.
Initial cover placement syntax issue was caught and fixed before publication;
Yosys frontend now reports zero problems,801 helpers pass in8.56s. This remains
unaccepted pending cloud proof/controls/review, not a wire-composition shortcut.

GDS48824673378 still has no final artifacts/conclusion at last API check. Kept
its source/config untouched and did not launch a duplicate or adopt a timing
fallback. No exit gate ticked. Next: inspect induction/control stages and native
readiness, then connect controller delivery to subsequent response timing at
the declared protocol rates; review official physical results when available.


### Induction context defect isolated and corrected before the next run

Inspected48846256656 actual failed induction VCD: starts nonmatching address1
with done1/RUN1, phase12/age52 and lane_state12, then reaches native L7 load-full
failure. The driver only initializes/transitions0..10; this is an invented
induction history, not a reset-reachable chip bug. Converter also reports wrong
sort; no ERROR treated as accepted counterexample. Controls finished before
cancellation could act: wrong-forwarded-bit search TIMEOUT900.032s; second not
started. Preserved both logs/source/trace/timeout hashes and BUGS entry.

Restored the parent halt for completed non-read branches while keeping matching
reads live through the controller suffix. Added global phase/age assertion and
parent-proved idle guard-state bounds. Original data/output oracles and20-clock
requirement remain; no assumption added. Fault sources alone fix matching A1
to avoid irrelevant address exploration. Frontend and801 helpers pass. New
context requires genuine fresh stages; prior finite PASS remains named to its
old source, no unbounded acceptance or phase box ticked. GDS unchanged/running.


### Combined-fix official green; native readiness accepted; controller history strengthened

Verified official48824673378 at7c75db9e completed SUCCESS in all four jobs.
Bound36 physical inputs,25 artifact source files, submission identity and
extracted hashes to the exact clean BS candidate worktree. GDS8270s, final
instance AREA1198260um² including filler, fast hold+0.129576353315ns; all required
reported violation counts zero under unchanged policy. Generic setupWS0 is not
functional reserve. Launched cloud read-only timing48864969178, exact-netlist
22-protocol48864973874 and28-showcase48864979614 checks after publishing project
venv fixes in our separate replay workflows. No official job/config change or
new hardening. Strict qualification manifest remains unchanged pending checks.

Independently accepted native readiness48847991491 at12264211: PDR43.753s,
four covers130.399s, actual corrupt-return FAIL5.830s and blocked-ready-take
FAIL143.000s. Decoded14 ordered SRAM reads/four takes/two FF replies/returned
state and actual busy versus idle-ready cases. Source-bound cover sampling
handles the clock-only footer without inventing observations. Added13 reviewer
tests; full814-helper suite PASS13.09s; diff check passes. Component scope only.

Controller48849839635 passes finite witness/diagnostic and actual fault controls,
but induction ERROR exposes unconstrained pre-suffix observer history, not a
reset-reachable chip failure. Added assertions for untouched pre-entry observers
and read-only suffix phases; no assumptions or RTL change. Published e319b28a;
corrected push-triggered four-stage48864925142 runs. Cancelled redundant queued
manual48864984777. No aggregate theorem or compiler flag accepted.

No exit boxes ticked (3/9). Next: inspect cloud timing/replays and controller
induction; qualify exact combined source only on complete evidence; refresh
100M/coverage on final fixed hardware and continue later I2C composition.


### Extracted functional timing accepted; controller memory history isolated

Cloud read-only audit48864969178 passes on exact official7c75db9e. Reparsed all
three source-bound reports and checked their hashes, official source/run and
unchanged extracted input hashes: slow functional setup+1.104056ns, typ7.908010ns,
fast11.621892ns; unchanged corner gates pass. Committed compact timing receipt;
no physical/config/gate change. Exact-netlist replays still running. Started
required final combined-source100M refresh48866091242; old receipt retains scope.

Controller48864925142 passes witnesses/diagnostic/actual controls, induction
ERROR162s. Actual trace invents first_cache_consumed1 but first_reply_published0,
memory_stage0 and invalid producer for the entire read phase. Earlier ACK
checker had stopped asserting this boundary history. Added globally asserted
first-reply producer/consumer persistence; no assumptions/RTL/oracle changes.
Prepare-only and814 helpers pass14.30s, diff check passes. Publisheded77d8c7;
fresh four-stage48866140231 active. Preserved failed source-bound trace receipt.

Inspected BS-source formal48824673504 logs: cold jobs correctly reject stale
first-address BS source hash; main phase4 stops at a180s guard-prefix solver
timeout. These are not passing proofs or demonstrated hardware failures. Fresh
combined-source prerequisite chain remains required; do not edit old digests.
Reusing completed functional48824673413 artifacts rather than rerunning it.
No new exit box ticked. Next: finish exact-netlist qualification and fresh proof
history, then continue actual later I2C service/composition and coverage closure.


Reused all60 passing combined-source functional artifacts48824673413; independently
checked120 JSON reports and4326 source hashes against7c75db9e, retaining raw
counter hashes. This is inventory/source validation, not full toggle or matrix
closure. Independently decoded48864925142 ACK0/NACK1 covers (actual delivery5
clocks), verified both actual fault logs/status/config/VCD receipts; induction
remains unaccepted. Cancelled superseded automatic formal/unit/functional runs
48865497608/48864924908/48864925060/48864924950/48865497742 to free cloud slots;
latest-revision checks, manual exact-netlist runs, corrected controller proof
and final-hardware100M campaign remain. No local heavy job running.


### Fresh fixed-source coverage launched; controller unused flag history guarded

Prepared and published separate cloud-only coverage collector/workflow. It binds
exact candidate7c75db9e, snapshots tracked inputs, runs unchanged55-case chip and
five component inventories (60/60/7/9/1), requires exact passing XML/no skips,
retains raw counters and uses the candidate's existing line/branch collector.
No old baseline counters are overwritten or renamed. Workflow dispatch initially
404 because not registered on main; branch push path trigger schedules it.
First48867733716 failed before simulation: command-line EXTRA_ARGS overrode
Makefile --timing. Corrected to environment assignment, verified actual expanded
flags --coverage --timing -Wno-fatal. Fresh48868361169 queued atca2b489a. No
coverage accepted from failed startup; BUGS records root cause and check.

Controller48866140231 basecase passes but induction ERROR109s shows unused f2
pending bit4 persisting through read phase. Compiled L0 never writes f2; added
asserted reset-cleared zero and a compiled-image check rejecting any f2 writer.
No assumptions/oracles/RTL changes. Prepare-only and814 helpers pass13.32s;
new four-stage48867733247 atdfb0bf2c runs. Failed source-bound trace retained.
Cancelled ten more superseded automatic checks; dedicated campaigns preserved.

Explained final qualification as matching exact source/netlist/timing/replay/
model/proof/coverage evidence, then required CI/Basys3 and official GDS on the
selected freeze revision. Updated phase summary/checklist note without ticking
any boxes. Physical build/timing accepted; wider replays progressing,100M refresh
queued. Phase4 remains3/9. Next: inspect fresh induction and coverage startup,
finish exact-netlist acceptance, then actual later I2C composition/coverage gaps.


### Final qualification explained; current controller/read-address history corrected

Continued actual cloud work after explaining qualification as consistent exact
source/netlist/model/proof/coverage evidence, followed by required freeze CI,
Basys3, unchanged official GDS and release/viewer. Physical design/timing remain
passing, with no new hardware changes indicated. Corrected coverage48868361169
now running;100M refresh queued. Protocol debug/serial/pulse and showcase memory/
captures/metamorphic/peer shards pass; final frames/personality remain running.
No aggregate acceptance inferred from individual shards.

Inspected48867733247 actual failed induction VCD: nonmatching address1 starts
with done1/read phase8/first reply/cache flags. The parent read-phase invariant
was scoped to running before done, allowing invented halted contexts. Added
asserted publication->matching-read and global phase>=7->read/ACK-finished.
No assumption, RTL, physical setting or original oracle change. Prepare-only,
814 helpers13.55s and diff check pass. Retained source-bound ERROR143s trace.
Whole controller theorem and later L5b composition remain open. No phase gate
ticked. Next: inspect fresh unbounded stages and coverage, accept complete
netlist suites only after aggregate identity checks, then refresh qualification.


### Native first-NACK obligation launched;22 exact-netlist protocols accepted

Published a7f1e719 native first-byte NACK harness and own cloud workflow; run
48869622598 queued. Uses actual compiled cold L1, initial read-only SRAM,
one-clock returns/four-clock grants, arbitrary publication gaps/unavailable
heads and monotone release. Seven reads/one FF reply, immediate ready NACK
independent of output release, idle return/no extra memory or reply are asserted.
Four covers require busy-queued/late-idle arrivals and held/released output;
corrupt-return and blocked-ready-take controls must give actual failures.
Prepare-only, Yosys elaboration and workflow shell/YAML pass. No local solver or
acceptance claim; independent witness review still required after cloud success.
Controller48869010860 remains queued. Whole I2C/L5b/compiler flags still open.

Protocol replay48864973874 now SUCCESS22/22 on official7c75db9e. Downloaded all
four raw XML/receipt shards, independently reaggregated exact testcase inventory,
no selected skips/failures, identical four-model/TT Icarus13/sigrok-required
identity, same official source/netlist. Aggregate equals cloud byte-content data;
compact receipt/review committed. Showcase48864979614 still runs personalities;
other four shards pass. Full physical qualification remains pending that suite.
No local matching PDK assumed or fabricated (old local path absent).

Fixed gate preflight CLI's stale hard-coded historical filenames. It now loads
manifest-selected official/showcase receipts only after full strict qualification
validation. Actual accepted8d2a95c3 reference selects48423713607/48448054962;
current RX worktree correctly rejects changed hardware. Two new rejection/
selection tests;816 helpers PASS13.50s, diff check passes. No manifest/signoff
change or exit box ticked. Next: inspect queued I2C stages, current coverage/
100M campaigns and final showcase aggregate, then bind qualification on the
combined-source checkout and continue later wire/native-memory composition.


### Combined-source physical qualification published; NACK observation refresh prepared

Showcase48864979614 passes28/28. Independently reaggregated raw XML/receipts,
compared cloud summary, official source/netlist/four-model/decoder identity and
209 candidate software hashes. Copied all four passing physical evidence sets
into matching combined-source worktree, updated its strict manifest only, and
verified full strict validation plus repo_audit. Published combined-source
d14ee188 (hardware remains7c75db9e); historical manifest/signoff policy untouched.
Root RX worktree remains intentionally different/unqualified. Updated gate
preflight also selects new manifest's official/showcase receipts correctly.
No new hardening or Phase4 gate ticked; physical candidate is qualified, freeze
still depends on complete verification/selected-revision CI/Basys3/GDS/release.

Controller48869010860 ERROR135s invents completed controller at phase2 before
ACK. Added asserted static port configuration and done/read endpoint history;
no new assumptions/oracles/RTL change.816 helpers12.32s passed; published020d3f4b,
fresh four-stage48871205442 queued. Preserved failed source-bound trace receipt.

Native first-NACK48869622598 passes PDR18.069s, four covers17.064s and actual
controls5.781s/147.052s. Independent review correctly rejects three missing
cover observations, so no acceptance recorded. Added observation-only keep
attributes and new reviewer with14 meaningful refusal/admission tests. Full830
helpers PASS22.32s. Published4b6ec022; fresh48871812591 queued, unchanged actual
logic/assertions/inputs. Old solver receipt retained explicitly provisional.
Fresh coverage runs; final-source100M refresh queued. Next: review fresh native
NACK traces/controls, resolve controller induction, continue later I2C/native
memory/wire composition and inspect coverage/100M campaign results.


### Two I2C obligations accepted; actual L1/controller and cut-window graphs implemented

Controller48871205442 at020d3f4b now passes unbounded SMT induction27s,
covers70s and real controls101s/105s. Recovered exact matching witness/induction/
control checkpoints with --assemble (config/source/log/status fingerprints;
no new solver), then independently decoded actual address/ACK/FF/controller
wire, RX->L0->memory packets and owner mux. ACK0/NACK1 covers deliver5 clocks;
unbounded requirement remains20. Reduced cold L1 boundary retained, not whole
native-L1 composition. All earlier failed/ERROR receipts preserved.

Native first-NACK48871812591 at4b6ec022 passes PDR16.906s/four covers16.754s/
actual controls4.774s/130.784s. Independently verified retained native observations,
seven SRAM returns/one reply/three takes/idle return and distinct queued/late,
held/released alternatives. Prior missing-observation attempt not relabelled.
Committed accepted solver/review receipts and precise scope reports. No full
L5b/compiler flag or exit gate changed.

Implemented real compiled-L1/SRAM/controller-wire graph; no supplied memory
output/take, preserved original wire/data oracles, actual NACK->idle/ACK->advance
state required. Two tests guard real functional connections/identical native
sources and unchanged assertions; frontend passes. Published7c58fcb4;
four-stage cloud48873578923 queued. New extended controller-window graph also
prepared: asserts CTRL/read spacing, absent intervening inputs,48-clock service
and release on actual controller delivery; preserves all old oracles/no new
assumptions. Frontend/shell and preservation test pass;833 helpers13.01s.
Next publish/run this window graph, review actual-native integration results,
then discharge the readiness cut mapping and advance later wire transactions.
Coverage continues; final-source100M queued; physical qualification already
published on combined branch. Phase4 still3/9; these are substantive subproof
closures, not a whole-program acceptance shortcut.


### Real-L1 witness review, corrected induction histories and capture-fixture setup

Independently decoded actual-native48873578923 two wire/controller covers:
full START/A1/ACK/FF/controller traces, native packet/owner paths, exactly seven
SRAM reads/returns, routine returned before controller, real ACK->M_ADVANCE6
and NACK->M_IDLE0/pointer1/cacheFF/RPC304. Exact historical source Git objects
and raw configs/log/status/snapshots/VCDs checked. Finite-only receipt records
no unbounded acceptance. Added11 refusal/endpoint tests.

Actual-native induction ERROR478s invents write direction with L1 read-routine
state; added asserted matching-address/write-prefix initial M_PTR/no-memory
history. Window ERROR96s loses START-age history after its original prefix
checker ends; added asserted phase>=2 START age31. No assumptions/old oracles/
RTL/physical settings changed. Preserved source-bound ERROR traces. Published
1d26a7b6; fresh native48892549926 and window48892550034 queued/running.

Fresh coverage48868361169 failed52/55: three pinned UART/I2C/SPI capture files
missing before stimulus; all other chip tests pass. Added candidate's existing
verified capture fetch to cloud launcher, without skips or changed expectations.
Fresh48892549945 running; raw failed counters retained, no complete coverage
claim. Full844 helpers PASS12.96s; diff check passes.100M refresh still queued.

Explained that no additional reachable RTL bug requiring physical changes has
been established, without promising all bugs found. Later native queued-read
and page-write components already exist; current work connects their wire
interfaces. After full I2C, still require complete L5b/compiler comparison,
coverage/matrix closure, matching final-source verification, selected-revision
CI/Basys3/GDS, freeze release/tag and Pages/viewer. Phase4 stays3/9. Next inspect
corrected cloud stages, then continue subsequent wire data/write/recovery.

## December 11: combined-fix refresh accepted; legal pre-CALL reservation corrected

Independently reaggregated100M48866091242:20 distinct seeded5M shards, zero
divergences, exact XML/log/receipt/tool/source identity, candidate inputs match.
Accepted fresh coverage48892549945:192/192 exact tests;422 source hashes and24
raw artifact hashes checked; pinned5.049 native filter/LCOV recomputation matches
987/990 lines99.70%. All3 line gaps remain counted/explained. Fresh per-run
toggle inventories retained; no historical directed hits transferred, full
coverage/matrix gate still open. No redundant heavy campaign rerun.

Accepted conditional cold first-byte/controller take across five proof banks;
source/port/ROM/RUN/time/grant mappings and service cut checked by regenerating
CI48928291464. It is not whole-I2C or monolithic native induction acceptance.
Next-command graph now implements real L1 ACK reply through fabric/L0 to U0 TX.
Run48907155515 passes covers/controls but reset diagnostic fails the added
pre-CALL pipeline assertion: actual state6/pipeline0x88 carries a legal prior
address O0 reservation. Corrected assertion to allow only that reservation;
no premise, functional oracle, RTL, firmware or physical setting change.
Native48907155326 induction hits the same overstrong assertion. Actual12 helper
checks pass. Published corrected source/CI/receipt6d2aff17; new native48928291481
and next-command48928291562 running, not accepted yet. Composition CI passes.

Phase4 stays3/9; no new box ticked, freeze/main promotion/tag/release not done.
Qualified BS candidate retains passing physical/timing/netlist results; main
still lacks RX/BITSYNC fixes and research manifest audit intentionally rejects
its stale physical binding. Next inspect corrected proof results, independently
decode later-command witness, extend later wire data/write/recovery, and reconcile
fresh toggles with source-bound directed evidence before freeze selection.

Also independently decoded48907155515 finite next-command cover against exact
historical Git/snapshots/log/config/VCD identities: real controller ACK, seven
SRAM returns, native FF republication sequence1->0, actual L0 I1 FF consumption,
third U0 TX70FF command four clocks after native ACK take. Added11 adversarial
decoder checks. Finite-only acceptance explicitly excludes the failed diagnostic/
induction and second wire byte. Full earlier helper suite861/861; new11/11 pass.

Corrected6d2aff17 native48928291481 and next-command48928291562 now pass reset
diagnostics, covers and controls. Induction still fails on invented persistent
O0 reservation or f0/O1 reservation histories. Read their actual traces and
compiled L1 slots/routine: no flag writers/O1/routine outputs in this prefix.
Added asserted zero f/pending, no O1 reservation and cleared address O0 reservation
after first publication, preserving all assumptions/oracles. Fresh cloud checks
required. Updated composition binding. Full872 helper checks pass8.28s; strict
BS repo-audit and whitespace checks pass; qualified branch9c514c62 published
with accepted100M/coverage receipts and no source/physical delta.

## December12: fresh component coverage closure and complete finite read/STOP integration

Published483f378c directed runner and native consumed-direction history fix.
Fresh48939293933 passes95 existing directed cases on exact7c75db9e/pinned5.049.
Added missing host transaction module and launched only host48940158186,2/2PASS;
other five completed groups retained. Independently checked all candidate input
hashes, exact native counter inventories, source-bound orchestration Git objects,
raw artifact hashes, exact XML cases and emitted source witnesses. Final host,
lane and pad-owner zero-accounting scopes are complete. Fresh unresolved full138,
lean48 and chip1446 remain after checked source rules and unchanged native lean
PDR reuse (raw logs/status/VCD and proof inputs rechecked). No original counters
rewritten, historical directed hits transferred or per-instance wildcard claim.
The broader coverage/matrix exit gate is still open, including1MHz arbitration
and native/qualified SPI maximum-rate reconciliation.

Implemented real second-byte wire/NACK integration, then extended the same graph
through STOP delivery to both native L1 and guard and drained idle. First attempt
48939667381 used an invalid command/ACK-fall schedule; retained unreachable cover
and failed diagnostic, stopped remaining invalid-baseline controls. Corrected
external timing without RTL/firmware changes.450-clock local Icarus debug graph
now passes every assertion,14SRAM reads,FF/FF,ACK/NACK,STOP and both lanes idle.
Cloud48941623281 at8cac8fbd cover PASS. Independent transaction decoder checks
historical Git/config/log/status/snapshot/VCD identities, exact wire bits/events,
real producer sequences and heads/takes, TX commands, fourteen SRAM returns,
STOP multicast and final pointer2/cacheFF/idle state. Eight corrupted evidence
variants are refused. This is finite-only acceptance; no unbounded/L5b gate tick.

Native48940941165 reset diagnostic/covers/controls pass but induction ERROR
starts halted RB0/RPC300, then fails completedRPC304; converter sort error also
retained. Added systematic opcode/fetch-position and completed-routine asserted
history, preserving all premises/oracles. No native RTL or physical config change.
Refreshed five-bank composition context; preceding exact audit48940941206PASS.
Source/decoder publication903161e2 launched fresh checks. Full873 helper tests
pass15.11s before the latest assertion refinement; focused13checks and complete
debug graph also pass. Expensive jobs stay in cloud; only short frontend/debug/
review work runs locally. Superseded general checks and invalid-baseline control
run cancelled, preserving current dedicated proof/coverage evidence.

Phase4 remains3/9; no exit item newly ticked. Required next work is accepted
complete transaction safety, real write/warm/repeated/error-recovery integration,
full compiler reconciliation and remaining dynamic toggle/matrix gaps. Physical
candidate remains qualified; final freeze revision/CI/Basys3/GDS/tag/release/
viewer still required. Main remains8d2a95c3; research and qualified BS branches
are distinct. Preserve unexplainedtt and ignored raw artifacts.

Final local check:873 helper tests PASS12.84s on the latest sources; root docs
links and whitespace pass. Qualified BS full repo-audit PASS including strict
physical inputs, official workflows, source lists, generated files and vendor
packages. Complete finite read witness reaches STOP at observer367 and drained
idle392; native ACK-to-next-command latency4. All8 decoder corruptions refused.

Native48943045199/903161e2 now passes all four stages and is independently
accepted: unbounded SMT induction, both ACK/NACK covers, reset diagnostic and
real corrupt-return/blocked-native-take FAIL/VCD controls. Verified exact
source/stage/config/log/status/snapshot/VCD identities, regenerated current
native graph byte-for-byte, decoded both actual seven-read/L1 endpoints and
checked controls change only their intended native input. This closes the
cold first-controller native integration, not whole I2C/L5b. Exact composition
CI48943045473 also passes. Complete read/STOP48941623281 matching450-clock BMC
passes573.642s and is independently bound to its already-decoded witness;
controls remain separate/pending, unbounded transaction induction unaccepted.
No additional gate tick, new RTL/config change or physical rerun.

Next work must extend complete actual transactions through writes and recovery,
with mutable SRAM behavior and exact native delivery, then establish the general
transaction/compiler contract. Do not spend another session reporting only
first-address lemmas as if they close L5b. Keep current decoded cold read/STOP
as a regression and preserve every named timing/payload/reset premise.

Matching-source whole-read48943045308/903161e2 also passes cover and450-clock
BMC; independently decoded/verified with the same source set as the accepted
native first-controller run. Earlier8cac8fbd control job stopped as superseded;
its source-scoped cover/BMC evidence remains accepted historically. Whole-read
induction starts invented transaction_done1/command_count0 before START,
halting native RUN; basecase passes and converter also errors. Added asserted
terminal/STOP history and kept every earlier oracle/assumption; complete short
debug still passes. Fresh cloud check required. No reset-reachable RTL bug
established. Final873 helper tests pass25.43s before this terminal refinement;
focused generator/debug checks pass afterward. Phase4 remains3/9.

Publication check: all873 helpers PASS14.19s on the terminal-history revision;
root docs links and whitespace pass. Native first-controller acceptance and both
matching-source whole-read witness/BMC reviews execute successfully against raw
cloud artifacts. Qualified BS checkpointa48d2bc0 is already published; no source
or physical changes there. Latest whole-transaction controls remain pending;
new terminal-history proof run will be published with this checkpoint.


### Qualified-branch history preserved during consolidation

## 2026-12-11: adopt confirmed BITSYNC fix on isolated qualification branch

Created fix/bs-flag-current worktree from effdb1c4. Only hardware delta is
!f6 in generic s_due, the previously reproduced P27 STUFF_N15 flag defect.
Adopted RTL exactly matches the isolated tested candidate. Added full-only
flag regression to default pin suite; lean does not count disabled features.
Fresh Icarus/OSS Verilator full78/lean72 all pass (300 function results),
and742 helpers pass. Initial Verilator invocation found system5.020 below
cocotb minimum; reran explicitly with OSS Verilator, preserving system Icarus
first on PATH. Own formal workflow now checks adopted native flag source and
retains its proof/covers/control outputs. No official job/config/SDC changes.

Next: publish branch for official cloud hardening, inspect actual setup and
routing results, and refresh affected whole-source proof/coverage chains.
Primary RX-only worktree continues I2C service-window induction research.
No gate ticked; combined source remains unqualified. Never treat isolated
L1 component proofs as the missing wire/memory composition.


### Combined RX/BITSYNC candidate physically qualified under unchanged policy

Independent review accepts22-protocol48864973874 and28-showcase48864979614
against raw XML/receipts, same official7c75db9e/netlist/four-model/TT Icarus13/
sigrok identity and209 matching showcase software hashes. Together with official
GDS48824673378 all-four success and read-only timing48864969178, updated this
combined-source worktree's strict integrated manifest only. Physical36 inputs
match exactly; setup reserve+1.104056ns/fast hold+0.129576353315ns,8270s GDS,
AREA1198260um² including filler. Historical manifest and signoff settings intact.
Strict verify and repo_audit PASS (sources/workflows/docs/generated/vendor).
No RTL change, new hardening, freeze claim or Phase4 box ticked.

100M/coverage refresh remains queued/running on7c75db9e. I2C controller and
native first-NACK cloud proofs continue on the separate RX research branch;
final combined hardware still needs a refreshed matching wire prerequisite
chain. Next: inspect current proof/campaign results, preserve both worktrees,
and adopt combined-source evidence only with its bound source identities.


### Matching combined-hardware100M refresh independently accepted

48866091242 at7c75db9e completes20 distinct5M-clock seeded workloads,100M
compared clocks/zero divergences. Independently reaggregated every XML/log/
receipt and source/tool identity, compared cloud aggregate and current candidate
input inventory. No source changed; old100M receipt remains historical, new
receipt records actual fixed hardware. Existing lockstep exit item now has its
fixed-candidate refresh; no fourth Phase4 gate ticked. Do not restart unchanged
campaign. Coverage48892549945 continues; I2C composition work stays on the
separate RX research branch. No RTL/physical/config changes or new hardening.

Fresh coverage48892549945 independently reviewed on the exact combined-fix
inputs:192/192 tests,987/990 lines99.70%,422 source/24 raw artifact hashes and
matching pinned5.049 reaggregation. Retained fresh native toggle denominators;
full coverage/matrix gate remains open. No RTL/config/GDS rerun. Phase4 stays3/9.

## December12: revalidate directed fixed-source coverage

Accepted95-case directed48939293933 and superseding host2-case48940158186
against exact candidate source hashes, native IDs, XML/raw/witness hashes and
historical orchestration sources. Rechecked unchanged native lean-TX PDR inputs
and actual logs/status/VCDs; source and reset-state explanations remain distinct
from exercised counters. Host/lane/pad-owner component-zero reviews complete;
full138/lean48/chip1446 directions unresolved. Wider matrix/full coverage gate
open. Phase4 remains3/9; no checklist box newly ticked. Copied reproducible
reviewer and compact receipts, no RTL/firmware/config/physical change. Physical
qualification and100M/line baselines retained. Research full read/STOP witness
belongs to separate RX-only source and is not accepted here. Next close remaining
coverage/matrix and program proofs before final freeze selection.

## December12: review consolidated Phase4 tree

Merged research1553d1f5 and qualifieda48d2bc0 in an isolated checkout. Resolved
six documentation conflicts, preserving both histories and every existing
checklist acceptance. Only RTL difference is the already-qualified !f6 BITSYNC
fix; official workflow jobs and physical configuration match both parents.
The qualified integrated physical manifest and default BS regression/formal
checks are adopted from the qualified parent. No new hardware experiment or
GDS request. Main unchanged. Proof receipts retain source scope; source-bound
refresh remains required after adopting changed BS RTL. Validation pending.

Consolidation validation: strict repo_audit PASS (all36 qualified physical inputs,
official workflow jobs, source lists, docs links, generated files and vendor
packages); all873 helpers PASS13.46s. Source matches the qualified BS parent
exactly; no new GDS is required for this verification/documentation merge.

## December12: consolidate onto qualified work branch and refresh direct proofs

Resolved six documentation conflicts while preserving both histories and3/9
checklist status. Merge d1a631e6 combines1553d1f5 research witha48d2bc0 qualified
hardware. Strict repo_audit and873 helpers pass; hardware, physical config and
official workflow jobs are byte-identical to the qualified BS parent. Publication
will target fix/bs-flag-current, where the push has no SRC/info/macro/GDS-trigger
delta. Main remains unchanged. Old RX branch retained for historical proof inputs.

All four complete-read903161e2 design controls now PASS their required actual
FAIL/VCD checks. Independent reviewer verifies exact mutations, unchanged native
inputs/task settings, matching450-clock baseline, decoded full read/NACK/STOP/
drained idle and eight corrupted-evidence refusals. No unbounded I2C claim.

Enabled fresh direct proof runs on qualified hardware. Only the known qualified
BS source can differ from the historical generator inventory; every other input
must match. Strict physical validator and unchanged EVENT projection proof inputs
are required, then the actual current direct graph is freshly solved. No cold
interface theorem is transferred or receipt hash rewritten. Graph checks reject
supplied L1 reply/take and extra assumptions; all original properties remain.
Seven guard rejection checks plus four generator/native wiring checks pass.
Next inspect fresh qualified-source cloud stages and continue complete write/
recovery transactions on this single work branch, preserving source scope.

Final consolidated checks:880 helpers PASS13.26s with the actual recorded
historical/qualified fixtures; strict repo_audit PASS. Native-controller,
next-command and whole-read qualified-source preparation all pass. An earlier
helper invocation without the required fixture environment had12 historical
staging failures; its raw log is retained, and the correctly configured full
run passes all880 without skips or oracle changes. Publication source diff
against the BS parent has no SRC/info/macro/official-workflow change.

## December12: accept fresh proofs on combined qualified hardware

Read actual public GitHub run/job metadata and failed logs for consolidated
e6bec0ac. Independently accepted native first-controller48948411856: unbounded
induction, both ACK/NACK covers, reset BMC and two actual fault controls.
Regenerated native compiled graph matches every recorded input. Independently
accepted full finite read/STOP48948411944:450-clock BMC, decoded two bytes,
14 actual SRAM returns, STOP multicast/drained idle and four actual design
FAIL/VCD controls. Both source-bound review receipts committed; neither claims
whole I2C/L5b or a newly closed gate. Next-command48948411948 green, independent
acceptance pending.

Whole-read induction remains failed. Preserved trace48945699243 has an invented
observer count14 before controller_done; added assertions tying count to the
actual native request sequence and prefix history. All previous assertions and
assumptions preserved. Pending fresh cloud proof; no RTL/config change.

Formal48948411849 fails six historical conditional-prefix guards on the known
BS-source mismatch; this requires fresh qualification, never a hash bypass.
Functional48948411920 has one infrastructure failure: Microsoft apt repository
403 during Icarus install, before tests; all other matrix jobs succeed.
Main unchanged, Phase4 remains3/9. Primary checkout switch was blocked by an
automatic approval-service usage limit; continued in existing consolidated
/tmp/tripwire-phase4-merge-review checkout. No blocked switch was bypassed.
Next publish asserted history, inspect fresh induction, refresh conditional
proof dependencies and complete write/warm/recovery integration.

Validation after the assertion-only repair: all880 CI helpers PASS9.17s;
strict repo_audit PASS; git diff --check PASS; qualified-source preparation
PASS without a local solver. Requested failed-job-only rerun of functional
48948411920 after inspecting the package-server failure. Approval service
subsequently accepted the new scoped proof commit; the blocked primary
checkout switch remains unexecuted.

## December12: continue actual complete write integration

Added a direct native cold write harness and separate cloud workflow. It extends
actual compiled lanes/fabric/pin units through pointer07/dataA5, native SRAM
store to39, eight-byte page wrap, ACKs and STOP to drained idle. The existing
prefix assertions retain their original endpoint; only the earlier read-only
SRAM oracle changes to the exact single-write contract. No supplied L1 output/
take, added assumptions, RTL changes or physical rerun.

Local fixed-advance Icarus debug reaches every final assertion at clock549 with
zero assertion errors:16 native SRAM accesses, exactly one00A5 write, pointer0,
cacheFF/RPC299, STOP delivered to actual L1 and guard, both lanes idle. Three
separate local design mutations each cause assertion failures. These are debug
checks only; fresh cloud witness/BMC/induction/actual FAIL-VCD controls and
independent evidence decoding remain required. New generator regression checks
native source identity and preservation of earlier assertions/assumption count.
Read reports/PHASE4_I2C_WRITE_TRANSACTION.md. Phase4 remains3/9.

Write checkpoint validation:881 helpers PASS10.56s, strict repo_audit PASS and
git diff --check PASS. Read repair49004810348 witness is PASS; other stages were
still running at the last check. No current whole-read unbounded acceptance.

## December12: independently decode cloud write and accept next-command proof

Accepted qualified-source next-command48948411948 after checking all four
matched stages, actual unbounded induction log, reset BMC, independently decoded
ACK-to-native70FF command, exact regenerated compiled/native graph and both real
fault FAIL/VCD controls. Source-bound acceptance receipt added; this ends at
command admission and does not close whole I2C/L5b.

Complete write witness49005430154 on e7e81178 is independently decoded and
accepted as a finite example: A0/07/A5 and three ACKs,16 actual SRAM operations,
A5 written once to39, page pointer0/cacheFF, STOP to actual L1/guard and drained
idle. Eight corrupted trace variants rejected. Native sources include known
output-only formal observation ports: reviewer regenerates their exact snapshots
and compiled images rather than confusing them with uninstrumented RTL. The
optimized-away RX observer counter is replaced by directly checking the actual
publication sequence, with no change to solver properties. Write BMC/controls
remain pending; no unbounded write acceptance.

Read49004810348 induction fails on a fabricated second_nack_age16 before the
second command; write49005430154 induction fabricates prior commands/accesses
before pointer transmission. Basecases pass; converter errors after induction
failures remain unaccepted. Added asserted untouched prefix/timer/count and
STOP/terminal provenance. No assumptions added or assertions removed. Local
read replay completes402 clocks and write549 with no assertion errors. Fresh
cloud results required. Read witness and450-clock BMC pass; controls pending.
Phase4 stays3/9; RTL/physical configuration unchanged. Historical conditional
prefix source guards and broader coverage/matrix work remain open.

Final checkpoint validation:881 helpers PASS10.67s; strict repo_audit PASS;
git diff --check PASS. All expensive solver reruns remain in cloud CI. No
hardware, physical manifest, timing/signoff policy or official workflow edits.

## December12: close additional component review gaps and fix address scope

Reproduced the exact accepted full/lean directed reviews, raw artifact hashes,
XML inventories, witnesses and unchanged disabled-state proof. New source-bound
addendum explains22 further zero directions: full-pin138->133 and lean48->31.
High subtract bits are proven constant by unsigned width/range; RX tag/Boolean
identities and lean cached-carrier reset/update follow exact checked source
anchors. No new exercised credit, denominator changes or chip wildcard transfer.
Four reviewer guard tests pass, including changed-width refusal and exact
hierarchy/direction/full-vs-lean boundaries. Coverage gate remains open.

Inspected whole-read49006867933 induction trace. My total_reads7 invariant was
incorrectly applied to completed non-read prefixes (addressA0 in the trace).
Corrected its scope to is_read and logged this verification bug in BUGS. Native
A1/A0/A2 traces plus eight terminal clocks pass; restoring the original oracle
on both non-read cases produces seven failures at the intended assertion. Added
that regression to the separate cloud induction workflow with source/log hashes.
No hardware/spec/timing changes and no false proof acceptance.

While the cloud proofs run, probed the existing arbitration model oracle at
PERIOD50/all eight loss positions. All fail, preserving exact source bindings
and ignored tracebacks. This confirms that parameter substitution is insufficient
to close1MHz arbitration; diagnosis and new validated firmware/test evidence are
still required. Existing qualified settings/oracles remain untouched. No new
RTL defect is established. Whole-write49006867903 witness passes; other stages
were pending at the last check. Phase4 remains3/9.

The first whole-write650-clock BMC49005430154 has now PASSed. Independently
accepted its matching source/snapshots/task/log/status hashes and nonvacuous
checks through649 against the already decoded whole-write witness. Updated
that same historical source-bound receipt with bounded_safety; no relabelling
to a later source or whole-I2C claim. Formal controls remain pending.

Validation:885 helper tests PASS10.48s; strict repo_audit PASS; all three native
address-scope replays pass, both old-oracle controls fail only at the intended
assertion; the fresh pin-review addendum reproduces its accepted parents and
reconciles every additional explanation with unchanged raw zero inventories.

## December12: accept complete write controls and try whole-graph PDR

Independently accepted all three49005430154 actual write controls: native write
bus corruption, wrong post-address ACK command and blocked STOP delivery.
Verified exact intended mutations, unchanged native/generated files and task
settings, actual FAIL/VCD/log/status hashes against the matching650-clock PASS
and independently decoded full cold write. Updated the same historical receipt;
no claim of unbounded/generic writes or whole L5b.

The current write induction49006867903 fails after basecase PASS. The newer read
induction49009177155 never reaches a solver: cloud formal runner has no system
Icarus and uses OSS14, which rejects declaration-after-use in instrumented
sources. Corrected own workflow to install distribution Icarus, preserving
project PATH priority; native scope smoke still passes locally on system12.
Logged the environment mismatch. No qualified RTL or solver graph modifications.

Added separate whole-transaction ABC PDR research on both actual read/write
graphs. Only the safety engine changes from SMT to PDR; two regression cases
check every native/compiled/service file and task-option/premise identity.
Both qualified-source preparations pass. Solver jobs are cloud-only,40-minute
budget each inside50-minute jobs, with raw snapshots/logs/status retained and
no timeout/error acceptance. This is an alternate engine for the complete
transaction problem; generic/warm/repeated/recovery/compiler scope remains open.
Phase4 remains3/9. Next inspect actual PDR and refreshed read induction outcomes.

Final checks:887 helpers PASS40.64s; strict repo_audit PASS; both PDR qualified-
source preparations and exact-graph identity tests pass. Reviewed and cancelled
four superseded general CI runs49006867945/49006867908/49005430095/49005430099
from cfc0fcd2/e7e81178 after verifying identical hardware/config/official jobs.
Latest18ecceaa CI and all dedicated proof/coverage/GDS/qualification campaigns
are preserved. This frees queue capacity; no cancelled run is accepted as PASS.

## December12: target remaining dynamic pin gaps during whole-graph proofs

Whole-transaction PDR49010610866 is running on read/write; current read
49010610683 witness PASS and induction is running past the fixed frontend
step. No new unbounded acceptance claimed.

Added three native P4/P-G11 checks. Both bit orders transmit25 fifteen-bit
bursts at period5+1/256 with all-one/zero/mixed data;375 bits cross a full low-
fraction carry and every waveform/take clock is checked. Coincident linked and
manual SAMPLE at22 checks exactly oneDATA1 publication, sticky OVERRUN and
clear. All three pass for FULL0 and FULL1 on system Icarus, zero failures/skips.

New incremental collector/workflow runs only those cases, with exact qualified
7c75db9e candidate and explicitly hashed new test overlay. All36 physical
inputs and tracked before/after inventories are checked. Raw coverage requires
pinned Verilator5.049; no local Verilator or baseline campaign repeated. Previous
owned output is archived, unexplained output refused; three guard tests pass.
Collector was validated on a separate temporary7c75db9e worktree; the preserved
old evidence checkout was not altered. Native counters require independent
comparison before any new hit credit;133 full/31 lean/1446 chip remains.
No hardware, physical policy or official workflow change. Phase4 remains3/9.

Latest read49010610683: both distribution-Icarus installation and legal-address
scope checks PASS;450-clock BMC and witness PASS. Induction fails on the guarded
read-count7 property with addressA1; saved induction state has native RPC304
and total_reads0. The observer lacks the native completed-prefetch provenance
needed for induction. No error/converter result is accepted. Both complete-graph
PDR jobs remain in progress; do not restart them on a speculative graph change.
Native tests/collector validation pass6 cases;890 helpers PASS8.80s and strict
repo_audit PASS. Raw counters still need cloud collection and exact-identity
review. All physical sources/configuration and official workflows unchanged.


Added PHASE4_PROOF_GATE_MAP.md at the user's request: exact UART/SPI/I2C L5b
properties, current scoped/bounded evidence, unbounded/general-state and timing
composition gaps, compiler reconciliation, stale-chain refresh and final source
acceptance. It distinguishes completed reaction/isolation from the open L5b
gate and retains coverage/matrix plus same-head CI/Basys3/GDS/release/viewer.
No board test or optional Hardcaml prerequisite is invented; no gate is ticked.

Primary workspace is now switched to fix/bs-flag-current and fast-forwarded to
the already published71bd43c7 work. The approval service accepted this action;
prior quota failure did not recur. RX history, ignored raw evidence, old evidence
checkout and untracked tt link are preserved. Main unchanged. The active
review worktree's next publication will also be fast-forwarded into primary.

Refreshed the Phase4 checklist's stale December11 candidate note: exact-netlist
replays, fixed-source100M and fresh coverage are accepted qualification evidence
now, not pending. Checklist boxes remain3/9 and link the new proof-gate map.

## December12: accept30 exercised directions and strengthen whole-transaction induction

Independently accepted targeted49013040430 after exact parent/evidence/source/
tool/native-key review:12/12 cases across both simulators and FULL settings,
422 baseline inputs identical, historical overlay and runner Git objects bound,
all artifact/XML/witness hashes checked, exact Verilator5.049. Fifteen newly
exercised directions per component reduce full133->118 and lean31->16. Native
source/proof explanations are not hit credit; no raw counters/denominators or
chip wildcard/per-instance coverage are rewritten. Chip1446/matrix still open.

Accepted refreshed complete-read bounded package49010610683: actual wire/native
memory/STOP/drained-idle decoder,450-clock BMC and four exact semantic FAIL/VCD
controls on71bd43c7. Induction remains failed on observer/native prefetch-count
provenance. This does not establish unbounded/general I2C.

Added separate complete read/write induction with pure asserted native RPC/count,
wire-sample and completion history. Original native/compiled graph, protocol
assertions and assumption set are retained; base/induction depth64 instead32.
Two preservation tests and eight actual fixed/paused native replays pass. No
parallel PDR graph change or restart. New cloud success still required.

PDR write finished failure; raw artifact inspection hit GitHub core API quota,
reset19:31:42UTC. Recorded reset once rather than repeatedly polling; continue
independent local work and make no failure classification/acceptance without
logs. Phase4 remains3/9, current hardware unchanged, no new GDS requested.


After the documented quota reset, downloaded both49010610866 PDR artifacts and
verified actual TIMEOUT receipts at2400 seconds against saved log hashes. Neither
is accepted as PASS or a real counterexample; no unchanged rerun. Failure record
committed with original source/config/input identities. GitHub access restored.
Final validation:892 helpers PASS11.69s, strict repo_audit PASS, eight native
fixed/paused complete-transaction/address-branch replays PASS, graph/oracle/
assumption-preservation tests PASS, git diff --check PASS. New induction changes
only added assertions and depth64; physical sources/policy and official jobs
remain byte-identical. Next inspect actual source-bound history proof results.

Condensed HANDOFF's current top section and explicitly marked all earlier
checkpoint sections historical, so stale pending/running statements do not
override current accepted results/timeouts. All historical records preserved.

Final strengthened history also checks native framer/sample-pipeline/echo state
and untouched NACK/STOP observer history, preserving the original graph and
assumptions. All eight fixed/paused/non-read replays still pass. Final full892
helper suite PASS10.68s; strict audit and diff checks pass. New jobs will attempt
complete-transaction unbounded induction, not repeat the timed-out PDR graphs.

## December12: inspect complete-history timeouts and exercise pending paths

Downloaded49018335133 actual source/config/log/timeout artifacts: both complete
read/write Z3 history jobs TIMEOUT2400 seconds. Read basecase reached47,
induction still solving32; write induction solving30. Recorded source-bound
failure receipts, no accepted proof/counterexample. Alternate Bitwuzla run
preserves every graph/assumption/oracle and64-step depth; four preservation
tests pass, both strict qualified-source preparations pass. No RTL change.

Added three native pending-path tests: two SHIFT bit orders with future start
and ordered SETN RX16/0 restarts plus sixteen samples, and exact P32 horizon
backpressure/recovery. All six Icarus FULL0/FULL1 cases pass. Initial new-test
LEVEL observation was one clock early: P3 action at4101 appears at4102;
corrected the new expected waveform from the documented monitor convention.
Added separate pinned cloud collector/workflow with explicit stimulus overlay;
no old campaign/raw counters or receipt is relabelled. Coverage hit acceptance
awaits native-counter review.892 helpers and strict repo_audit pass before
solver selection; four graph-preservation tests pass after it. Phase4 stays3/9.

User explicitly requested letting progressing proofs run longer. Raised the next
complete-history solver budget2400->7200 seconds and job ceiling50->140 minutes,
keeping setup/upload room and all assertions/induction acceptance unchanged.
The just-queued40-minute alternate-solver run49041973525 will be cancelled only
after its source-bound replacement is published; no completed proof discarded.

## December12: accept pending-path coverage and launch native framing check

All12 cloud cases49041973647 PASS. Independent reviewer reproduces the prior
accepted coverage chain and verifies422 original source inputs, overlay/runner
Git bindings, raw hashes/XML/witnesses, qualification and exact pinned counter
identity. Seven additional exercised directions per component: full118->111,
lean16->9. Chip1446 unchanged; raw counters/denominators intact. No gate ticked.

Prepared native RX framing-state proof with arbitrary static configuration and
arbitrary pads/events/manual samples/SETN/restarts/backpressure. Native function
is unchanged; appended assertions relate retained frame count/word to length.
Two covers and two actual semantic mutation controls are required in cloud.
No unbounded acceptance or eight-point coverage explanation claimed in advance.
Longer complete-history run49042048189 remains in progress; shorter superseded
run49041973525 was cancelled only after replacement creation.

## December12: close lean component toggle review with independently accepted bounds

Native RX49042540358: unbounded ABC PDR PASS0.867s, two covers PASS0.866s;
bad_reset and retain_completed_word actual FAIL/VCD0.566/0.565s. Independent
review regenerates source/config/snapshots, recovers actual engine log/status
and exact control witnesses. Cover at len16 may be EVENT, not a claimed
decoded DATA word; fc15 is reached separately. Scope arbitrary static RX
configuration with arbitrary samples/events/SETN/restarts/backpressure.

Exact bound review reproduces all baseline/directed/pending/identity evidence
and accepted native proof before mapping eight RX zero directions in each
component, six explicit full-pin zero-extension directions, and the lean
pl_zero fall derived from existing pt/ps reset-qualified state proof. Config
restart/reset-to-native/fixture wiring checked; no chip credit transferred.
Lean now580 exercised +815 explained =1395 original zeros, zero unresolved.
Full1321 exercised +55 explained +97 unresolved =1473. Chip1446 and matrix
stay open; Phase4 remains3/9. No RTL/config/physical changes.

Stopped six superseded generic runs49042048256/49042048116/49042048098/
49041973576/49041973479/49041973517 after checking original sources and
workflow inputs. Latest4b4c00cf generic CI retained, dedicated two-hour I2C
49042048189 preserved. Raw proof outputs stay ignored; committed
receipts are source/config/status/witness hashes and summaries. Next review
long I2C job results, continue full/chip toggle and wider matrix, and resolve
stale conditional-prefix dependency checks honestly before final CI/freeze.

## December13: refresh original conditional-prefix CI without transferring old PASS

Added fresh conditional-prefix runner for all six generic formal matrix entries.
Historical receipts supply only inventories; native context admits exactly the
qualified BS delta and strict physical/projection checks. Unchanged cold-cache
and EVENT abstraction source/image/theorem dependencies still required. All
original native graphs, symbolic assumptions, assertions, cover roles, independent
wire/mux/native-memory decoders and13 semantic controls retained. Twelve graph/
source checks plus three decoder guards PASS; all six strict prepare-only runs
and13 control preparations PASS. Full911 helpers PASS13.99s; repo_audit and
diff check PASS. Original proof generators/reports and official workflows stay
unchanged. Fresh cloud results required; no new theorem or gate accepted.

Long read49042048189 continues. Write150850534305 exited143 because GitHub
runner received shutdown signal, as actual downloaded job log states; artifact
upload was skipped. Not a timeout, proof failure or accepted counterexample.
Saved compact failure receipt/raw log hash. Job-only retry rejected while peer
read is active; retry after run completion, without restarting read.

## December13 UTC: accept fresh conditional I2C and UART/SPI source audit; broaden write

Formal49044166729 green on77788e1d. Independent reviewer regenerates all
original graphs/configs and current qualified context, validates unchanged
cache/EVENT abstraction theorems, recovers five unbounded inductions, original
covers and13 actual semantic FAIL/VCD controls, and redecodes finite wire/
mux/native-SRAM endpoints. Stale conditional-prefix source chain is repaired;
this does not establish full I2C/L5b.

Fresh UART/SPI source/compiler audit passes actual sources, strict qualification,
compiled pins/slots/register/constants/report, solver configs/native snapshots/
logs/statuses and witnesses. Maintained UART256-frame/sigrok acceptance passes.
Conditional UART/SPI source review complete at this checkpoint; all declared
drain/configuration/setup/phase/gap limitations remain. No unrestricted rate
or whole-chip claim.914 helper tests PASS11.58s before generic-write addition.

Read attempt1 job150850534033 also received runner shutdown/exit143 at00:10UTC.
Saved actual job log hash; no proof/timeout/counterexample accepted. After run
completed, retried both interrupted jobs as attempt2; API confirms in progress.
Both two-hour budgets retained; no successful campaign restarted.

Added independent generic cold-write BMC graph for all65536 pointer/data pairs,
actual single-word native SRAM store/page-wrap/cache/ACK/STOP/drained endpoint.
All original assertions retained with generalized input-dependent oracles;
explicit completion by time640 required in650-clock fixed peer schedule.
Nine native Icarus edge cases PASS655 clocks; specialization preservation test
PASS. Two new cloud tasks require bounded PASS and actual wrong-store FAIL/VCD,
with7200-second budgets. Existing fixed-induction graphs unchanged. No generic
or unbounded acceptance yet. Phase4 remains3/9; hardware/GDS unchanged.

## December13 UTC: implement warm persisted-memory repeated-START readback

Added new actual-native cold write/STOP -> warm A0/pointer -> repeated-START/A1
-> stored-data read -> controller NACK/STOP/drained-idle graph. No reset or
configuration change; same native compiled lanes/fabric/guard/sync/pad owner
and mutable SRAM word remain live. Warm observer checks11 actual reads, seven
RX publications, four TX commands, eight wire bits, final pointer/cache/RPC/
flags/idle and producer release. Direct raw-SDA setup and intended high-phase
transition checks added. No supplied cache, response/take or output value.

All27 finite native cases PASS across nine byte pairs at internal, exact1MHz
and400kHz warm schedules. Cold initializer retains the original accelerated
schedule. Caught cold-only observer scope leak while developing extension;
logged BUGS, froze cold counters at endpoint and added separate warm checks.
Three preservation/profile regressions PASS. Full918 helpers PASS10.80s;
strict audit/diff checks PASS.

Wrong native SRAM return produces actual command70A4/wireA4 instead ofA5 and
assertion failures; finite probe only, not formal FAIL/VCD. Initial probe lacked
copied includes and was rejected; unchanged includes supplied before actual
negative replay. New cloud tasks quantify65536 pairs on the internal schedule,
1500-clock BMC/completion-by1490 and formal wrong-readback control,7200-second
budgets. No warm bounded/unbounded acceptance, composition flag, physical
change or new exit gate yet. Existing complete-history attempt2 and generic
cold-write jobs still in progress at the last check. Phase4 stays3/9.

Final warm debug calibration uses explicit1ns/1ps time units and a20ns clock.
All27 cases pass again with34 actual consecutive SCL periods checked per
named-rate case:1000ns for1MHz,2500ns for400kHz. Uncalibrated preliminary
bench/logs retained separately; calibrated source/bench/log hashes are in the
ignored summary. Cover depth now also matches each profile's proof horizon;
three targeted preservation/profile tests PASS after this config adjustment.

## December13 UTC: recover real generic-write fault and diagnose lost proof runners

Generic49052115195 wrong_store job passed its expected actual FAIL/VCD task
in4393.063s. Independent source/graph/config/snapshot/log/status review and
wire-level native store decoder show clock425 pointer130/address162, expected4
versus actual5. Complete input inventory required; missing native write or
uncorrupted data rejected by regressions. Positive bounded task still running.

Complete read/write49042048189 attempt2 failed with hosted-runner lost
communication annotations; no proof artifacts retained, log blobs unavailable.
Recorded exact annotation hashes. No claim of a timeout, solver FAIL, root
cause or accepted counterexample. No unchanged Bitwuzla retry. Follow-up
returns to Z3 with full7200-second budget; original64-step graphs/oracles/
assumptions unchanged. Added read-only60-second log/resource telemetry: bounded
tails, host memory, owned process names/RSS only, no command lines; background
thread exits with proof. This does not modify shared formal runtime or any
acceptance criterion. All924 helpers PASS10.69s; strict audit/diff checks PASS.
Warm and generic-positive cloud jobs remain active; Phase4 stays3/9. Hardware
and physical config unchanged.

## December13 UTC: shorter START native checks and word-level SMT comparison

Eight source-bound native warm probes PASS: four pointer/data pairs at1MHz
START/repeated-START hold13 clocks and400kHz hold30, instead of40. All old
readback/SRAM/ACK/SDA-setup/high-transition/drained-idle assertions retained;
34 actual SCL periods checked per case with20ns system clock. Recorded compact
source/snapshot/log hashes, raw evidence ignored. This does not relax active
formal premises or prove a general minimum-timing theorem.

Measured accepted bit-level generic-write fault model:6,782,104 SMT bytes,460
assertions,4393.063s fault search. Prepared controlled word-level alternative
that removes exactly techmap before SMT, retaining native/ROM/property files,
all assumptions/oracles, bound650, deadline640 and Z3. Preservation test PASS;
strict qualification/prepare-only/audit checks PASS. Separate positive and
identical wrong-store tasks with7200-second budgets and live telemetry will
measure performance. No outcome/model-equivalence/full theorem claimed in
advance. Existing positive/warm/Z3-history jobs preserved. Phase4 stays3/9;
no RTL, physical config, gate/oracle weakening or new GDS.

Prepared independent word-level acceptance before the cloud comparison finishes.
It regenerates the original generic graph and explicitly verifies that removing
techmap is the only configuration change, checks complete source/qualification
inventories, recovers actual solver evidence, validates actual SMT metrics and
nonzero assertions, and decodes the same native fault. Unknown transformations
and incomplete inventories remove stale output and are rejected. Re-reviewed
the existing bit-level wrong-store evidence unchanged. All927 helpers
PASS10.69s; strict audit/diff checks PASS. Word-level comparison49060965106,
generic-positive49052115195, warm49054413965 and instrumented Z3 history
49059995479 remain in progress at the last check. No proof/Phase4 gate newly
closed by checker preparation; Phase4 stays3/9.

## December13 UTC: account for71 exact chip aggregate zero directions

Independent chip bound reviewer reproduces the fresh baseline/directed/source/
tool/XML/artifact chain and original1446 unresolved inventory, recovers actual
native framing PDR/covers/controls, and checks FULL/cache/FRAC/reset/config
wiring before applying exact aggregate aliases.71 additional source/proof
explanations: six zero-extension,28 status encoding, eight native RX bounds,
six ordinary tags, two lean carrier-state, one pl_zero, ten unsigned-subtract,
eight Boolean diagnostics and two lean merged-tag directions.

Chip now1565 exercised +860 explained +1375 unresolved =3800 original zeros.
No new hits, raw counters/denominators unchanged, no component traffic or
per-instance wildcard inference. Full97/lean0/matrix remain separate and
open as applicable. Nine scope/alias/direction/feature guard regressions PASS;
full936 helpers PASS10.96s; strict audit/diff checks PASS. Phase4 stays3/9,
qualified RTL/physical configuration unchanged. Active proof campaigns kept.

Generic positive49052115195 completed TIMEOUT7200s, actual retained log checks
step501 of650 before termination. Downloaded and bound original inputs/config/
log/timeout receipt; no proof or counterexample accepted. This is controlled
solver-budget exhaustion with retained artifacts, distinct from Bitwuzla
runner-loss incidents. No unchanged bit-level rerun. Word-level comparison
49060965106 remains in progress for the same obligation.

Prepared independent warm readback acceptance while cloud campaigns continue.
Reviewer requires complete qualified source inventory, exact regenerated
native/compiled snapshot/config, profile/bound/compiler report and actual
completed solver evidence. Positive requires the full final bounded step;
negative requires the actual prior cold store, warm native read of that word
and XOR1 return on the next clock. Seven regressions reject unrelated/cold/
uncorrupted/no-store/discontinuous evidence and stale acceptance. All943
helper tests PASS11.23s; repository audit and diff checks PASS. Updated the
word-level report to reflect the actual old bit-level timeout. No running
proof inputs, RTL, hardware configuration or gate requirements changed.
Word-level49060965106, warm49054413965 and Z3 history49059995479 were still
running at the last API check; no new symbolic acceptance. Next: recover their
actual artifacts, apply independent acceptance, and use measured solver/model
data to choose any further representation or induction work. Phase4 stays3/9.

## December13 UTC — warm timeout review, native timing windows and arbitration diagnosis

Downloaded both actual49054413965 artifacts after their failed cloud steps.
Both are controlled7200-second TIMEOUTs, not solver counterexamples or runner
loss: bounded last checks assumptions513/1500, wrong-readback assertions463.
Regenerated qualified native/compiled graph/config/source snapshots exactly,
checked real timeout receipt/log hashes and recorded accepted=false reports.
Neither reached warm readback. Added timeout reviewer guards; no unchanged
warm retry and no theorem/control acceptance from these runs.

Eight new native Icarus warm cases pass explicit actual-command-before-raw-fall,
ACK setup and entire SCL-high hold assertions, alongside existing actual SRAM/
wire/guard/drained-idle checks. Four pointer/data pairs at each named warm rate,
shorter START/repeated-START holds13/30,20ns clock,34 measured periods each.
At1MHz ACK commands lead raw response falls18/20/18 clocks, setup22 clocks
(required3), data command lead47. At400kHz leads53/55/53, setup62(required5),
data lead122. Cold initializer remains accelerated; these finite cases do
not close general/full-profile symbolic composition or flip compiler flags.
Source/snapshot/compile/run hashes recorded; raw outputs ignored. Initial
helper omitted inputs.json; output guard correctly refused reuse. Preserved
that initial raw directory, added owned input marker, regenerated all cases.

Independent-model arbitration diagnosis localizes unsupported PERIOD50 loss-bit1
stall: raw SCL rises149, U1 WAIT arms160 after synchronized high and remains
waiting through1600. PERIOD124 control arms170 before rise171 and returns
ERR1 after two falls. Compiled per-bit routine has26 instructions at one per
four clocks before stalls, so this routine structure cannot sustain a50-clock
bit period. Recorded firmware gap in BUGS/matrix; no RTL issue established.
No firmware edits/oracle changes or physical rerun. A faster firmware path
with measured timing and actual release/recovery is still needed.

All951 helper tests PASS11.14s;37 diagnostic/current arbitration/normal/timing
model tests PASS5.02s. Repo audit/diff checks PASS. No exit boxes ticked;
Phase4 stays3/9, full97/lean0/chip1375 coverage/matrix still open.
Remaining cloud comparisons49060965106(word-level generic) and49059995479
(Z3 history) remain running. Next: independently review their actual models/
logs/results before choosing a changed solver strategy; continue actual
full-program timing/queued/recovery composition and firmware rate closure.

## December13 UTC — targeted remaining BITSYNC coverage campaign prepared

Five new exact native full-unit cases PASS on system Icarus:1040-bit readback
status counter sequence, blocked subscriber with retained-first/dropped-later
status delivery and sticky OVERRUN clear, sixteen-bit response JAM/four-sample
delay, sixteen-bit armed level1 JAM after actual stuff error, and longest
sixteen-bit SE0 then J. All have actual token/pad/timing checks and source-bound
witness output. Qualified hardware/config inputs still match. Initial response
fixture counted only in-frame samples despite offering its command during
idle; recorded failed log and diagnosis, then moved stimulus after first
in-frame sample with exact four-subsequent-sample/next-boundary oracle.

Prepared separate phase4-bs-remaining cloud workflow/collector on exact7c75db9e
with explicit new overlay, both RTL simulators and baseline-pinned Verilator
counters. No heavy local coverage build. Source/link/generated/vendor audit
and diff checks PASS. No coverage credit or gate tick before independent
raw counter/source/XML/witness review; totals remain full97/lean0/chip1375,
Phase4 remains3/9. Existing word-level/history cloud campaigns preserved.

## December13 UTC — accept72 new BITSYNC directions; change solver strategy from actual results

Cloud49066381695 passes all five new full-pin cases on both RTL simulators.
Independent reviewer regenerates the complete accepted parent source/proof/
baseline/directed chain, verifies exact7c75db9e inputs, new overlay and runner
Git bindings, pinned Verilator, XML, raw artifact hashes and functional witness
fields. Accept72 newly exercised exact native directions: full97->25. Full
totals1393 exercised/55 explained/25 unresolved of1473 original zeros. Lean0
and chip1375 remain separate, with no chip/per-instance transfer or counter
rewrite. New guards reject unrelated/explained hits, inconsistent inventories,
duplicate points and corrupted native status/JAM/SE0 witness records.

Prepared a focused native BITSYNC retained-state PDR/cover/control campaign
for word/count bounds and queue load/dequeue exclusion. Native functional
bytes unchanged; arbitrary static configuration and arbitrary operational
inputs, coherent cached sample/idle settings, covers for count15 and an actual
sixteen-bit DATA publication with output bit15 set. Bad-reset and retained-word
mutations must produce actual FAIL/VCD. Preparation, full functional-byte
preservation regression and Yosys hierarchy/proc/check PASS; no local proof
solver run, no property accepted in advance. Separate cloud workflow prepared.

Reviewed actual Z3 history49059995479 TIMEOUT7200s: read last base55/induct23,
write base63/induct21. Regenerated graphs/configs/snapshots and receipt/log
hashes exactly. Last resource samples show about1.2GB per solver and12–14GB
host memory available; no memory exhaustion established. Word-level generic
49060965106 also TIMEOUT7200s, both tasks at assertions422. Actual SMT shrinks
6.78MB->2.29MB with460 assertions but makes less progress; no theorem or
word-level control accepted. No unchanged retry of either campaign.

Next generic-write comparison changes only Z3 engine to ABC SAT bmc3 in the
original bit-mapped graph: all native/compiled files/oracles/assumptions/schedule,
depth650 and deadline640 remain exact, checked by byte-preservation test.
Same actual native XOR1 wrong-store control and two-hour budgets retained;
separate cloud workflow prepared. No unbounded/warm/timing/L5b acceptance.
Current status/summary/phase checklist updated; Phase4 remains3/9. Next: review
actual new solver/cover/control results and continue remaining status/timing/
compiler composition and wider matrix. Qualified hardware remains unchanged.
All958 helper tests PASS16.23s; repository source/qualification/workflow/link/
generated/vendor audit and diff checks PASS. No additional exit box ticked.

Published source2db85bae; verified new witness-recovery49074081458 and warm
SAT49074081502 queued in cloud. Workspace preserves only pre-existing untracked
tt link; no local solver/watcher running. These queued jobs are not accepted.

## December13 UTC — accept native BITSYNC word bounds; full-pin gaps now19

Cloud49071933968 actual native unbounded PDR PASS2.270s, both covers
PASS12.493s at step19; bad-reset and retained-completed-word mutations each
actual FAIL/VCD3.272/3.622s. Independent acceptance rebuilds exact native
functional text/config/snapshots, recovers real engine/log/status/covers/controls.
Tampered native snapshot is rejected despite unchanged source receipts.

The component theorem assumes arbitrary static configuration with coherent
cached sample_delta/idle, real initial reset and arbitrary operational pads/
commands/activity/backpressure/restarts. No state invariant assumed. Proves
retained word/count bounds and TX queue load/dequeue exclusion; cover includes
actual sixteen-bit DATA output with bit15 set, so emitted bits remain dynamic.
Exact component mapping reproduces complete prior coverage/proof chain and
checks full/cache/native/config/reset-epoch identities. Six proof explanations,
zero new hits: full25->19,1393 exercised/61 explained/19 unresolved of1473.
No chip transfer or gate tick; lean0/chip1375/matrix remain separate.

Initial mapping draft correctly refused comment-separated and duplicate
cross-instance anchors; final normalization removes comments and selects only
the actual BS instance before checking cache wires. No false mapping/report
accepted; emitted w1/wn1 and status-clash scope guards pass. Qualified hardware
unchanged. I2C ABC SAT49071933979 remains running; no result accepted yet.
All965 helper tests PASS16.18s; repository qualification/source/workflow/link/
generated/vendor audit and diff checks PASS. Handoff/summary/checklist current.

Prepared independent ABC acceptance while49071933979 runs. Reviewer permits
only the exact engine-line replacement from original generic graph, checks
full source/config/snapshot inventory and nonempty actual AIG bad properties,
requires actual650-frame completion for positive BMC and actual decoded native
wrong-store VCD for the control. Unknown engines/recipes and empty models are
rejected; stale acceptance is removed. Existing bit-level control independently
recovered unchanged (clock425, pointer130/address162, expected4/actual5).
No running proof inputs changed and no new ABC result accepted in advance.
All968 helper tests PASS16.24s; source/qualification/official-workflow/link/
generated/vendor audit and diff checks PASS. Phase4 remains3/9.

## December13 UTC — inspect ABC fault witness-conversion ERROR and prepare cloud recovery

Fresh API check found wrong-store49071933979 failed before its budget. Actual
retained log shows ABC output178 at frame426 in362.33s, then pinned aiw2yw
asserts on an unmapped None input and leaves partial JSON; aigsmt cannot parse
it. SBY original ERROR/rc16/no VCD remains unaccepted. Positive job still runs.
Regenerated qualified native/config/snapshots exactly and bound actual AIG/
map/SMT/witness/log hashes; actual map5088 unmapped inputs of6302. Compact
error receipt and BUGS entry published; no new unmodified-hardware issue.

Prepared separate pinned direct-AIG recovery cloud job: downloads that exact
artifact, checks original source/config/snapshots/ERROR, requires witness
constraints to force native assertion failure, then requires actual native
FAIL/VCD and decoded XOR1 store. Each stage has3600s, total two-hour budget,
owned process-group cleanup and live log/resource telemetry. No vendor patch,
ABC search rerun, positive-job interruption, premise/oracle/native change or
original ERROR relabeling. Local verify-only provenance checks PASS; no local
replay/proof solver launched. Actual cloud recovery and independent acceptance
remain required; Phase4 stays3/9/full19/lean0/chip1375.

## December13 UTC — generic all-byte cold write BMC accepted; warm SAT campaign prepared

Positive ABC49071933979 completes650 frames in990s, independently regenerated
and recovered with exact original native/compiled/property/schedule/bound/
deadline graph, only engine changed. Actual nonempty AIG445 bad properties,
frame649 completion and no output asserted in650 checked. All65536 pointer/
data pairs require actual cold-write/STOP/drained-idle completion by640.
New source-bound bounded acceptance published. No unbounded/warm/full timing/
L5b gate acceptance; negative ABC converter ERROR remains explicitly separate.

Recovery49073447800 failed immediately before solving on legacy-reader
ninitff1553 metadata. Preserved actual log/input/source hashes in a separate
error receipt. Adapter drops only that metadata line, preserves all semantic
mapping bytes and rejects unknown/malformed records. Three guards plus actual
artifact verify-only checks pass; retry does not rerun ABC or change native/
oracle/assumption/source snapshots or relabel original ERROR.

Applied the demonstrated engine improvement to the original unchanged warm
graph in a separate cloud campaign:1500-clock all-byte cold-write/warm pointer/
repeated-START/readback/NACK/STOP/deadline1490, same native wrong-readback
control and two-hour budgets. Preservation regression checks complete prepared
file inventory and only the engine-line difference. No local solver run or
new warm acceptance in advance. Claims/handoff/reports updated; Phase4 stays
3/9/full19/lean0/chip1375. Next: actual recovery/warm results and independent
acceptance, then remaining unbounded/timing/compiler/general transaction work.
All972 helper tests PASS15.50s; repository source/qualification/workflow/link/
generated/vendor audit and diff checks PASS. No additional exit box ticked.

## 2026-12-13 UTC — BITSYNC chip mapping, I2C witness recovery and minimum-window evidence

Independently reviewed the exact U0 chip BITSYNC mapping against retained-state proof49071933968 and the original baseline/directed counters. Six directions are now explained (w[15], wn[4], q_clash); zero new hits and no counter edits. Chip accounting is1565 exercised,866 explained,1369 unresolved of3800. Full pin remains19 unresolved; lean remains0. Coverage exit gate stays open. Added source-bound receipt and updated coverage report, phase checklist and handoff.

ABC witness recovery49074081458 succeeded and is independently accepted. Witness sufficiency passes, native replay produces the actual XOR1 store failure at clock425/pointer0/address32 (expected0, actual1). The original ABC wrong-store run49071933979 remains ERROR due to pinned witness-converter failure; the separate recovery does not relabel it. Added independent acceptance code and regression guards.

Eight minimum declared warm SCL-high native windows passed: four payload pairs at1MHz high13/low37 and400kHz high30/low95. ACK command leads the response fall by6–8 and23–25 clocks respectively; SDA setup is34/92 clocks. This is finite timing evidence and does not relax proof assumptions. Added compact source-bound receipt and bench helper.

Warm ABC run49074081502 had been queued/in progress at the last successful API query; a later API connection failed, so current status remains unknown. No solver or heavy simulation was run locally. Targeted acceptance guards PASS23. No Phase4 exit box ticked; proof gate, broader matrix, coverage closure and freeze tasks remain open. Next: recover actual warm campaign status/artifacts, independently accept only matching complete results, and continue I2C composition without repeating unchanged timed-out jobs.

Follow-up: GitHub API now confirms warm ABC49074081502 completed FAILURE in both jobs. The positive job consumed its full two-hour window; task logs/artifacts are listed but downloads are intermittently failing. Exact solver outcome and control failure mode are not inferred from the workflow status and remain pending artifact inspection. No warm proof/control accepted and no unchanged retry launched.

Warm campaign artifact review completed after GitHub download recovered. Positive ABC BMC is an actual TIMEOUT at7200s with last progress frame1274/1500 and about1.56GB reported peak RSS; no completion. Wrong-readback ABC asserted output228/frame1081 at4698.97s, then pinned aiw2yw failed on an unmapped legacy witness input and SBY ended ERROR/rc16 without VCD. Exact native source/config/snapshot reproduced. Source-bound status is recorded in phase4_warm_abc_failure_49074081502.json; neither task is accepted.

Prepared a separate warm-control recovery that removes only the unsupported ninitff map metadata, checks the saved AIG witness constraints with pinned smtbmc, then replays against the unchanged native SMT model for actual FAIL/VCD and warm SRAM-return decode. Local verify-only regeneration passes. Published as7097ae09; cloud recovery49140072091 is in progress. Do not report that control accepted until both replay steps pass independently. Latest local validation:982 helper tests PASS, repo audit and diff check PASS; no GDS/RTL/FPGA action.

While warm witness recovery runs, opened a separate native coverage investigation: the 19 full-pin zero directions include BITSYNC status-collision signals. Added a reset-qualified arbitrary-input formal check for status-source overlap (`st_second`/`st_third`), keeping native functional RTL unchanged. Only the graph was prepared locally; no solver run. Cloud proof is pending publication. A pass would be only a candidate source explanation until raw baseline/directed counters and exact instance identity are mapped independently; a counterexample instead guides a real directed test.

BITSYNC status-exclusion workflow49140502646 failed before setup/solver: pinned OSS CAD download returned curl exit56. No proof outcome or formal evidence was produced; artifact upload also had no files. Added bounded curl retries for this cloud-download failure, then publishing will rerun the proof. Warm witness-recovery49140072091 remains in its actual witness-check/replay step; no result is inferred yet.

Published retry guard and status-exclusion proof checkpoint as767a3473. Cloud run49140793157 is queued. The earlier49140502646 failure was a pinned tool download network error before the proof step, so this is an infrastructure retry, not an unchanged solver rerun. Warm recovery49140072091 still has its replay step in progress. Local state is clean except the preserved untracked `tt`; project check/audit passed and no RTL/physical/FPGA files changed.

The warm positive reached frame1274/1500 while ABC progress continued at two hours, so I prepared one extended cloud attempt with the identical native graph, assumptions, internal schedule, ABC engine and depth; only the resource budget grows from7200 to18000 seconds. This stays under GitHub's six-hour per-job ceiling and runs only the positive task; the control has its own preserved recovery. Targeted warm acceptance tests15 pass and repo audit confirms the physical baseline and official workflows unchanged. No local solver was run.

The actual BITSYNC proof49140793157 completed with a counterexample to the initial two-source invariant: `st_second` and `st_clash` coexist at step7 under arbitrary static native configuration while a peer sync overlaps readback. This is not a chip bug diagnosis and earns no coverage credit; the harness does not yet bind the event to an original zero direction. Narrowed the candidate proof to three-source `st_third` exclusion only. Warm positive49141224975 is still solving; warm fault witness recovery49140072091 remains in native replay. At the latest API check, e4b0ad8d routine CI was queued except lint success. No exit gate ticked, no RTL/GDS/FPGA change. Next: run the narrowed status check in cloud, inspect both warm jobs' artifacts/logs when they finish, and continue coverage mapping without changing raw counters.

Published the narrowed proof and preceding evidence as67f766ea/d9eb25f6. The BITSYNC follow-up49141912651 is queued, as is routine CI at d9eb25f6; no result is inferred. Warm ABC49141224975 and witness recovery49140072091 remain active. Clarified the open FPGA gate: the approved checklist/D-022 still requires a Basys3 build, while the user reports likely PYNQ-Z2 availability and wants FPGA deferred until proofs/coverage progress. No target/spec change is made; a DECISIONS proposal is needed before reconciling that gate. Repository audit and diff check passed before publication. Phase4 remains3/9, no gate ticked; next is inspect active cloud results and continue scoped I2C/coverage closure.

Status PDR49141912651 completed PASS. I independently regenerated its native graph and exact SBY configuration from archived d9eb25f6 sources and checked the full source inventory, snapshots, PASS footer, status/config/log hashes; acceptance is recorded in phase4_bs_status_exclusion_acceptance_49141912651.json. Its native arbitrary-static-configuration `!st_third` theorem is scoped and does not cover `st_second`; the actual two-event cex from49140793157 remains. Exact coverage mapping against the fixed7c75db9e baseline/directed artifacts passed: full-pin19->17 and chip1369->1367, zero new hits. Added source-bound receipts/reviewer/report; original counters are untouched. Two targeted reviewer tests pass; repo audit and diff-check pass. Integrated rerun49143012576 passed the solver but failed in its new acceptance step; log download/API is currently failing, so this infrastructure/reviewer failure is unresolved and the passing491419 artifact remains the independently accepted evidence. Extended I2C positive49141224975 and warm witness recovery49140072091 still show active solver/replay steps at last successful status query. Phase4 remains3/9; no exit box ticked. Next: obtain491430 logs, fix the acceptance workflow issue and rerun; continue monitoring both I2C jobs.

The49143012576 failure log is now available: the proof step passed; the read-only acceptance step raised `FileNotFoundError: sby` because it omitted `PATH="$PATH:$HOME/oss-cad-suite/bin"`. Fixed and published that workflow environment as4cc755bc; corrected rerun49144281243 is queued. This does not invalidate the independently reviewed49141912651 artifact, whose acceptance was run with the pinned tool path. At latest API check, extended warm ABC49141224975 and direct-AIG warm witness recovery49140072091 remain in progress. No exit gate ticked; next inspect corrected acceptance and continue warm I2C results.

Corrected status workflow49144281243 is green end-to-end: PDR and independent artifact acceptance passed. Downloaded the artifact, reran the independent reviewer locally against its exact source snapshot, and confirmed its acceptance JSON matches the workflow-produced file byte-for-byte. Re-ran exact full-pin/U0-chip counter mapping against unchanged7c75db9e coverage artifacts; same result, full19->17 and chip1369->1367 with zero hits. Published the run491442 receipt/mapping and updated Phase4 status docs. No exit gate ticked. At last query warm ABC49141224975 and warm witness replay49140072091 still ran; current routine CI for e5170198 was queued. Next inspect their actual conclusions/artifacts and continue I2C composition and remaining coverage review.
# 2026-12-13 UTC — Full pin carrier timer coverage bound

Proved the native FULL=1 TX invariant `ct[24]==0` after synchronous reset
using unbounded ABC PDR under `carrier_active == |carrier[23:9]`, the exact
P-G25 predicate. The carrier value was allowed to vary arbitrarily each clock.
A deliberate reset mutation produced a real FAIL/VCD. An independent checker
regenerated the graph, checked the solver log/status/control and verified
native cfg/unit/fixture wiring. Exact raw baseline and directed counters from
48892549945/48939293933 show both `ct[24]` directions remain zero in
`tb_pin.u_unit.u_tx`; full-pin unresolved drops17->15, with zero new hits.
No chip credit transfers (chip1367), no counter/denominator changes and no
Phase4 gate tick. Evidence is in PHASE4_CARRIER_BOUND.md and its two compact
receipts. This was a local proof; focused cloud reproduction49147319059 is
queued. The proof/CI group is pushed as4f66e1bc. The measured I2C
recovery-budget and independent-reviewer group is pushed as d745de88, and the
documentation checkpoint as682b5bff. Eight targeted recovery-review tests pass;
`repo_audit.py` and
`git diff --check` pass. No RTL, FPGA, GDS or physical change. The untracked
`tt` entry is preserved.

Cloud status recovered during this session. Warm positive ABC49141224975 is
still in progress on its unchanged all-byte graph. Recovery49140072091 ended
without a control result: the exact AIG witness-sufficiency check timed out at
3600s after progress through frame897, short of the known fault at frame1081.
The checker did not refute the witness. Increased only the recovery phase
budgets to9000s and the job window to330minutes, and added independent
acceptance to the retry. Latest f45ad188 routine CI: test/docs/lint/repo-audit
SUCCESS; unit49144931035 remains in progress, formal49144931077 and
phase4-functional49144931044 remain queued. After pushing
4f66e1bc/d745de88/682b5bff, carrier proof49147319059 and measured-budget warm
recovery49147318949 appeared queued. No Phase4 exit box ticked.

Next: inspect the two new cloud workflows and warm-positive49141224975. If the
positive times out, continue with boundary-checked staged proof decomposition,
not an unchanged retry. L5b and overall coverage/matrix remain open; Phase4
remains3/9.

2026-12-13 — Cloud acceptance caught the carrier-bound proof run49147319059
passing with its independent reviewer; coverage stays scoped to two full-pin
directions (17->15), with no new hits and no chip transfer. Inspected warm
recovery49147318949: it failed before replay because its source guard compared
historical proof inputs against current files. The original ABC result is still
an ERROR from witness conversion at frame1081, not an accepted native trace.
Updated recovery to validate saved hashes against the recorded original Git
revision and configured full-history checkout. Exact archived artifact passes
the local verification-only path. Updated HANDOFF and both evidence reports.
Checks: six focused recovery tests pass; repo audit and diff check pass. Latest
682b5bff routine CI: docs/repo-audit/lint/test and carrier workflow succeeded;
unit and separate ABC recovery are in progress; formal and phase4-functional
are queued. Warm all-byte positive49141224975 was last observed in progress.
No Phase4 gate ticked; no RTL/physical/FPGA changes. Untracked `tt` preserved.
Next: publish this bounded checker fix to launch the measured-budget warm
replay; inspect its exact result and keep working the open L5b/coverage gates.
Phase4 remains3/9.

Follow-up status update,2026-12-13: corrected recovery workflow49148399984
passed the exact artifact download and entered witness replay. Cold wrong-store
recovery49147318988 and unchanged all-byte positive49141224975 remain active.
On pushed3a1be48a, docs49148399741 and lint49148399822 passed; unit49148399796,
test49148399769 and repo-audit49148399897 were active; formal49148399748 and
phase4-functional49148399734 were queued. Refreshed the proof-gate map and
freeze-readiness summary with the carrier cloud pass, BITSYNC narrowed-property
acceptance, actual recovery status and stale combined-baseline limitation.
The available combined zero-counter baseline fails strict source validation
because five inputs changed, so it was not reused or edited. No exit gate
changed; Phase4 remains3/9.

2026-12-13 — Resumed proof work on27d8e23b. GitHub status recovered: the
second-read-wire workflow49151975576 has its reachable witness PASS, with
induction, diagnostic and controls still running. The complete read/write
history49151975600 and ABC PDR49151975581 matrices are also still solving.
Fresh native-controller49152664604 has witness and controls PASS, with
induction/diagnostic running; next-read-command49152676952 has witness and
diagnostic PASS, with induction/controls running. Warm positive49141224975 and
warm fault replay49148399984 remain active. These partial jobs are not accepted
theorems. Docs/lint/test/repo-audit pass on27d8e23b; unit is active and formal/
phase4-functional are queued. Regenerated read/write history graphs in
prepare-only mode (no local solver); repo audit and diff check pass. Updated
HANDOFF. No Phase4 gate ticked; Phase4 remains3/9. No RTL, physical or FPGA
change; preserve untracked `tt`.

Next: retrieve the completed solver artifacts as soon as cloud jobs finish,
independently review each source/config/log/witness/control, and use the first
real induction result or exact failed property to guide the next proof step.
Keep coverage and other Phase4 gates tracked separately; do not treat these
I2C component jobs as complete L5b composition.

Correction,2026-12-13: while reviewing coverage reports, found the shorthand
"lean0" in the proof-gate map could imply zero unresolved lean coverage. The
accepted carrier review only reclassifies two full-pin directions and grants
no lean/chip credit. Corrected the map and handoff wording; no coverage data or
gate status changed.

2026-12-13 — Both fresh native-controller49152664604 and next-read-command
49152676952 completed all four cloud formal stage jobs successfully, including
induction, reset diagnostics, covers and mutation controls. Their artifacts
still require the independent source/witness reviewers; no L5b credit is
claimed yet. Added manual artifact-only review workflow
`.github/workflows/phase4-i2c-artifact-review.yaml` at a560928d. It validates
run ID/source SHA, downloads all four stage artifacts and emits a compact
acceptance receipt without rerunning solvers. `repo_audit.py` and diff check
pass. Dispatch attempts failed at the GitHub API connection layer, so no
review result is inferred. Second-read-wire49151975576 has witness and
diagnostic PASS with induction and controls still running; history49151975600
and PDR49151975581 remain in progress at last successful poll. No Phase4 gate
tick; Phase4 remains3/9. No RTL/physical/FPGA changes; preserve `tt`.

Next: dispatch both artifact reviews when GitHub API access recovers; inspect
and independently accept only if the strict source/config/solver/control
checks pass. Continue monitoring complete read/write history, PDR, second-read
wire and warm proof/recovery jobs while artifact acceptance runs.

Follow-up,2026-12-13: downloaded all four artifacts for native-controller
run49152664604 and ran `phase4_i2c_native_controller_accept.py` against their
exact source revision27d8e23b. Independent acceptance PASS: unbounded safety
and covers, reset diagnostic, regenerated native graph identity, both decoded
ACK/NACK endpoints and both actual FAIL/VCD controls. Compact source-bound
receipt is committed at
`docs/reports/phase4_i2c_native_controller_acceptance_49152664604.json`; the
scope stops before second-byte transmission/STOP/warm/repeated/write/recovery,
so L5b and Phase4 stay open. Next-read-command49152676952 has all solver stages
green but artifact download/review is pending. The second-read witness and
diagnostic pass, induction and controls still run; history/PDR remain in
progress at the latest API poll. Updated native-controller report, claims,
proof-gate map, freeze-readiness and handoff. No RTL/physical/FPGA change.

Follow-up,2026-12-13: downloaded next-read-command49152676952 artifacts after
GitHub access recovered and ran the strict independent reviewer against the
exact source revision27d8e23b. Acceptance PASS: unbounded safety/covers, reset
diagnostic, regenerated source graph, decoded ACK-to-native-TX command70FF
endpoint and both actual L0 reply FAIL/VCD controls. Compact receipt is
`docs/reports/phase4_i2c_next_read_command_acceptance_49152676952.json`.
Updated claims, next-command report, proof map, freeze readiness and handoff.
Both newly accepted I2C results remain narrow cold-prefix components; no L5b
or Phase4 box closes.

Follow-up,2026-12-13: second-read-wire induction artifact49151975576 downloaded.
Witness and reset diagnostic are PASS; the strengthened unbounded induction
timed out at1800s while attempting step0, with no PASS or counterexample.
Created strict source/config/snapshot timeout reviewer
`scripts/ci/phase4_i2c_second_read_timeout_review.py`; it independently
regenerates the graph and records TIMEOUT without accepting it. Receipt:
`docs/reports/phase4_i2c_second_read_timeout_49151975576.json`. The four
mutation controls remain in progress. Full read/write-history49151975600 and
ABC PDR49151975581 remain active; warm positive49141224975 and fault recovery
49148399984 were also still active at the latest poll. Updated read-transaction
report, proof map, handoff and this log. No hardware/physical changes or gate
closures.

Follow-up,2026-12-13: downloaded the witness, diagnostic and controls artifacts
for second-read-wire49151975576. The strict finite transaction reviewer
independently accepted the complete qualified-source cold trace: START/A1, two
FF bytes, ACK/NACK, STOP delivery, fourteen SRAM returns and drained idle.
The450-clock BMC passes and all four actual design controls produce FAIL/VCD;
completion is clock392. Receipt:
`docs/reports/phase4_i2c_read_transaction_finite_49151975576.json`. The
1800-second unbounded induction timeout remains separately recorded and is not
accepted. This adds current-source bounded evidence but does not close L5b.

Status follow-up,2026-12-13: complete-graph ABC PDR run49151975581 finished;
both read and write jobs exhausted2400-second budgets. Cloud logs show TIMEOUT,
not a proof pass or counterexample. Recorded this in the PDR research report,
proof map and handoff; no unchanged retry. Complete history49151975600 remains
active at its last poll. The accepted finite two-byte transaction is separate
from these unbounded attempts and does not close the program-proof gate.

Status follow-up,2026-12-13: polled GitHub again after API access recovered.
Complete transaction-history49151975600 still has both read/write unbounded
solver jobs active; warm all-byte BMC49141224975 and warm fault replay
49148399984 are also active. Formal49151975781 has channel and several
cold-prefix jobs passing, with two cold-prefix jobs queued; it is not yet
complete. Fresh Phase4 coverage run49156997717 is queued across its matrix.
Focused local generator regressions for transaction-history, second-read and
next-command pass6/6 under the project venv. Updated HANDOFF with current
cloud state. No gate changed, no result accepted from queued/running jobs, and
no RTL/physical/FPGA change. Next: inspect completed artifacts from these
cloud runs, independently review exact source/config/log/witnesses, then
continue proof and coverage closure from actual results.

Recovery follow-up,2026-12-13: inspected the Actions job log for warm fault
replay49148399984. It reached the preserved witness check through frame1081,
then the hosted runner sent exit143/shutdown; no VCD or uploaded artifact was
produced. Final telemetry recorded about2.36GB available memory but does not
establish the shutdown cause. GitHub's run/job status is stale as in-progress
after all steps ended; cancellation requests failed at the Actions API
connection layer. Updated the proof map and warm-readback report to record
this as an incomplete recovery, not a native fault counterexample. The
all-byte warm positive49141224975 and both full history solvers49151975600
remain active. Fresh functional matrix49156997717 and formal49157699400
remain queued. No gate changed. Next: inspect those existing runs as they
finish; do not repeat the unchanged warm recovery until its runner/resource
path is understood.

Status correction,2026-12-13: GitHub subsequently finalized warm-recovery
49148399984 as failed, confirming the runner shutdown; no VCD/artifact exists.
Updated HANDOFF and PHASE4_I2C_WARM_READBACK to remove the stale in-progress
status. Full-history49151975600 (both solvers) and warm-positive49141224975
remain active. Formal49151975781's completed channel and prefix jobs passed,
but two jobs remain queued; the 60-job functional matrix49156997717 is queued.
All seven required workflow runs for current commit4f78fb6b are queued; docs,
test and repo-audit passed on9005bb52. Attempted to cancel 28 superseded
documentation-only CI runs to reduce runner backlog, but GitHub API connections
failed for all requests, so none is assumed canceled. Latest repo audit and
diff check pass. No Phase4 gate changed; no RTL/physical/FPGA changes. Continue
reviewing live results and pursue the queued matrix/proof work without
relaunching the failed warm replay unchanged.

Proof follow-up,2026-12-13: warm all-byte positive49141224975 completed
successfully after11001.403s on ABC bmc3. Downloaded the exact artifact and
ran the independent source/config/compiler/snapshot/status reviewer; all65536
pointer/data pairs pass the1500-frame fixed internal8/8-clock BMC, with
completion required by1490. Receipt:
phase4_warm_abc_bounded_accept_49141224975.json. This is bounded-only, not
unbounded, named-rate timing or full L5b. Also downloaded cold wrong-store
recovery49147318988. The existing reviewer rejected it because it hard-coded
the first recovery run ID; added explicit `--expected-recovery-run` support
with exact-ID guard and regression tests. The strict reviewer then accepted
the actual native FAIL/VCD: pointer0/address32 stores1 instead of0 at clock425.
Receipt: phase4_abc_recovery_accept_49147318988.json. Targeted reviewer tests
pass3/3. Updated claims, warm/generic-write reports, proof map, freeze
readiness and handoff. Complete transaction-history49151975600 remains active;
warm positive is no longer active and the warm fault replay49148399984 remains
failed without a recovered control. Latest20b5f1a6 formal and 60-job functional
matrix are queued. No Phase4 exit gate changed; no RTL/physical/FPGA edits.

Publication follow-up,2026-12-13: committed the reviewer change as
5668809c and the accepted reports/status as52f0fa34, then pushed both to
fix/bs-flag-current. GitHub confirms transaction-history49151975600 still has
both solver jobs in progress; warm BMC49141224975 completed successfully.
All seven routine workflows for52f0fa34 are queued, including formal and the
60-job coverage matrix. The latest poll confirms the branch is clean except
for pre-existing untracked `tt`. Continue with the active history solvers and
review the first completed formal/coverage artifacts; no additional proof or
coverage gate is closed by these bounded/control results.

Queue follow-up,2026-12-13: refreshed CI and found duplicate routine runs
queued from the earlier documentation-only checkpoints; current-revision
formal and 60-job functional coverage are also queued. Requested cancellation
of46 superseded routine runs to free runner capacity, but every request failed
when the GitHub Actions API connection dropped. None is assumed canceled. The
dedicated full-history read/write solver run49151975600 remained active at the
last successful poll. No local formal/simulation process is running; no RTL or
physical changes. Continue by monitoring these existing runs and accepting
their artifacts only after source-bound review.

Live-status note,2026-12-13: after those receipts were published, the latest
successful Actions poll showed the two full-history solvers active, the warm
positive complete/accepted, and the routine workflows queued. Further pushes
in this checkpoint were documentation-only status refreshes; their new routine
CI has not yet been polled. Repo audit and whitespace checks pass. The branch
is pushed; preserve untracked `tt`. Next useful work is to review the full
history result when it completes and collect/review functional-matrix artifacts
when runners reach those jobs.

Queue mitigation,2026-12-13: added `paths-ignore: docs/**` to our own unit,
lint, formal and phase4-functional push triggers, retaining manual dispatch.
Official template workflows remain unchanged. This prevents future
documentation-only pushes from adding more duplicate runs of these four
workflows; the current workflow edits still require a run, and existing queued
runs were not canceled. Updated HANDOFF with this scope and the fact that live
Actions polling currently fails at the GitHub API connection layer. The
workflow edits and documentation are not yet committed or pushed. No proof,
coverage, physical or Phase4 gate status changed. Next: pass repo audit and
whitespace checks, publish this scoped change, then verify CI when API access
returns; independently review any finished full-history or matrix artifacts.

Transaction history follow-up, 2026-12-13. Downloaded both artifacts from
49151975600 and reproduced their native graph, config and snapshot checks.
Both Z3 jobs timed out after 7200 seconds. Write passed its depth-64 base
case and neither job completed induction. Recorded separate timeout receipts
and identified the native second-command admission boundary in the proof map.
On 5d5deb62, formal, lint, test, docs and repo-audit passed. Unit was running
and the functional matrix had 4 completed, 3 running and 53 queued jobs.
Phase 4 remains 3/9. Next work is to establish the native state at that
admission boundary and review completed matrix artifacts.

Read admission follow-up, 2026-12-13. Compared the accepted command and
complete-read witnesses at the second TX take. Their SCL and SRAM enables
differ at the handoff. Added a separate candidate check that holds the
continuation SCL high and leaves native service live for the handoff edge.
It checks queued TX, framing and pad/guard state, lane state and the next
SRAM request. Local graph preparation passed. Cloud cover and induction
are pending. No gate changed. The functional matrix last showed eight
passes and 52 queued jobs.

Functional matrix partial review, 2026-12-13. Downloaded all eight completed
artifacts from49163258475 at5d5deb62. Verified the expected XML inventories,
zero failures/skips, matching observed bins between simulators, 183 unique
recorded source hashes against Git, and raw XML/JSON/log hashes. Accepted
128 passing executions across lane, channel, full-pin and SRAM rotation
within their respective scopes. The remaining 52 jobs were queued during
review. The wider protocol matrix and full-pin/chip toggle gaps remain open.
Phase 4 stays 3/9. Next: review subsequent matrix artifacts and the separate
native I2C admission result when available.

Coverage and I2C follow-up. Reconciled all 15 unresolved full-pin directions
against the two raw counter sets and accepted parent receipts. They are all
BITSYNC status signals. No coverage points were reclassified. The old matrix
49148399734 was canceled without artifacts. The newer matrix still has eight
passing jobs and 52 queued. I2C admission49171425416 passed its cover and
32-clock base case. The induction trace showed the entry read preceding TX
admission, and trace reporting ended in a solver sort error. Revised the
boundary to observe entry reads separately from TX admission and added a
260-clock reset-reachable diagnostic. The follow-up still needs cloud results
and does not prove the later SRAM pipeline or end-to-end I2C. Phase 4 stays 3/9.

Documentation consistency review. Updated the Phase 4 summary, exit checklist,
freeze readiness, evidence index and handoff to reflect the accepted partial
matrix, exact toggle inventory and I2C admission follow-up49172645184. Checked
Actions again: admission queued, matrix eight passing and 52 queued. Claims
still match the accepted evidence. Phase 4 remains 3/9. Next: review the
proof and coverage artifacts as their jobs finish.

I2C admission rotation review. Varied the initial idle delay by zero through
three clocks in the native cold read harness. All four reset replays reached
drained completion with fourteen SRAM requests. Added slot-dependent state,
pipeline, entry-request and return assertions to the admission proof. All
four admission replays passed under system Icarus. Existing host_sel width
warnings appeared at both lane instances. Cloud induction is pending.
Phase 4 stays 3/9. Next check the induction trace and connect the proven
entry states to the following wire and SRAM service interval.

Parallel proof and coverage checkpoint. Added a reproducible four-alignment
Icarus replay through the second byte, NACK and STOP. All four passed with
14 reads. The two existing host_sel width warnings persisted. Added a blocked
BITSYNC refusal and SYNC delivery case. An initial fixture used a one-clock
release, corrected to sustained subscriber readiness. The final case passes
Icarus. Cloud raw-counter review and admission induction are pending.
Phase 4 remains 3/9. Next compare native status directions with the retained
15-point inventory and inspect both admission runs.

Queue and protocol review. Requested cancellation of 31 duplicate functional
matrices and four superseded routine checks on the candidate branch. Preserved
the most advanced matrix, the matrix with reviewed component receipts and
the latest revision. Reviewed ten protocol jobs from49139185949 against
164 source hashes. Both simulators passed 68 RTL cases each and repeated
58 model cases each. Both admission solvers were running. The dedicated
status queue job was queued. Phase 4 stays 3/9. Next inspect admission
results and compare the status counters with the retained inventory.

Status queue49173594214 passed both simulators. Checked source hashes, XML
and raw identities and credited six directions, leaving nine full-pin gaps.
The follow-up reset case passes Icarus. Admission49172645184 passed cover
and diagnostic, then induction failed with an invented checked marker and
a solver sort error. Added an asserted ordering invariant. SPI model READ
and FAST_READ from FE with four bytes failed at half31 phase2 and passed
half32 in all four rotations. Added a cloud native half32 check. Phase 4
remains 3/9. Next inspect the cloud induction, counters and SPI traces.

Chip and arbitration review. Reconstructed 1,367 chip gaps and checked 108
host padding directions against raw counters, source and prior exclusions.
1,259 remain. A scratch arbitration image passed eight loss/retry checks but
measured 116 clocks per bit. Admission49173168468 passed cover and diagnostic
and failed induction with the same premature marker. Next inspect corrected
run49174635414 and the dedicated SPI and BITSYNC jobs. Phase 4 remains 3/9.

Status reset follow-up49174635363. Both XML inventories, overlay sources and
exact native counters reviewed. Two additional falling directions on reset
bring the full-pin gap count to seven. Chip remains 1,259. Phase 4 stays 3/9.
Next check the collision path, corrected admission and SPI rate evidence.

December 13 UTC — Tested a separate linked TX/RX arbitration fixture on
7c75db9e. All eight model cases passed including 28 measured 50-clock
pre-loss intervals and retry checks. Added isolated native replay. Verified
both SPI 49174635547 XML results, source manifests and four captures per
simulator. No box changed (3/9). Next inspect admission 49174635414,
native loss timing and the longer flash read sequence.

December 13 UTC — Prepared two isolated depth-260 negative controls for
cold read admission. Source generation identified the intended SRAM and TX
assertions at lines 1343 and 1349. Extended SPI half-period 32 with four
12-byte reads per starting delay. Preparation and repo audit passed.
Cloud results pending including fast loss 49175830543. No gate changed.

December 13 UTC — Rebuilt all three admission tasks from 49174635414,
verified saved configurations and source snapshots, and decoded the cover.
Added 336 native pause replays through NACK and STOP, all passing. The
13 focused next-command and second-read helper tests passed. No gate
changed. Next verify controls 49175969079 and compose the arbitrary-pause
suffix using the reviewed SRAM rotation conditions.

December 16 UTC — Verified all nine workflows on c1b30606 passed. Reviewed
both assertion failures and VCD hashes in 49175969079 against the admission
source. Checked 49175830543 and 49175968963 XML and timing evidence on both
simulators. Functional runs 49139185949 and 49163258475 succeeded, with
partial artifact review. Updated the handoff, proof map, claims, phase
summary, matrix and readiness reports. No boxes changed (3/9). Next prove
the arbitrary-pause cold read through STOP and finish coverage review.
