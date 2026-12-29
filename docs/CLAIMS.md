# TRIPWIRE claims and evidence

The README is about version 1.2. Its claims are in [the section about that chip](#claims-added-on-2026-12-29-the-v12-chip). Claims about older chips
stay in the other sections, with the version they belong to.

For current results, start with [the baseline](BASELINE.md), [main qualification receipt](reports/phase3_main_official_green_47246278170.json), [formal acceptance table](#phase-3-formal-gate-audit) and [compiler gate evidence](#phase-3-compiler-gate-evidence). Earlier rows retain their named experiment/model scope and do not become whole-chip or silicon claims. This ledger keeps details; the [evidence index](reports/README.md) is the reading guide.

**Current qualification:** claim 28 and [the baseline](BASELINE.md) supersede the pending official-integration status of earlier experimental claims. Earlier rows describe the artifact and date named in each row, not additional present-day blockers.

Every claim made in the README or the submission, with its evidence and blind spot.
Evidence status is one of: **proven unbounded**, **proven bounded (depth N)**, **tested**, **simulated only**, **not yet verified**.

Never claim: zero latency, sub-ns timing, USB/Ethernet support, tests of our own silicon, or "formally verified" without naming the property and its bound.

| # | Claim | Evidence (check ID, run, file) | Status | Blind spot |
|---|---|---|---|---|
| 1 | The chip RTL runs `programs/uart.trw`, `spi_controller.trw` and `i2c_controller.trw` loaded through its SPI host link: UART TX at 9600, 115200 and 1 Mbaud, UART RX at 115200 and 460800 baud with framing errors reported, SPI controller mode 0 at 1, 5 and 8.3 MHz, I2C controller at 100 kHz, ~400 kHz and 1 MHz with clock stretching (up to longer than an SCL period), NACK and repeated START | L3 on `trw_chip` through the pins (`test_internal/chip/test_l3.py`), each against a reference model (`tools/protomodels`) **and** sigrok's decoder; RTL and the Yosys gate-level netlist (TT Icarus 13), 2026-09-27, local runs (WORKLOG) | simulated only | Matching R4 hardened netlist passed the required four cases in run 36952644578 and expanded 22-case suite in run 37144286224 (GDS 36799356107, candidate 3393eea); no hardware or slow-corner timing closure. Main TT top is not switched (D-047). These legacy programs omit UART parity, SPI modes 1–3/16-bit and I2C arbitration loss (D-048). Separate Phase 4 firmware has its own evidence below; it does not change this historical result. Continuous UART RX above ~890 kbaud overruns (see Known limits) |

| 2 | The expanded22-case L3 protocol suite passes on the SRAM-buffer trial's final routed netlist | [Run37499559483](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/37499559483); downloaded JUnit22cases/0failures/0errors/0skips; scenarios in `test_internal/chip/test_l3.py` | simulated only | Specific scenarios, not exhaustive conformance or simultaneous operation; no SDF, silicon or timing-closure claim |
| 3 | The SRAM-buffer2/4 trial has extracted slow setup WS−1.385050335848ns and positive hold WS at all three measured corners | [Extracted diagnostic37499559422](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/37499559422), after route37490897034; PHASE2_INDEPENDENT_TIMING_SCREENS.md | tested | Still fails setup; split diagnostic is not official complete GDS signoff; applies to this exact2/4 physical trial, not frozen3/6 |
| 4 | Isolated bs-resync rewrite preserves bit-clock-module behavior under the stated equivalence proof and improves the targeted ideal-wire mapped-delay probe |893module-equivalence points, equiv_simple plus induction closing at step1 withseq2 cap;21unit tests,5chip tests,2048L2 clocks; PHASE2_TIMING_PROTOTYPES.md | tested | Not whole-chip formal proof; local13.808641→10.669182ns delay is not extracted WNS and physical screen remains pending |

| 5 | The event-late 2/4 trial with 150 ps repair has extracted fast hold +0.067033714 ns but slow setup −0.389409405 ns | [Extraction 37566926240](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/37566926240), routing37559740009; PHASE2_EVENT_HOLD_HEADROOM.md | tested | Fails setup; split diagnostic, not official GDS closure |
| 6 | That repaired netlist passes the expanded 22-case protocol suite | [Routed GL 37566926287](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/37566926287), actual log22PASS/0FAIL/0SKIP | simulated only | No SDF or silicon evidence; specific protocol scenarios, not exhaustive conformance |
| 7 | Isolated late-selection RX timer arithmetic preserves trw_pin_rx under the named module-equivalence proof at FRAC4/8 | Yosys equiv_simple and equiv_induct with seq2 cap, equiv_status -assert; /tmp/rx-timer-late-20261006 and PHASE2_RX_TIMER_LATE.md | tested | Module proof, not whole-chip formal verification; mapped delay gains have substantial area cost and no routed timing evidence |

| 8 | The residual three-cell2/4 checkpoint has nonnegative extracted setup WS at all three measured corners and minimum hold+0.062788609ns, and passes22/22 routed protocol tests | Extraction37844735445 after routing37837038264; GL37844735520; PHASE2_EXTRACTED_TIMING_MARGIN.md | tested | Global setupWS0 includes latch time borrowing; electrical checks still report slew/cap violations; not official clean-build signoff, SDF simulation or hardware evidence |
| 9 | The same extracted checkpoint tolerates a clock-period reduction from20ns to19.85ns in the local all-corner STA sweep |21 STA processes; all six20ns baseline metrics match CI within1e-6ns; PHASE2_EXTRACTED_TIMING_MARGIN.md | tested | Fixed parasitics and constraints, not a new physical build or a universal150ps per-path margin; slow setup fails at19.75ns |

| 10 | The full 2/4 event-late checkpoint passes extracted setup/hold and electrical gates at 20 ns across the three measured corners, with zero final route DRC and antenna violations | [Route/extraction 38784492656](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/38784492656); final netlist SHA ac646d7424b75d53d61c5726dac5a83780753dd397e4b2b45c1a90b11ed8221d; PHASE2_CLEAN_EXTRACTED_BASELINE.md | tested | Setup WS 0 is not positive global setup margin. Checkpoint ECO experiment, not official clean-build GDS/LVS/precheck. Exact-byte protocol GL [38796998628](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/38796998628) passes 22/22 exercised cases; no exhaustive conformance, SDF or silicon claim |

| 11 | Isolated unit-local configuration staging preserves the checked configuration behavior and passes the 22-case RTL protocol suite | Clocked-host sequential module equivalence for basic/full × latch/flop builds (403/385/445/399 points, induction cap6), 10400 phase comparisons per build; full Verilator22/22, no skips, 2026-10-20; [PHASE2_CFG_STAGING.md](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/reports/PHASE2_CFG_STAGING.md) | tested | Proof assumes actual same-clock registered host drive; not arbitrary asynchronous inputs or whole-chip formal. Specific simulated protocol cases only, no SDF, routed timing, official GDS or silicon evidence |
| 12 | That isolated trial reduces locally mapped U0 staging-bit4 latch loads from153to22, with64more flops and about1.258% more standard-cell area | Paired frozen event-late baseline/trial Yosys flatten/dfflibmap/ABC with the same typical CMOS5L library, macro unchanged; mapping_comparison.json and stat files in /tmp/tripwire-cfg-staging-verified-20261020; [PHASE2_CFG_STAGING.md](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/reports/PHASE2_CFG_STAGING.md) | tested | Local mapping differs from native LibreLane synthesis. Native screen39378465307 fails slew reserves and the independently checked setup guard. No extracted timing, route overflow or total die-area improvement is established |

| 13 | The isolated resync/event plus unit-local staging combination passes the checked module equivalence, phase and 22-case RTL protocol regressions | 892bit-clock proof points, four registered-host configuration proofs (403/385/445/399), 10400phase comparisons per build;60full-pin/5chip tests,2048L2clocks; Verilator22/22 no skips in207.42s; [PHASE2_CFG_STAGING.md](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/reports/PHASE2_CFG_STAGING.md#exact-netlist-diagnosis-and-composed-follow-up) | tested | Named module proofs with host-drive scope, not whole-chip formal; simulated cases only. Native screen39458833532 measures+2.531ns slow capture and+116ps fast hold but fails setup/slew reserves; no routed or official GDS clearance |

| 14 | Isolated TX cursor late selection passes the checked arithmetic and protocol regressions and improves one local ideal-wire timing metric | 511module equivalence points;60pin/5chip tests,2048L2clocks,22/22expanded Verilator protocol cases without skips; paired mapping saves85cells/0.097% standard-cell area; slow-library input→cursor D12.693307→11.702561ns; [PHASE2_ARITHMETIC_FOLLOWUPS.md](https://github.com/Kanishk234/protocol-emulator-asic/blob/9b440582c489b228f8306a137f3a722bdfa8ed2a/docs/reports/PHASE2_ARITHMETIC_FOLLOWUPS.md) | tested | Module/default-parameter proof and simulated cases, not whole-chip formal or exhaustive conformance. Ideal-wire local timing, not extracted or official closure; no physical reserve pass yet |

| 15 | Isolated cached fabric selection preserves the checked port behavior and passes the22-case RTL protocol suite | For every legal N1..16: original→named-reference equivalence98points and reference→cached99..114points, induction cap4; wrong-enable mutation rejected;7fabric/5chip tests,2048L2clocks, Verilator22/22 no skips in348.97s; D-096 and source-hashed /tmp/tripwire-cached-port-select-20261020/cached_select_receipt.json | tested | Module proofs with reset/state correspondence, not whole-chip formal or pre-reset behavior. Local mapping adds52flops/0.898% standard-cell area; isolated ideal-wire timing is not physical or official closure. Native screen pending |

| 16 | The clean-reproduced full2/4/U0-full/SRAM experimental candidate passes measured extracted timing/electrical/routing/antenna gates, final22-case protocol replay, LVS and unchanged Tiny Tapeout precheck on its exact GDS | Route39868597887; final GL39880054906 XML22/22/0skips; LVS39883160399; precheck39890538270 XML9/9 including SG13CMOS5L DRC; PHASE2_PASSING_ROUTE_INTEGRATION.md | tested | Specific experimental artifact, not main official GDS workflow/Phase2 completion. SetupWS0 is not positive global margin; no SDF/silicon/exhaustive protocol claim. Raw Magic diagnostic39883160399 remains failed on recorded macro-contained markers; official continuous source/recipe integration unfinished |

The candidate in claim16 was subsequently reproduced end-to-end from fresh RTL without downloaded physical checkpoints in [39907035580](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/39907035580). Fresh extracted results reproduce setupWS0/fast hold+107.281ps, electrical0; GDS/LVS pass and unchanged TT precheck XML9/9 passes with0CMOS5L DRC items. This remains separate orchestration, not the main official GDS workflow. See PHASE2_PASSING_ROUTE_INTEGRATION.md for artifact hashes and the main-integration gap.

| 17 | Isolated lane arbitration preselection preserves the checked default-AW9 lane behavior and shortens one local mapped SRAM-input cone without new state | 2157whole-lane/ALU equivalence points, induction sequence cap2; one-step winner contract and wrong-urgent mutant rejection;6lane/4top/5chip tests,22/22protocolcases no skips with offline sigrok,and full-design lint; late_arbitration_evidence.json and replay helper | tested | Named module equivalence, not whole-chip formal, four-state pre-reset behavior or routed timing. Gate levels25→14are unweighted local mapped counts, not slack; area adds4213.188um²per lane in that mapping. Simulated protocol cases only; physical40723256006fails setup/hold/electrical/antenna/overflow; no Phase2/official GDS claim |

| 18 | Isolated shared-data priority preselection preserves the checked default-AW9lane behavior and reduces one local mapped SRAM-input logic depth with small mapped overhead | 2169whole-lane/ALU equivalence points,induction sequencecap2; one-step winner contract and wrong-urgent mutant rejection;6lane/4top/5chip tests,22/22Icarus protocol cases with0skips,and strict lint; shared_priority_evidence.json | tested | Named module equivalence,not whole-chip formal or physical timing. Localunweighteddepth25→18and+16cells/+206.766um²perlaneare comparative mapping only. Simulated protocol cases only. Physical40779354529passes setup/50psfast hold/electrical/overflow but fails five antenna nets; setupWS0does not establish positive reserve. No Phase2/official GDS claim |

| 19 | Coarse host configuration-address predecode preserves the checked write interface and configuration visibility | config_word_select_evidence.json: SPI139/host924or942equivalence points (sequence cap2),four full/lean latch/flop phase contracts (induction up to16),wrong-selector negative controls;7host/4top/5chip/22protocol RTL tests and strict lint | tested | Named module/property proofs,not whole-chip formal or pre-reset four-state equivalence. Exercised RTL protocol cases,not exhaustive conformance,SDF or silicon. Six additional mapped flops; local area varies with mapping order and does not establish routed area/timing/antenna closure. Physical41506944920fails fast hold(−22.3809ps),three antenna nets and7overflow; no qualifying physical/official result |

D-138 is a prepared physical diagnostic, not a new passing-design claim. Its source matches claim18/reference40779354529. Native minimum-buffer settings and170 guard checks do not establish timing or antenna closure; see minimum_buffer_evidence.json. Clock-spacing41532160370 timed out before final qualification. Minimum-buffer41569397169 completes with setupWS0all corners,fast hold144.394ps,electrical0,overflow0,but four antenna failures; see minimum_buffer_result.json. No qualifying screen or extracted/official result follows from this.

| 20 | Native net/instance protection preserves the tested tiny relay connection under20µmwire repair that splits the unprotected control |41684924544;protected_endpoint/result_41684924544.json;independent final-netlist/raw-metric checks | tested | Tiny stock-flow feasibility only. Both cases antenna-clean;does not establish diode efficacy on failing antennas,all-corner/extracted timing,full-design screen or official GDS closure |

| 21 | The isolated constant-bank root-clock storage prototype preserves the checked slot-module behavior and passes the matched22-case RTL protocol suite | slot_root_storage/evidence.json; verify_slot_root_storage.py:768ASIC/752FPGA equivalence points, inductioncap6; mapped IHP-cell3125cycle/12288phase replay and wrong-reset negative control; XMLSHA880b91a24b74fcdc4e9d160948338da8f1d5249c9895d58cde6b4d0e8e16db79 | tested | Prototype only; no whole-chip formal, final routed GL, extracted timing, silicon or official GDS closure. Isolated mapped area is not final physical area. |

| 22 | Candidate43390348317 passes the checked million-clock RTL/model scenario and chip/SRAM RTL tests | Source258186504e4b9f73d2711067e456494def705d2b; pending_drop_polarity/parallel_verification.json binds RTL and XML hashes:1,000,000clocks/zero divergences,6/6chip/SRAM checks | tested | Two lanes/four units/U0full. One deterministic scenario; not exhaustive, refreshed mutation, final GL, silicon, extracted timing or official GDS evidence. |

| 23 | The same checkpoint has positive measured GRT-estimated setup reserve at functional flop/output endpoints | Native read-only audit43629200280: fast12.527966ns/typ8.897943ns/slow2.533495ns,2414flops/24outputs; source view hashes unchanged and ordinary metrics reproduced | tested | Estimated routing only; ordinary latch/all-endpoint checks retained. AggregateWS0 remains clamped. Does not establish extracted timing, antenna/DRC closure or Phase2 completion. |

| 24 | Exact pad-owner candidate passes the checked million-clock scenario, both injection controls and required RTL decoder cases | pad_owner_or/parallel_verification.json binds source and XML hashes:1,000,000clocks/zero divergences; priority/cursor faults detected99/326; four UART/SPI/I2C cases pass with real sigrok | tested | Two lanes/four units/U0full; deterministic RTL evidence, not whole-chip formal, final routed GL, stock-constrained extracted closure or official GDS.18unselected cases in targeted decoder run are not credited. |

| 25 | Same-edge engine output materialization improves the matched ideal-wire timing frontier and passes the checked RTL behaviors | level_cache/candidate.json: slow setup6.125→6.510ns, measured IDLE-launch6.801030→8.817179ns, +0.18% cell area/+4flops; scoped engine proofs/mutants,5two-phase chip comparisons,22/22protocol cases | tested | ASIC root-clock IDLE contract; optional sigrok disabled in expanded suite. Not whole-chip formal, FPGA fallback qualification, native physical or official GDS closure. |

| 26 | The configured native8x4 full2-lane/4-unit candidate passes the current pre-route gates | Screen44017640255/e04f800: slow functional setup+2.784036ns, stock fast hold+.102192ns, fresh antenna/electrical0; source/view/netlist/engine checks and independent artifact review pass | tested | Supported final-antenna project config, not unmodified Classic ordering. Routing evidence: preceding full-route overflow0plus congestion-prohibited native incremental repair. Not extracted timing, routed protocol replay, main adoption, official GDS/precheck, silicon or Phase2 completion. |

| 27 | The exact qualified candidate passes detailed routing and stock-constrained extracted timing/physical gates | Workflow44031468510/c5824b6: fresh route DRC0; extracted functional slow setup+0.163304ns, fast hold+.150773287ns at0.25ns uncertainty, timing/electrical/antenna violations0; extracted_result_44031468510.json | tested | Ordinary aggregate setupWS0remains distinct from positive functional reserve. Independent routed artifact review passes; full routed protocol replay passes44123392388; main integration is D-184; official GDS-precheck still pending; no silicon or Phase2 completion claim. |

| 28 | The integrated full design passes the unchanged official Tiny Tapeout workflow | 44189196098/e19556e: GDS,precheck10of10,GL3of3,viewer success; required main CI green; final artifact review confirms routing/KLayout/LVS/antenna0, all-corner timing/electrical0, fast hold+0.150773ns; exact officialNL matches22-case replay44123392388 | tested | D-185explicitly waives unsupported SRAM MagicDRC/abstract-overlap gates;10known raw markers remain. Ordinary setupWS0is distinct from+0.163304nsactual slow functional reserve on matching physical data. No silicon claim; Current L2 passes1,000,000clocks/0divergences with both injected faults detected; closure CI7f3ae9a is all green and Phase2exit criteria pass. |

## Known limits (state them wherever the related claim appears)


- **Host link throughput.** At SCK = clk/8 (the §9 limit) one HOST_OUT read (status and data in one transaction) takes ~560 clocks, so the host drains at most ~89K tokens/s at 50 MHz. A program that turns every received byte into a HOST_OUT token overruns its pin unit (§4.5: the new token is dropped and OVERRUN set) when bytes arrive faster than that: continuous UART RX above ~890 kbaud (a byte every ~560 clocks). An earlier version of this line said 460 kbaud, which was wrong. Found by L3 on the RTL, 2026-09-27. Faster streams need buffering in firmware (a lane or SRAM ring) or a faster host clock.


## Phase 3 firmware evidence

| ID | Claim | Evidence | Status | Limits |
|---|---|---|---|---|
| 29 | The existing qualified chip runs SRAM-backed I2C memory firmware in the exercised 400 kHz and 1 MHz scenarios | [Milestone report](reports/PHASE3_I2C_MEMORY.md), phase3_i2c_ack_revalidation.json: 24 focused model/controller/oracle checks included in 360 model/compiler regressions; RTL and exact official NL each pass all three profiles with required sigrok; corrected conservative sampled ACK setup bounds 620/220/340 ns | simulated only | No new hardware/GDS/timing claim; volatile immediate writes, not full 24xx02 or electrical conformance. Mid-byte aborts, compiler-derived ACK bound and silicon testing remain unqualified; subsequent independent peer evidence is claim 30. |
| 30 | The SRAM-backed I2C memory firmware interoperates with an independent third-party RTL controller | [Peer report](reports/PHASE3_I2C_PEER.md), phase3_i2c_peer_result.json: pinned MIT controller a65be404; Verilator/Icarus and exact official NL each pass both profiles, including measured 1 MHz, required sigrok, readback, wrap and wrong-address NACKs | simulated only | Testbench-only peer; no new ASIC protocol block or physical result. Not exhaustive protocol/electrical conformance, compiler-bound proof or silicon testing. |
| 31 | Separate guarded I2C memory firmware recovers the exercised interrupted-transfer cases using existing hardware | [Guard report](reports/PHASE3_I2C_GUARD.md), phase3_i2c_guard_result.json: 190 guarded model recovery cases, RTL and exact official-netlist timing/recovery plus independent RTL-peer interoperability | simulated only | Uses U0 + U1 and reserves uo7; original one-unit example unchanged. Finite coverage, not full conformance; compiler reaction bound and silicon testing remain open. |
| 32 | Compiler reports conditional local urgent-slot selection using encoded readiness and both scheduler modes | [Selection report](reports/PHASE3_REACTION_SELECTION.md), phase3_reaction_selection_result.json: 24 focused checks, 10,000 independent-model snapshots, 597 full-suite tests; all 22 firmware images unchanged | static analysis, finite cross-checks | Assumes readiness at one eligible EVAL; possible competitors remain unknown delay. No end-to-end pin clock bound, liveness/deadlock certificate, L6-FUZZ completion or formal proof. |
| 33 | Opt-in compiler contracts bound memory ACK token submission at 4 clocks for address and 2 for write data | [Token-bound report](reports/PHASE3_ACK_TOKEN_BOUND.md), phase3_ack_token_bound_result.json: 2,080 cases across both programs, 6,240 independent model runs, Icarus/Verilator exact lane checks, 636 full Python tests | conditional bounded checking | From an already visible lane input token to a visible output token, with idle initial pipeline, free outputs and no new arrivals. Not a pin-to-pin bound, full ACK deadline, formal proof or whole-program deadlock certificate. |
| 34 | Conditional linked-edge composition gives 8/6 clocks to arm address/write ACKs on the unchanged memory firmware | [Edge-budget report](reports/PHASE3_ACK_EDGE_BUDGET.md), phase3_ack_edge_budget_result.json: 716 Python tests, 1,120 model ACK paths, 350 internal ACK checks per RTL simulator and 40 exact-official-netlist port checks | conditional budget plus finite observations | Assumes documented entry, queue, selection and arrival premises and 20 ns profile clock. General environment invariants are not proved. Port-only netlist checks do not inspect internal premises; no SDF, analog, silicon, WNS or Phase 3 completion claim. |
| 35 | Straight-line memory routines have conditional service envelopes of 19/51/31 clocks for refresh/store/read-advance | [Service report](reports/PHASE3_MEMORY_SERVICE.md), phase3_memory_service_result.json: 6,144 model runs and 96 actual lane/SRAM RTL cases per simulator; access counts checked | conditional architecture-derived bound plus finite cross-checks | Requires a running lane with one SRAM slot per four clocks and no selected reflex actions or host/configuration writes. Corrects the old 48-clock store report. No universal arrival/queue, delimiter-interference, formal, physical timing or Phase 3 completion claim. |
| 36 | An explicit two-reflex interference budget gives a 59-clock memory-store envelope | [Delimiter report](reports/PHASE3_DELIMITER_SERVICE.md), phase3_delimiter_service_result.json: 1,616 model and 1,616 cases per RTL simulator; observed store maximum52clocks; model guard/multicast checks and blocked-consumer negative control | conditional service plus finite cross-checks | The two-action budget is an assumption, not a proved external arrival count. Guard settling is measured only in the model from an internal published command. No unconditional pin deadline, new physical result, formal proof or Phase3completion claim. |
| 37 | The guarded I2C memory showcase meets its finite 400kHz/1MHz demonstration and compiler-matched ACK checkpoint | [Deadline evidence](reports/PHASE3_I2C_DEADLINE_EVIDENCE.md), phase3_i2c_deadline_evidence.json: 828 Python tests, 198 wire/service workloads, 1,586 matched delimiters, 2,354 completed routines; prior matching-image RTL/netlist ACK receipts linked | finite tested workloads plus conditional compiler bounds | New wire-to-guard metrics are model-only: at most26clocks and at least12clocks before the next first SCL rise. Original one-unit recovery gap remains outside the guarded claim. Volatile immediate-write memory, not full EEPROM/NVM, analog, universal arrival/deadlock, formal, new physical signoff or Phase3completion claim. |
| 38 | A firmware SPI memory window serves READ/FAST_READ at the tested 250/333/500kHz rates | [SPI memory report](reports/PHASE3_SPI_MEMORY.md), phase3_spi_memory_result.json: 939 Python tests plus final four-phase checks; Icarus/Verilator/exact-official-netlist each2of2; 12 complete reads and22abort/recovery pairs per simulator/artifact; independent spi/spiflash decoding | finite functional simulation | Mode0, 256-byte volatile aliased window, documented CS timing; selected header/dummy MISO unspecified. No program/erase/ID/status/NVM, full flash-device, analog, exact maximum frequency, new physical signoff, exhaustive recovery or Phase3completion claim. |
| 39 | Firmware 1-Wire profiles perform real standard-speed overdrive entry, faster ROM reads and standard exit | [Overdrive report](reports/PHASE3_ONEWIRE_OVERDRIVE.md), phase3_onewire_overdrive_result.json: 952 Python tests; model and Icarus/Verilator/exact-official-netlist each2of2; byte-identical transition captures, independent decode and four presence corners | finite functional simulation and sampled timing checks | Single-peer ROM-layer subset with idle host reconfiguration; original standard image retained. One specifically audited stock decoder recovery warning remains with raw-edge and synthetic-control evidence. No DS18B20-overdrive, EEPROM-function, multidrop, parasite-power, analog, silicon, new physical signoff or Phase3completion claim. |


| 40 | Existing PS/2 firmware rejects tested framing/parity faults and recovers on the following clock-complete frame; raw captures independently decode without recorder-only edges | [PS/2 evidence](reports/PHASE3_PS2_FRAMING.md), phase3_ps2_framing_result.json; 144 model scenarios/288 frames, full Python1117pass; three selected chip cases pass on Icarus/Verilator/exact official netlist44189196098 | tested | All eight start/parity/stop fault combinations at three model rates; sixteen chip frames at fastest tested rate. Sigrok validates valid-start prefix and legacy RX; raw oracle classifies malformed starts. No arbitrary lost/extra clocks, partial-frame recovery, analog, SDF, silicon or Phase3completion claim. |


| 41 | Existing hardware multicasts validated UART RX to host capture and a second-lane valid-byte echo | [UART multicast evidence](reports/PHASE3_UART_MULTICAST.md), phase3_uart_multicast_result.json; eight model tests and both profiles on Icarus, Verilator and exact official netlist44189196098, zero selected failures/skips | tested | 115200/460800baud; both blocking consumers must be serviced. Three malformed stop frames per chip profile produce raw ERR tokens and no echo. Sustained no-host-service model workload overruns RX as expected. No on-chip SRAM recorder, sustained1Mbaudcapture, arbitrary malformed-line recovery, analog, SDF, silicon or Phase3completion claim. |


| 42 | Three complete real-device recordings decode identically to sigrok when replayed on the unchanged qualified hardware | [Recorded-capture report](reports/PHASE3_RECORDED_CAPTURES.md), phase3_recorded_captures_result.json; original SR hashes pinned, model/Icarus/Verilator/exact official netlist3/3PASS; Python1145PASS | tested | STM32 UART42bytes, PCA9571 I2C one access with address/data/ACK/START/STOP, CC1101 SPI five MOSI bytes. Digital samples preserved with less than20nsedge quantization; SPI uses bounded64-word SRAM capture. No real TRIPWIRE hardware test, analog validation, arbitrary traffic, full archive or Phase3completion claim. |


| 43 | Adding an unserviced tap leaves the tested UART/SPI/I2C blocking paths unchanged | [L4-TAP report](reports/PHASE3_METAMORPHIC_TAP.md), phase3_metamorphic_tap_result.json; 16modelpairs/517960comparedclocks, three blocking negatives; Icarus/Verilator/exact official netlist3/3PASS; Python1164PASS | tested | Finite workloads; model checks every active-path clock, RTL/gates compare protocol traces and transaction-observed host delivery. Tap drops6/5/30in chip cases; its own drops/IRQ change intentionally. No unbounded isolation, whole-chip formal, SDF, silicon, full L4 or Phase3completion claim. |


| 44 | Two-lane UART/SPI/I2C pad loopbacks preserve the tested byte stream with deterministic inter-frame idle insertion | [LOOP/IDLE evidence](reports/PHASE3_METAMORPHIC_LOOP_IDLE.md), phase3_metamorphic_loop_idle_result.json; 24modelruns/eightprofiles/192roundtrips plus three disconnected negatives; both RTL simulators/exact official netlist3/3PASS; Python1175PASS | tested | Test-only firmware fits existing2lanes/4units; baseline/idle images identical. Independent UART TX/RX, SPI MOSI/MISO and I2C write/read decoding; actual later frame starts move. Finite data/rate/idle profiles only; no silicon/analog, timing-signoff change, full L4 or Phase3completion claim. |


| 45 | Declared fast-path lane/unit permutations preserve tested UART/SPI-controller/I2C-target sampled traces and host observations | [PERM evidence](reports/PHASE3_METAMORPHIC_PERM.md), phase3_metamorphic_perm_result.json;24modelcomparisons/753633clocks plus three wrong-owner negatives; both RTL simulators/exact official netlist3/3PASS; Python1187PASS | tested | One declared unit permutation and L0→L1 move, separately/together; finite profiles. Unaligned SRAM-backed I2C controller is a retained counterexample, not included in the positive claim. This receipt's aligned phase diagnostic is model-only/native; subsequent hardware qualification is claim46. D-191wording approved; no unrestrictedPERM, physical-delay equality, formal, SDF, silicon, fullL4 or Phase3completion claim. |


| 46 | The finite D-191scoped L4 suite passes all five relations for the named UART/SPI/I2C profiles | [SCALE/native phase](reports/PHASE3_METAMORPHIC_SCALE_PHASE.md), phase3_metamorphic_scale_phase_result.json plus linked LOOP/IDLE/TAP/PERM receipts; eight SCALEpairs/815intervals; both RTL simulators/exact official netlist4/4PASS; Python1198PASS | tested | Declared exactly representable clock/bit intervals only; fixed latency and host/interburst timing separate. Actual pre-load clock and host TIME verify native routine grant phase; unaligned counterexample retained. Finite modes/rates/seeds/mappings, no whole-waveform2x, arbitrary unaligned invariance, analog, silicon, whole-chip formal or Phase3completion claim. |

| 47 | Native channel composition preserves outstanding blocking tokens/order and isolates taps under static configuration | [Channel formal evidence](reports/PHASE3_FORMAL_CHANNELS.md), phase3_formal_channels_result.json; three ABC PDR unbounded proofs PASS; Z3 depth40 covers reached14/15/16; five RTL mutations rejected with VCD witnesses | proved (scoped) | One HOST_IN producer/four blocking consumers; initial reset then static accept-all configuration. Exactly-once safety and common generation order; eventual consumption requires readiness, with next-clock progress proved separately for always-ready consumers. Paired four-tap composition proves noninterference for this route. No runtime reconfiguration, all-route coverage, whole-chip proof or aggregate Phase3formal completion. |

| 48 | Native pin RX indicates blocked-completion overrun and preserves the existing producer token | [RX formal evidence](reports/PHASE3_FORMAL_PIN_RX.md), phase3_formal_pin_rx_result.json; ABC PDR unbounded PASS; depth20 covers at3/3/5; five mutations rejected with VCD witnesses | proved (scoped) | Default FRAC=8 RX plus native producer, symbolic inputs/configuration/release after initial reset. Covers RX overrun indication and accepted data, not sticky unit flags, BITSYNC merge, physical timing or full F-CHAN-4/Phase3completion. |

| 49 | Lean pin-unit sticky flag set/clear/restart priority and native RX merge hold under stated interface premises | [Pin-unit formal evidence](reports/PHASE3_FORMAL_PIN_UNIT.md), phase3_formal_pin_unit_result.json; two parameter-set ABC PDR unbounded proofs PASS, two depth16 cover tasks PASS, five faults rejected with witnesses | proved (scoped) | FULL=0 default and qualified cache parameters; static configuration, legal period, monotonic live and stable pending TX, configuration-derived cache inputs. Full/BITSYNC proof remains unresolved; native status-collision replay and configuration/command admission issue retained in report. No complete F-CHAN-4, whole-chip or Phase3completion claim. |

| 50 | Scratch status merge candidate retains or reports concurrent status intents in the tested scope | [Status merge evidence](reports/PHASE3_STATUS_MERGE_CANDIDATE.md), phase3_status_merge_candidate_result.json; two replays/64matrix combinations pass; three semantic faults rejected; Icarus and Verilator FULL1suites each60/60PASS; selected whole-chip Verilator55/55PASS | tested (candidate only) | D-192not adopted; existing pending register, no new state. Matrix forces intent boundaries and checks one transition, not unbounded whole-engine proof. Native loss-accounting defect retained; no main RTL change, area/routing/timing measurement or new official GDS claim. |

| 51 | D-192candidate status queue output/order/retention/loss and scoped full pin-unit integration pass unbounded proof | [Candidate formal evidence](reports/PHASE3_STATUS_MERGE_FORMAL.md), phase3_status_queue_formal_result.json and phase3_status_integration_formal_result.json; ABC PDR PASS for extracted cone and actual FULL1qualified-cache unit; bounded covers PASS; original-source and three semantic controls FAIL with witnesses | proved (candidate, scoped) | Initial reset; arbitrary intent/data boundary inputs for cone; static legal configuration and stated host/cache premises for integration. Actual-engine triple-status exclusion is asserted/proved, not assumed. Candidate only; no main adoption, whole-chip formal, reconfiguration, physical timing or Phase3completion claim. |

The original Phase 3 ACK oracle could retain an interrupted low interval. Its setup interpretation is superseded by `phase3_i2c_ack_revalidation.json`; original functional receipts and the independent peer evidence are retained. This correction does not change the qualified Phase 2 physical result or assert analog/pad timing.

Recovery evidence: 22 model cases and four representative RTL/official-netlist cases pass for the limited scenarios in [the recovery report](reports/PHASE3_I2C_RECOVERY.md), with receipt phase3_i2c_recovery_result.json. In the original one-unit program, completed-byte STOP-before-ACK recovery fails and remains explicitly outside that program’s passing claim; model and RTL tracing identify a stale pending ACK. No complete I2C recovery/conformance claim.

For the four-unit `trw_pins` RTL, pad owner readback and the pad's data and enable match an independent owner-selection model after an initial reset. The proof covers arbitrary subsequent writes, resets, pad assignments and unit outputs, including pin A priority over pin N and ignored host-pad owner writes. Local `formal/pad_ownership.sby` passed unbounded ABC PDR safety and reached both A and N drive covers within eight steps. This covers the pad mux portion of F-OWN-1. Open-drain behavior inside the pin unit is a separate obligation.

The open-drain portion of F-OWN-1 also passed locally. In `formal/pad_open_drain.sby`, a selected open-drain A output from the actual pin unit never drives the muxed pad high. Unbounded ABC PDR passed for both full and lean pin units, and each bounded cover reached an enabled open-drain pad. The wrapper allows arbitrary configuration and other unit outputs, assumes an initial reset, and checks only pad drive behavior. Pin N retains its specified push-pull behavior. Together with `formal/pad_ownership.sby`, this provides local F-OWN-1 evidence for the four-unit design.

The actual two-lane chip RTL advances through the four SRAM slots in order after reset. Lane 0, lane 1, and host memory enables are confined to slots 0, 1, and 3 respectively. Slot 2 is idle, and the SRAM command bundle matches the selected source in each occupied slot. Local `scripts/formal_sram_rotation.py` passed unbounded ABC PDR safety with symbolic SRAM read data. All four phases were reached at steps 2–5 in a depth-eight cover. This gives F-ROT-1 slot-routing evidence. It does not establish progress for work that has yet to produce an eligible request or SRAM data correctness.

The actual lane RTL passed unbounded ABC PDR checks of slot priority, urgent-slot arbitration against a ready routine, and handoff to EXEC (F-SCHED-1). The same proof covers the one-cycle pending-flag interlock and the committed ALU flag value (F-SCHED-2). It assumes initial reset and that a released token stays released until its producer changes sequence. A separate unbounded proof on the actual fabric and consumer ports establishes that premise for all nine producers, including arbitrary configuration writes. Bounded Z3 covers reached both arbitration outcomes, a same-flag clear/set overlap, and enabling a blocking subscriber on an already released token. All four tasks passed from a clean export of fd57f9b using `scripts/formal_scheduler.py`.

The F-DEC-1 field-slice check in `scripts/formal_decode.py` passed 52 Yosys SAT assertions over arbitrary 53-bit slot and 16-bit routine words. The harness extracts the actual lane declarations and compares them with independently generated YAML slices. A corrupted tag expression produced a counterexample. This covers bit extraction, including the routine class and subopcode fields. Execution semantics and opcode dispatch are outside this check.

The model campaign in `scripts/fuzz_tripc_pipeline.py` compiled 10,000 two-lane acyclic programs with seed 0x7a17 and replayed 29,819 tagged tokens at each of two scheduler cadences. Both cadences delivered the exact expected tag/data sequence and fired each stage once per token within the test window. Each lane had one urgent slot and the host sink was serviced. This is a finite cross-check of a restricted pipeline family and the compiler's local selection result. The compiler does not issue a general deadlock or overrun certificate for this campaign, so the L6-FUZZ exit gate remains open.

A 12-step Yosys SAT check in `scripts/formal_tx_cursor.py` covers one LEVEL or OE command after reset on the native pin TX RTL for both full and lean configurations. With LEVEL mode and prescaler encodings zero or one, the command can be issued on any of the first three active clocks and request zero to three ticks. The reference checks command acceptance, LATE, and the output update edge. A reference shifted by one clock produces a counterexample in both configurations. This is bounded F-PIN-1 evidence for a single action. Longer histories, other modes and an unbounded proof remain open.

The same runner checks a queued LEVEL followed by a held OE command over 14 steps. The OE command waits for the first action's due decision, then uses that action's cursor as its base. Both cached full and lean TX configurations passed for first delays of two or three ticks, second delays of zero to two ticks, and prescaler encodings zero or one. The one-edge-late second deadline was rejected in both configurations. This extends bounded coverage to a held command and simultaneous output updates.

The queued TX proof also covers a second LEVEL command targeting the same pad. A zero-delay second command suppresses the first command's output pulse when both are due on the same edge. A positive-delay second command allows the first level until the second deadline. Both full and lean variants passed at depth 14, and both shifted-deadline controls still failed.

An 18-step TX cursor check covers SYNC, GAP and LEVEL offered on consecutive active clocks. In both native pin-unit configurations it verifies that SYNC re-anchors the cursor, GAP advances it, and the output changes at the resulting deadline or at the earliest edge for a late command. It checks LATE for both zero-delay and nonzero-delay cases. The bounded scope covers zero to three ticks for each delay at prescaler encodings zero and one. Both one-edge-shifted controls were rejected.

The extracted native TX cursor arithmetic passes a combinational Yosys SAT check over the full quotient, delay and prescaler ranges. It checks signed delay subtraction, early/late classification, the underflow boundary, prescaler rollover and saturation. The remainder starts within its prescaler range, and an admitted delay must fit in the cursor. Moving the underflow boundary by one tick produced a counterexample. This is an arithmetic lemma for F-PIN-1. Complete sequential scheduling and admission proofs remain open.

The opt-in `tripc --channel-schedule` check was compared with the independent fabric model for 11,025 declared periodic schedules. The compiled graph has one unfiltered blocking consumer and one unserviced tap on the same producer. Every safe schedule agreed with the model over two combined schedule periods, and every failing schedule returned the same first overrun clock. This checks the compiled-binding adapter and the one-channel occupancy contract. Firmware-derived schedules, multichannel deadlock and the L6-FUZZ gate remain open.

The periodic pipeline checker models two blocking channels joined by one unconditional reflex, including output reservation at EVAL, load at EXEC and next-clock release. It agreed with the compiled `tripc` pipeline running in `tripsim` on safe occupancy and the first overrun clock across 882 declared rate/phase/cadence combinations. The schedules are supplied externally and the analysis is exposed as a library function. General graph deadlock and L6-FUZZ remain open.

The campaign in `scripts/fuzz_tripc_schedules.py` checks declared schedules on 10,000 randomized compiled forwarding programs using seed 0x21f0. It varies lane count and order, port mappings, constants, arrival and sink-service phases and both scheduler cadences. The model agreed on 4,754 safe schedules and 5,246 first overrun clocks. Safe results were replayed through one extra combined phase period. This covers host-to-host unconditional chains with explicit schedules. Firmware-derived service and the full compiler gate remain open.

The routed X-propagation preflight monitored all 2,418 `sg13cmos5l_dfrbpq_1` flop outputs and all pad outputs on official netlist 44189196098 (SHA-256 `537f41adee4320df81a0b7e907f011510cc578ab3c2a17105e00a80e0bacbcc9`). All remained known for 16 samples following a normal reset and UART firmware load, after 32 settling clocks. The Icarus 13 result XML SHA-256 is `5dc9cf94cb3110015648c87574894c7ba628d1b62f9495305095fb60bd699b04`. A separate scratch reset-only run had known pads and internal unknowns before initialization. The no-reset control had unknown pads. This finite local result covers the monitored flop type and one program; latch and SRAM state, other programs, and L8-XPROP CI coverage remain open.

The reproducible BITSYNC drive proof in `scripts/formal_pin_se0.py` establishes `se0_r -> drv` after an initial reset on both the qualified source and the staged SE0 candidate. The proof uses temporal induction with arbitrary subsequent inputs. A mutation that sets SE0 on release produces a counterexample within eight steps on both sources. This is scoped to the drive invariant. The queue checks use their separate harness and the physical candidate still requires extracted timing.

The routed X-propagation replay now also passes after normal SPI and I²C controller initialization on official netlist 44189196098. Both profiles write and read SRAM addresses 0 and 511 through the SPI host before firmware load. All three profiles pass 16 sampled clocks after the settling window with known pads and all 2,418 monitored flop outputs known. Icarus 13 result XML SHA-256 is `746eb1b70a76398e9e733cc057d2a5669caf6b26183f04f9cc60d9b8b8b35a37`. This covers the stated startup and SRAM access cases. General L8-XPROP CI coverage remains open.

The two-copy fabric check in `formal/fabric_isolation.sby` proves that arbitrary differences in L1's producer valid, sequence, load and payload inputs cannot change L0's input availability, head, configuration readback or drop counts when L0 selects only a pin producer or HOST_IN. The proof uses the actual fabric and port RTL, an initial reset, and otherwise shared inputs and configuration writes. ABC PDR passed unbounded, distinct peer data with an available L0 head was covered at step three, and allowing L0 to select L1 produced the expected counterexample. This checks the input boundary of F-ISO-1. SRAM sharing and whole-lane composition remain outside the proof.

The same fabric proof establishes that L0's two output release signals are invariant to differences in L1's consumer takes when L1 has no blocking subscription to L0. L1 may still tap L0. ABC PDR passed unbounded after initial reset, and the cover reached a held L0 output while L1 takes differed in step three. Permitting L1 to block on L0 produced a counterexample to output release equality.

The declared channel schedule checker also covers a single filtered blocking consumer when the input schedule supplies an explicit repeating `arrival_tags` sequence. In 1,600 schedules with two-tag sequences and varied arrival/service periods and phases, it agreed with the independent fabric model on safe occupancy or the first overrun clock. The check includes a rejected token's one clock of producer occupancy. Conditional firmware service and the general L6-FUZZ gate remain open.

The channel graph also reports tags accepted by a blocking lane input for which no loaded reflex slot can dequeue that tag. The check considers each encoded slot's readiness predicate and assumes the loaded slot and binding configuration. A model regression confirms an admitted EVENT holds HOST_IN when the only dequeuer requires DATA. Restricting the accept mask to DATA releases the producer instead. The warning is conditional on the producer actually emitting the tag and establishes no progress for tags with a possible dequeuer.

For a compiled lane producer with no CALL slots, the warning intersects the input's accept mask with an upper bound on that output's tags. Tests cover explicit output tags, guarded and unguarded preserved tags, and MKCTL's forced CTRL tag. External producers and lanes with CALL retain the conservative all-tags bound. The bound does not establish which compiled slots will fire.

The compiler can also identify accepted tags whose matching dequeue slots all require a lane STATE unreachable from reset. The state analysis includes every compiled reflex transition consistent with its state guard, assumes fixed slots and no host STATE writes, and treats all states as possible when a CALL is present. A model regression shows a held DATA token releases after a transition to the required state is added. Possible transitions in this analysis have no guarantee of firing.

The queued TX reference-clock proof now covers prescaler encodings zero to three at depth 24 for full and lean configurations, including repeated rollover of the prescaler remainder while two actions are queued. Each variant rejected the one-clock-late reference. The TX cursor is relative and has no absolute timestamp counter. The check covers the queued LEVEL/OE cases in the harness.

The compiler also warns when a token arriving in reset STATE prevents the transitions needed to enable its own dequeue. The model confirmed that DATA first holds the producer, while sending EVENT first advances the state and allows the subsequent DATA to drain. The check assumes fixed slots and bindings and no host STATE writes, and it treats a CALL as allowing all states.

A seeded compiler regression compared the accepted-tag stall diagnostic to the independent model on 1,000 compiled state chains with two to six states. It varied the held tag, transition guards, payload and scheduler cadence, and checked whether the head token drained. The warning and model agreed in every case, including both stalls and releases. This covers the generated single-input, no-routine programs; the general L6-FUZZ gate remains open.

The host slot decoder in `scripts/formal_host_slots.py` passed a combinational SAT check with arbitrary decoded write commands and lane RUN state. Each lane's slot write strobe matches the slot address, lane select, word alignment and halted-state predicate. Removing the RUN guard produces a counterexample. This covers the slot portion of F-HOST-1 at the decoded SPI boundary. The shared SRAM and pin configuration obligations remain open.

The single-action TX proof now runs for 28 steps and covers all prescaler
encodings from zero through seven, including the 24-clock requested delay
at the upper bound. Full and lean checks passed, and each rejected the
one-clock-late reference. Sequential action histories remain separately
bounded.

The randomized state-chain warning test now runs 1,000 cases directly
and another 1,000 through a forwarding lane, checking that the token
actually arrives at the receiving producer before comparing the warning
to the model. Both campaigns exercise stalls and releases. A second
10,000-program unconditional forwarding run at seed 0x5e0 agreed on
4,837 safe schedules and 5,163 first overruns. These remain scoped
results under declared inputs and service.

The consecutive SYNC, GAP, and LEVEL check now covers 29 steps and
prescaler encodings zero through three. Both full and lean passed for all
modeled delays (zero to three ticks per command) and rejected the
one-edge-late reference. The check remains bounded.

An unbounded induction check on native pin TX proves the pending record
cannot accept another timed action or change payload before it is due.
After a due event with no replacement, or after reset/restart, the record
is empty on the next clock. Both full and lean passed with arbitrary
inputs after an initial reset. Removing the admission guard produces a
counterexample in both variants. This proves queue safety for F-PIN-1.
The exact deadline and complete action execution remain separate checks.

A two-lane model regression drives periodic arrivals through a forwarding
reflex to a stateful consumer. In all six DATA-first schedules the
compiler's warned stall propagated upstream and the third arrival was
the first overrun. EVENT-first drained under the same periods and
cadences for the eight-arrival observation window.

The native TX pending check also proves registered LEVEL, OE, RXSET and
SAMPLE dispatch matches the due record and any immediate command for
arbitrary input histories after reset. When an immediate command and
a due record target the same dispatch type, the immediate payload wins.
Full and lean passed unbounded induction. Dropping queued SAMPLE
dispatch produced a counterexample in both configurations. The proof
covers dispatch signals and payloads. Exact due-clock arithmetic,
burst start and final pad effects retain separate obligations.

Native TX induction also proves an admitted immediate or due queued burst
sets the active record on the next edge, a due queued burst cannot be
replaced on that edge, and reset/restart clears activity. Both full and
lean passed after an initial reset. Suppressing the active update produced
a counterexample for both. Exact deadlines and burst waveform execution
remain separate obligations.

The recurring two-lane regression checks a consumer that returns to
IDLE after each DATA. Alternating EVENT and DATA drains for eight
arrivals at three periods and two scheduler cadences. Repeating EVENT,
DATA, DATA stalls on the extra DATA and overruns at arrival five across
the same six schedules.

Native TX induction also checks the registered OE effect and reset
default, and checks that a due LEVEL action updates the stored level and
clears echo when no higher-priority burst effect owns the edge. Full and
lean passed with arbitrary inputs after initial reset. Removing the OE
update caused a counterexample in both. Carrier-modulated pad behavior
and complete TX deadlines remain separate.

Native full TX induction proves the cached pad level matches the
registered logical level masked by the captured carrier state, with the
idle polarity supplied for the post-edge configuration. The lean output
check uses the live idle polarity. Removing the cached carrier mask
produced a counterexample. Exact carrier periods remain a separate
timing obligation.

The queued TX deadline model covers all second delays from zero through
three ticks at depth 29 with prescaler encodings zero through three.
Both full and lean configurations passed, including the longest
24-clock combined delay. The shifted-deadline controls failed as
expected.

The routine-unlock compiler regression also covers countdown branches
with one and four iterations. At both scheduler cadences a one-clock
arrival period overruns while the consumer is waiting. At a 64-clock
period the observed four arrivals drain. This is a finite model check
of the compiled programs.

A scratch check of the exact A-pad host RTL proved by induction that
LIVE remains set on the edge following an active clock with reset
deasserted, across arbitrary decoded host writes. A mutation that
clears LIVE on a halt command produced a counterexample. This
discharges the monotonic-LIVE premise of the candidate RX integration
proof between resets. Stable configuration and pending TX are still
interface premises.

Native fabric composition also proves that each of the four pin-unit
TX ports bound as a blocking, accept-all HOST_IN subscriber holds its
available tag and payload until taken after configuration. ABC PDR
passed unbounded and the bounded covers reached stall and drain.
Reset and reconfiguration remain outside the hold interval. Tap-mode
TX and other producer bindings remain outside this instance.

The declared channel schedule compiler check now supports multicast
with independently phased blocking subscribers and per-port tag
filters. Its first-overrun result matched the independent fabric for
1,000 schedules. The 10,000-program acyclic pipeline campaign also
checked that every ready urgent slot with a next-EVAL selection
guarantee fired on the eligible clock at both cadences. These results
cover the stated graph forms and supplied traffic/service schedules.

Mixed-tag pipeline fuzz ran 10,000 compiled programs at each cadence.
One to four disjoint urgent slots per lane use reversed priority order
across the two hops. All 30,005 tokens per cadence matched in tag,
payload and ordering. Every eligible ready slot fired and each slot's
observed count matched its tag traffic.

The pin TX fabric head proof also holds with independent static tag
filters on the four blocking HOST_IN receivers. ABC PDR passed the
unbounded stability property for each port, and bounded covers reached
an accepted held token at each port with filtering enabled.

The conditional routine-service envelope supports forward branches
whose targets stay inside the routine. It charges every encoded fetch
and data access, including skipped words, to upper-bound either path.
Taken and fall-through traces stayed within that bound at all four SRAM
rotation offsets. The same explicit no-interference premises apply.
Backward branches, loops and output waits still need other contracts.

The acyclic routine-service checker now charges the longest SRAM-access
path through forward branches and early RETs. Counts describe that
path, while the no-alias premise is retained if any encoded path
contains a store. Taken, fall-through and early-return model traces
met the bound at all four SRAM rotation offsets.

The routine-service analysis now uses only the taken edge for an
unconditional forward branch. Its conditional bound excludes the
skipped fetches and data accesses. A model regression met the tightened
bound at every SRAM rotation offset.

### Phase 3 formal gate audit

Main formal [47246278262](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278262) passed at adopted `aa4a243`. [The acceptance receipt](reports/phase3_main_formal_acceptance.json) binds the native source inputs, proof receipts and expected outcomes. This supersedes historical open-gate descriptions below for these required checks; it does not close final GDS/unit acceptance.

| Required checks | Accepted evidence and practical limits |
|---|---|
| F-CHAN-1–3 | Native unbounded PDR for delivery safety, common generation order and tap isolation under recorded static route premises. Progress requires readiness. Covers are bounded. |
| F-CHAN-4 | Native RX preservation/overrun plus full/lean production queue integration, unbounded PDR; bounded covers. Initial reset, static legal configuration/cache, monotonic live and stable pending TX premises. Dynamic reconfiguration is outside this composition. |
| F-SCHED-1–2 | Native unbounded priority/routine arbitration and pending-flag interlock; separate native fabric proof establishes the release-stability premise. Covers depth 8/12. |
| F-ROT-1 | Native unbounded two-lane SRAM slot routing with symbolic SRAM data; depth-8 cover. Not SRAM bit-cell correctness or requester progress before eligibility. |
| F-OWN-1 | Native unbounded pad ownership and full/lean open-drain composition, depth-8 covers. Digital drive controls only. |
| F-PIN-1 | Unbounded command/deadline cursor monitor composed with LEVEL/OE, SHIFT, PULSE, CLKGEN and carrier effects under accepted-transfer, stable-prescaler and stated mode/idle premises. Reset/restart may cancel. Finite depth 28/29 scenarios remain separate. Not dynamic reconfiguration or analog edge timing. |
| F-HOST-1 | Native shared/slot guard induction at 2×4 / 3×6, slot address SAT and source-extracted final lane-register write-effect SAT. Guard-removal controls rejected. Not a complete SPI transport proof. |
| F-DEC-1 | Combinational SAT over arbitrary words for 52 YAML-derived field-slice assertions, with corrupt-tag control. Not arbitrary firmware correctness. |

The compiled periodic forwarding campaign at seed `0x73b1` matched the
independent model across 10,000 one- or two-lane schedules. All 4,826
safe schedules delivered the accepted payload sequence in order through
a bounded drain under continued periodic host service. All 5,174
unsafe schedules matched the first-overrun clock. This evidence covers
unconditional forwarding under declared periodic traffic and service.

The periodic multicast cross-check also verifies each blocking subscriber's
ordered delivery for every safe case in the 4,000-schedule matrix. A separate
seeded model regression ran 128 compiled two-lane programs at all four
SRAM rotation start offsets. Both lanes launched together, independently
read distinct SRAM words and finished within their reported conditional
bounds. These cases cover straight-line ADD/LD/RET routines under the stated
service premises.

The native TX pending-clock check proves by induction, for full and lean
units after initial reset with a stable prescaler, that a queued action
retains a valid negative cursor until due and advances by exactly one
clock while pending. The action is due at quotient −1 and the final
prescale remainder. A frozen-quotient mutation produced a counterexample
in both configurations. This is a countdown proof for an already queued
action, with reset/restart allowed to cancel it. The complete F-PIN-1
admission-to-effect proof remains open.

The mixed compiler/model regression combines filtered input, periodic
host-output backpressure and SRAM routine service. It rejects whole-graph
certification outside the pipeline analyzer's scope, checks accepted
payload delivery and an overloaded schedule, and verifies the routine
bound at every rotation offset under the native cadence. The alternate
two-clock EVAL cadence is checked for completion and delivery only.

### Phase 3 compiler gate evidence

For declared fixed-rate traffic, the compiler checks channel occupancy,
including multicast with separately serviced blocking subscribers, and
host-to-host forwarding chains with optional input tag filtering.
Bindings must establish an exclusive blocking chain. An independent
lane can use SRAM alongside that chain. The schedule result only covers
the named chain. The graph report flags blocking cycles, accepted tags
without a reachable drain, and unclassified service. The compiler gives
conditional bounds for eligible reactions and supported SRAM routines.

L6-FUZZ used `scripts/fuzz_tripc_schedules.py --programs 10000 --seed 0x73b2`.
All 6,481 safe schedules delivered their projected payload sequence in
order. All 3,519 overruns matched the independent chip model's first
failed load. The separate 10,000 mixed-tag pipeline campaign checked
eligible EVAL bounds in both scheduling modes. The 4,000 multicast
schedules and the simultaneous and mixed SRAM service regressions
cover the stated additional premises. The final suite passed all 307
compiler and timing-helper tests.

The TX proof now also checks the cursor loaded at enqueue against a
separate tick/remainder calculation and checks immediate versus queued
admission and LATE classification against signed reference arithmetic.
The updated full TX suite passed for both pin-unit configurations.
The checked TX source matches official A-pad candidate 250589c
byte for byte. Completion of each action and burst under its protocol
mode remains a separate obligation.

Separate unbounded TX effect checks now cover timed SHIFT bit order,
timer recurrence and driven level, PULSE phase timing and level,
CLKGEN half-period timing and stretch entry/hold, and the full cached
carrier countdown and level mask. SHIFT and CLKGEN passed in full and
lean configurations. PULSE and carrier passed in full. All six
mode/configuration fault controls produced counterexamples. The base
waveform checks constrain the mode, hold idle stable, and disable the
carrier. The carrier check verifies the separate mask and timer from
the selected logical drive. These checks validate local transitions
and their effects. The aggregate F-PIN-1 claim still requires a
composed admission-to-output argument across supported modes and
configuration premises.

The exact D-193 branch host and SPI sources passed unbounded induction
for shared pin configuration and SRAM write strobes when any lane is
running, and for discarding a pending SRAM write observed while a lane
runs. The included Verilog headers match the candidate branch. This
specific candidate evidence still awaits hardware adoption.

The isolated A-pad RX timer follow-up passed the RX producer and
qualified full-unit integration proofs, both unbounded PDR, with
depth-20 and depth-16 cover runs respectively. The RX source SHA-256
was `64dc8cfa63541a3d2b002ef816d7990bfd7d8c9422afa5b930bc665f489ac5a6`.
The separately staged SRAM arbitration follow-up passed the fabric
and lane scheduler safety proofs and their depth-8 and depth-12
covers. Its lane source SHA-256 was
`12e7b34aaafc12adc930f58e0477ec716809e5f89a0a113f3dbaaa92611dd608`.
Both are isolated RTL evidence under the respective harness premises.

In LEVEL mode with stable idle and carrier disabled, an additional
inductive monitor checks the visible `lvl` and `oe` two edges after
the cursor marks the action due. It handles both queued and immediate
commands, including same-type replacement priority. Full and lean
passed. Suppressing the OE update produced counterexamples in both
configurations.

The TX composition now maintains a separate pending record from command
admission, tracking deadline coordinates, action kind and payload.
Unbounded induction checks that this record drives immediate/late
classification, RXSET/SAMPLE dispatch and burst initialization.
The same reference deadline drives the visible LEVEL/OE, timed SHIFT,
PULSE and CLKGEN checks under their stated mode assumptions with a
stable prescaler. The composed mode monitors also include the carrier
timer and output mask. Frozen and early timers, suppressed LATE and lost queued SAMPLE
all produced counterexamples. This evidence is at the TX module
boundary, with accepted input transfers and explicit configuration
assumptions.

The exact isolated RX timer source also passed the full standalone RX
mutation suite. All five faults produced counterexamples in addition
to the existing unbounded safety and bounded reachability results.

The exact D-193 host/SPI candidate passed a combined induction
check for lane-local slot writes, shared pin writes, SRAM issue and
queued-write discard in both the qualified two-lane/four-unit and
default three-lane/six-unit configurations. Each of four single-guard
removals was rejected in both configurations.
The complete shared-host policy still depends on adoption of that RTL.

Exact-candidate standalone RX and host guard checks have direct CLI
entry points. With the project venv active and the staged RTL available:

```bash
python scripts/formal_pin_rx.py --rtl-dir build/a-index-timing-regression-rx/src --output build/formal_rx_candidate_cli
python scripts/formal_host_write_guards.py --rtl-dir build/host-halt-candidate/a-index-overlay/src --output build/formal_host_candidate_cli
```

The RX runner also retains its default main-source check. Both RX
runs passed safety and cover with five detected faults each. The host
runner recorded the exact host, SPI and header hashes. Its native 2×4
and 3×6 instances both passed induction with all four guard removals
detected in each. These are local receipts.

#### Proof scope for fractional RX screen 46232198301

| Evidence | Verified RTL scope | Local receipt SHA-256 |
|---|---|---|
| Full and lean pin-unit PDR and covers | All seven proof RTL/header inputs match the staged fractional RX candidate of workflow revision 1c5d63c. | `3b9513458dde95a17a8c7df969f3aa4c991aa032ad16023944d407d86e813212` |
| Standalone RX PDR, cover and five fault controls | All four proof RTL/header inputs match the same staged candidate. | `7dccbe7a390f24990276fd68635d9f237eb16ab7fda4f640213edfb2f7051374` |
| Shared host-write guard and fault controls | Host, SPI and encoding header match isolated D-193 revision `e8ecf0a`. | `74dc7feae00cc75a62bb749c19d471bb77557ff858b5dbb28b29d31e08df682c` |

The fractional candidate uses the same TX RTL as main at 1c5d63c
(SHA-256 `bf3716de0cf6f3a6956d6af8a7ed34f60c342f95cba5937c41b51ecfc404ef95`).
The host guard remains separate candidate evidence. Final formal
acceptance needs proofs tied to the adopted physical revision.

#### Final merged-output candidate: exact-source refresh

The core qualified by official GDS run 47200778860 has source-bound evidence in
[the production integration receipt](reports/phase3_final_production_integration_formal.json)
and [the output transformation receipt](reports/phase3_final_merged_output_formal.json).
Full and lean safety proofs use unbounded ABC PDR with production
`USE_MERGED_LEVEL=1`. Both safety proofs and both depth-16 cover tasks pass.
Existing static configuration, cache, legal-period, monotonic-live and
stable-pending-token premises remain. The static next-mode input is explicitly
matched to the active cache. This proves a pin-unit/queue composition under
those premises; it does not prove dynamic whole-chip configuration behavior.

Separate full and lean output transformation proofs pass unbounded under
next-mode correspondence. Two proofs using the actual native latch-mode cache
block and chip predictor establish that correspondence. Flop-based FPGA
configuration is outside that mode-cache proof. Wrong level selection,
suppressed SE0 and ignored mode writes are all rejected with counterexamples.
Main adoption and the aggregate Phase 3 formal gate remain separate.

[The parallel preflight receipt](reports/phase3_adoption_parallel_preflight.json)
records 3/3 routed startup checks for known pads and 2,435 monitored flop
outputs after loading; identical default images and complete host load
sequences for all 27 committed programs; 74 matching staged-model semantics
tests; and 2/2 exact-netlist independent-controller cases, with required sigrok
and a measured 1 MHz profile. These are finite simulation/compiler checks,
not real hardware, every parameter combination, all-state initialization or
whole-chip formal claims. The additional 28-case CI showcase replay
47237528033 is pending and is not yet claimed as passing.

#### Final qualified-core lockstep refresh

[The L2 receipt](reports/phase3_final_l2_result.json) records 1,000,000 compared clocks with zero divergences on the isolated integration of the exact 36 physical inputs qualified by official run 47200778860, using the matching independent model. One selected deterministic campaign passed without failures or skips. This is finite simulation evidence, not an exhaustive proof or the Phase 4 campaign. Main integration and final main CI remain pending.

#### Final integration formal refresh (local, not final main acceptance)

The exact staged qualified core now has refreshed native [channel](reports/phase3_final_channels_formal.json), [RX](reports/phase3_final_rx_formal.json), [scheduler/rotation/decode](reports/phase3_final_scheduler_rotation_decode.json), [pad](reports/phase3_final_pad_formal.json), [TX](reports/phase3_final_tx_formal.json) and [shared host guard](reports/phase3_final_host_formal.json) receipts. Native proofs and bounded covers pass; the deliberately faulty versions produce the required counterexamples. The receipts distinguish combinational, inductive/PDR and bounded evidence, and retain the respective interface/configuration premises. Together with the production merged-output/full-unit receipts above, these refresh source bindings for the integration review. This paragraph supersedes historical pending-run descriptions only for the named local checks. It does not mark the aggregate formal gate or final main CI complete; review against every required property remains necessary.

The [lane host-write slice receipt](reports/phase3_final_lane_host_formal.json) fills the lane-register part of the F-HOST-1 review. It extracts the actual final host-update block from `trw_lane.v`, rejects unexpected additional uses of `host_we`, and proves its effect for arbitrary incoming register/state values: running lanes ignore it; halted writes affect only the selected register or state. Removing the RUN guard gives a counterexample. This is a combinational source-slice proof, not a whole-lane sequential proof. The separate host induction receipt covers shared SRAM/configuration and slot guards; slot address decode has its own combinational proof. The maintained formal workflow now runs the lane slice proof too.

#### Official main current-source functional acceptance

[Protocol run 47269784566](reports/phase3_main_protocol_replay_47269784566.json) passes 22/22 and [showcase run 47269784558](reports/phase3_main_showcase_replay_47269784558.json) passes 28/28 with zero selected failures/skips on official main GDS 47246278170. Required sigrok, Tiny Tapeout Icarus 13, exact netlist and all four cell/macro model hashes agree across receipts. All 185 tracked showcase inputs matched the qualified source at acceptance, including the newer compiler files. The candidate inventory had 180 entries; the earlier prose count was carried forward incorrectly. The subsequent [repository review](reports/REPOSITORY_REVIEW_20261204.md) changes two README entries only, with all executable replay inputs preserved. Protocol XML coverage and every showcase group/case inventory were independently checked before recording acceptance. Finite functional gate-level simulation without SDF; not universal conformance, analog/pad timing, silicon testing or whole-chip formal verification. The active qualified-input manifest now binds these main receipts rather than the old isolated candidate receipts; historical records remain unchanged. Final main CI/phase closure is separate.

#### Phase 3 exit accepted

All 11 Phase 3 exit items are accepted on December 4 against validated main `6f9c4aa`: latest unit 47270260626 passes Python/Icarus/Verilator, with test, lint, formal, docs and repo-audit also green on that revision. Official main GDS, fresh extracted timing and both current-source routed replay suites pass as recorded above. [The closing receipt](reports/phase3_main_official_green_47246278170.json) and [phase summary](summaries/PHASE3.md) retain the scope limits. Closing publication is documentation/evidence only, followed by its normal CI. No additional hardware, protocol-conformance, silicon or whole-chip-formal claim is introduced.

#### Phase 4 UART token-service lemma (partial)

The shipped UART L0 image on native lane/ALU RTL and native producer/blocking
consumer passes unbounded PDR for correct DATA or raw ERR delivery and service
before token age reaches six clocks, with arbitrary DATA-tagged raw words at
least nine clocks apart, no HOST_IN traffic and always-ready HOST_OUT. Two
depth-24 covers reach second deliveries at step 17, for valid and malformed
frames; a missing-dequeue image fails at step 10 with a concrete trace.
This local result excludes the pin receiver, full fabric network and
simultaneous TX traffic. It does not establish
wire-level no-OVERRUN or complete L5b. See the
[report and source-bound receipt](reports/PHASE4_UART_SERVICE_LEMMA.md).

The subsequent local [composition receipt](reports/phase4_uart_receive_composition.json)
binds three unbounded lemmas to the same sources/configuration: receiver
completion spacing, channel/program acceptance and the native RX blocked-token
contract. Together they establish receive-only no-overrun at the shipped
115200-baud configuration under the stated initialization, selection and
always-ready-host premises. This is an assume/guarantee derivation, not a
monolithic whole-chip proof. Fixed-config wire-frame reachability/sampling
evidence and acceptance review remain open. Two direct proof attempts timed
out; neither is credited as a pass. The Phase 4 L5b gate remains unchecked.

#### Phase 4 local code coverage

The source-bound 55-case chip regression and 137 component cases all pass, with no
failures/skips. Instrumented executable basic-block source-line coverage is
915/987 (92.71%) for the chip alone and 984/987 (99.70%) combined. Toggle/expression
counters do not supply line coverage credit, and no uncovered line is excluded.
The remaining three lines and the generic NU=6 pad component's broader scope
are explained in the [coverage report](reports/PHASE4_COVERAGE_BASELINE.md).
This meets the numeric line target only; functional covergroups/toggle review
and the combined coverage gate remain open. No new CI pass is inferred.

#### Phase 4 I2C transmitter setup and hold (partial)

Native linked TX with compiled guarded-program U0 configuration passes
unbounded ACK/NACK setup/hold checks at the declared Fast and Fast-mode Plus
edge profiles. Both levels are reachable. Suppressed ACK and release during
SCL-high controls are rejected with concrete traces. This assumes a ready
one-bit command in the preceding high phase and continuous selection. It does
not prove program delivery, guard/memory service, pad timing or complete I2C
L5b. See the [report](reports/PHASE4_I2C_ACK_HOLD.md).


## Phase 4 additional firmware and proof scope

The [new firmware matrix](reports/PHASE4_FIRMWARE_MATRIX.md) is simulated on the
unchanged core: SPI controller modes 0–3 with 8/16-bit words at the tested clock
settings, and UART 8E1 TX/RX at four baud settings. Both RTL simulators and the
exact qualified official netlist pass with independent decoding. These are
finite tests without SDF or lab hardware; no maximum-rate or sustainable
1 Mbaud host-throughput claim is made. I2C arbitration handling remains open.

The [default 8N1 UART no-overrun subproperty](reports/PHASE4_UART_ACCEPTANCE.md)
is accepted under its explicit receive-only and host-drain premises. It does
not cover the separate 8E1 image. SPI/I2C composition results remain scoped
lemmas; the combined Phase 4 L5b gate is open.

AI assistance: Codex drafted the new firmware, protocol edge/parity test oracles,
formal harnesses and evidence helpers. The protocol oracles follow the framing
and CPOL/CPHA definitions and are checked against external sigrok decoders.
The same assistant authored these additions; they are not independent human
reviews or a third independently authored chip model. Existing RTL and tripsim
implementations were not edited during this work. Fault controls and detected
firmware/test-reporting issues are recorded in BUGS.

### Phase 4 write-side arbitration and timing follow-up

The final prototype and original controller pass sampled Standard/Fast timing
checks, including long stretching and back-to-back host STOP/START writes, in
the model, both RTL simulators and the exact qualified official netlist
(35/35 native checks per run; current sources and four models rechecked). The separate arbitration image is write-only with one outstanding
byte; it does not claim repeated START or arbitrary multi-controller clock
synchronization. The existing controller retains its fuller feature set and
now defaults to a Fast-mode-safe low phase. The [report](reports/PHASE4_I2C_ARBITRATION.md)
separates final evidence from earlier loss-only qualification. Analog pad timing
and silicon interoperability remain unclaimed.

A separate 1 MHz write-side image loses arbitration on each of the eight
tested data-bit positions, releases both lines through the scripted winner's
STOP and recovers with an acknowledged write. The test measures a 50-clock
intra-byte SCL period on a 50 MHz simulated chip clock and checks the retry
with an independent target and sigrok. The [1 MHz evidence](reports/PHASE4_I2C_ARBITRATION.md#1-mhz-write-side-arbitration)
specifies the unstretched clock and host-command premises.

### Phase 4 receive-side I2C lemma

Native synchronization, pin selection, full U0 and its producer satisfy a
three-clock sampled-pad-to-observer bound with correct DATA and EVENT polarity
and 8/1 framing for the checked two-word schedule family. Safety permits arbitrary
pauses; two fixed-schedule complete-transfer covers and three deliberate-fault
counterexamples pass. Continuous selection, no TX/restart and immediate drain
are explicit premises. This does not prove their composition with the guard,
TX echo/framing, memory service or full transactions. See the [scope and bound
receipt](reports/PHASE4_I2C_WIRE_RX.md). No hardware or physical timing change.

### Phase 4 native ACK TX/RX interaction

With continuous selection, immediate RX drain and independently supplied
response commands within 3–9 clocks, native U0 preserves two-byte receive
framing while driving ACK/NACK through digital open-drain feedback. Self-echo
ACK samples do not become received DATA. Safety passes unbounded k-induction;
two complete-transfer covers and two actual fault counterexamples pass. State
observation ports change no native functional text and exist only in proof
copies. Guard/fabric/memory delivery, read-data transmission, analog timing and
full transactions remain outside this result. [Exact scope and evidence](reports/PHASE4_I2C_ACK_RX.md).

### Phase 4 host and pad-owner baseline coverage review

The directed host suite passes 2/2 checks on Icarus and Verilator, covering real
SPI transactions for owner registers, IRQ masks, HOST_IN tags/payloads and
backpressure, lane write/STEP strobes, SRAM endpoints and four unmapped addresses.
Exact native-counter comparison records 422 previously-zero host directions.
The remaining 272 zeros have checked structural, harness, parameter or guarded-
padding explanations. The pad-owner component similarly accounts for all 17
baseline zeros using its retained reset witness and structural/invariant review.
Counters and denominators are unchanged; raw initialization transitions remain
included. No chip or physical-instance coverage is inferred. [Scope and receipts](reports/PHASE4_COMPONENT_COVERAGE_REVIEW.md).

### Phase 4 lean constant review

A source/parameter-bound review explains 695 zero direction counters in the
recorded integrated lean pin-unit instance: optional-field masking, explicit
no-BITSYNC outputs and cached feature flags. All original counters remain;
700 lean zeros are unresolved. This is not new functional exercise, formal
verification, full-instance closure or transferable chip coverage. [Exact scope](reports/PHASE4_LEAN_CONSTANT_REVIEW.md).

### Phase 4 repeated SPI transactions

The default SPI target's native compiled lane, RX/TX units, channel endpoints,
pad synchronizer and owner mux satisfy the checked MISO sample property for an
unbounded number of complete bytes under explicit host-drain, first-sample and
interbyte-gap premises. Payloads, MOSI inputs, pauses and whole-byte CS boundaries
are arbitrary. Safety, two covers and four concrete fault/premise controls are
recorded in the [source-bound receipt](reports/phase4_spi_transactions.json).
A one-clock CS abort can overrun the event path; unrestricted partial-byte
recovery, physical host timing and analog/pad effects are outside this theorem.
No whole-L5b or Phase 4 completion is claimed. [Scope and reproduction](reports/PHASE4_SPI_TRANSACTIONS.md).

### December 6 source review and proof simplification

The [lane review](reports/PHASE4_LANE_CONSTANT_REVIEW.md) explains five baseline
zero directions, leaving 672; the [full-pin review](reports/PHASE4_FULL_PIN_CONSTANT_REVIEW.md)
explains 36, leaving 1,437. The original raw hashes, counters and denominators
remain. These are conditional source/evidence explanations, not additional hits,
formal closure or whole-chip/per-instance coverage.

The [native EVENT projection lemma](reports/PHASE4_I2C_EVENT_PROJECTION.md)
proves exact compiled-L0 equivalence after removing only I0 EVENT timestamp
bits 14:0, with shared legal static-fabric release and other corresponding
inputs. Both polarity covers and both semantic fault controls pass. It proves
neither raw wire framing nor first-address ACK delivery. The integration draft
has no accepted safety receipt and remains outside required CI. No compiler
composition flag or L5b exit item is promoted by this result.

### December 6 directed configuration and guard evidence

[Native configuration coverage](reports/PHASE4_CONFIG_COVERAGE.md) adds checked
Icarus/Verilator observations on unchanged RTL: 871 full, 237 lean and 462
separate chip native-group zero directions now hit. Rows have distinct
inventories and cannot be pooled; wildcard groups imply no per-unit coverage.
Component explanations remain distinct from hits. Inactive-unit register/cache
and bank-isolation checks imply no protocol-waveform or physical timing claim.

[Guard completion](reports/PHASE4_I2C_GUARD_COMPLETION.md) proves the compiled
lean period-two TX returns idle after nine pulses, given one supplied command.
[Driver monitor](reports/PHASE4_I2C_DRIVER_MONITOR.md) proves only the exact
first-address driver's pause-aware helper relationship. Both have actual fault
counterexamples. Neither proves native first-address command delivery, later
I2C behavior, compiler composition flags or a whole Phase 4 gate.

### December 6 first-address integration acceptance

The [source-bound first-address theorem](reports/PHASE4_I2C_FIRST_ADDRESS.md)
now passes unbounded k-induction with three covers and three real fault/VCD
controls. Its 65 inputs, logs and witnesses match current sources. Under the
named static configuration, >=40-clock START hold and >=4-clock data phases,
raw START/address RX and actual producer release, compiled L0/full fabric and
native guard establish matching ACK-command availability within nine observer
clocks, with nonmatching-prefix rejection. EVENT projection and CTRL-only L1
reduction are checked prerequisites; guard feedback is direct, without the
pad-owner mux. U0 ACK consumption/waveform and later reads/memory/recovery are
outside the endpoint. This supersedes the earlier unaccepted first-address
status; neither full compiler-composition flag nor the L5b gate is closed.

### December 6 continuation: cold reply, finite ACK wire and RX coverage

The [cold native L1 theorem](reports/PHASE4_I2C_FIRST_CACHED_REPLY.md) proves
immediate CTRL/direction takes and the first cached DATA00FF read response with
arbitrary gaps/monotone release. Its endpoint precedes SRAM access; later always-
running routine behavior is outside it. Three
[actual-L1 wire traces](reports/PHASE4_I2C_ACK_WITNESS.md) independently decode
write/read ACK and nonmatching NACK, native command consumption/release and own-
ACK suppression. These are finite witnesses, not symbolic ACK safety acceptance.

The [lean-state invariant](reports/PHASE4_LEAN_DISABLED_STATE.md) proves five
native disabled carrier/PULSE states remain zero after reset under arbitrary
inputs. Its 94 exact lean counter explanations are distinct from exercised hits.
[Checked 16-bit RX](reports/PHASE4_RX_WORD_COVERAGE.md) adds 60 full/66 lean
observations beyond configuration runs. The [pad-input union](reports/PHASE4_PAD_INPUT_COVERAGE.md)
adds another 32 full/34 lean observations. [RX length override checks](reports/PHASE4_RX_LENGTH_COVERAGE.md)
add 20 full/20 lean. Exact source/proof/observation accounting
leaves 454 full and 249 lean directions unresolved. Original counters and source-
line receipt remain; no chip/per-unit, physical or whole Phase 4 closure claim.

The [chip aggregate review](reports/PHASE4_CHIP_STATE_REVIEW.md) separately
matches 94 still-zero native-group records to the proved lean specialization
and checked chip parameters/reset. Each wildcard record is counted once; no
per-instance exercised coverage is inferred. Original chip totals stay 26,312
records and 3,800 zeros: 462 observed, 94 aggregate explanations, 3,244 unreviewed.

The [first native ACK command consumption](reports/PHASE4_I2C_FIRST_COMMAND.md)
now has an unbounded conditional induction proof, all three endpoint covers and
blocked/wrong-command/missing-release FAIL witnesses. It checks actual U0 take
and L0 producer release, ending before wire ACK; the listed START/clock/static
configuration/cold-boundary and direct-feedback limits remain explicit. It does
not close whole I2C/L5b. [All RX SETN encodings](reports/PHASE4_RX_LENGTH_COVERAGE.md)
and [wide lane payloads](reports/PHASE4_LANE_PAYLOAD_COVERAGE.md) add directly
observed component coverage with original denominators retained; chip groups
receive no inferred credit.

The [cold cached read-command proof](reports/PHASE4_I2C_FIRST_READ_COMMAND.md)
checks real DATA70FF admission/release through L0/full fabric/native U0 TX under
its explicit cold-boundary/timing premises. It has unbounded induction, endpoint
covers and blocked/corrupted-forward/missing-release controls; it stops before
read-byte transmission or later memory/recovery. Direct [chip lane-store writes](reports/PHASE4_CHIP_LANE_CONFIG_COVERAGE.md)
add 553 aggregate observed directions; 2,691 chip-group records remain unreviewed.
No per-instance multiplier or component-coverage transfer is applied.

The [conditional first wire-ACK theorem](reports/PHASE4_I2C_FIRST_ACK_RELEASE.md)
now proves native START/address-to-ACK setup/hold/release and own-ACK suppression
with unbounded k-induction, all three independently decoded endpoint covers and
real suppressed-ACK, own-ACK-publication and corrupted-forward FAIL witnesses.
Its 73 inputs and artifacts were independently checked. It retains the proved
cold-L1 interface reduction, static configuration, explicit START/clock timing
and direct guard-feedback premises; no complete owner mux, read-byte completion,
later SRAM/transactions/recovery, unrestricted I2C or whole L5b claim is made.

The [exact chip lean constant review](reports/PHASE4_CHIP_LEAN_CONSTANT_REVIEW.md)
accounts for 695 additional aggregate zero directions through checked mask,
cache/parameter wiring and exact metadata (one explicit specialization-page
alias). These are source explanations, not new exercised hits or per-instance
coverage. Together with 1,015 direct observations and 94 separate proof-state
explanations, 1,996 original chip zero directions remain unreviewed.

December 7 continuation: the conditional [cold first read-byte theorem](reports/PHASE4_I2C_FIRST_READ_BYTE.md)
passes unbounded safety, decoded read/write/nonmatch covers and actual fault
controls through initial FF-byte tail release. It retains the cold-L1 reduction
and direct guard; controller ACK/NACK, later SRAM/queued/warm/repeated/recovery
and full owner-mux composition remain open. No complete I2C/L5b claim follows.
The [all-port tap campaign](reports/PHASE4_CHIP_TAP_SATURATION.md) passes both native simulators and adds 550 exact
chip observations. Current chip union: 1,565 observed, 695 source explanations,
94 proof explanations, 1,446 unreviewed of 3,800 original zeros. No source/proof
explanation is counted as an exercised direction. Phase 4 remains 3/9.

The subsequent [native pad-owner extension](reports/PHASE4_I2C_READ_PAD_OWNERS.md)
passes unbounded safety (46.519 s), complete read cover (89.261 s, step 204) and
actual stolen-owner FAIL/VCD (20.478 s). Independent decoding checks the FF byte
and actual owner/level/OE/feedback samples. This closes the direct-feedback mux
gap for that cold prefix only; controller responses, later data/memory/queued/
warm/repeated/recovery obligations and whole I2C/L5b remain open.

December 7 lane closure: the [exact native lane baseline review](reports/PHASE4_LANE_SLOT_COVERAGE.md)
now exercises 672 of its 677 original zero directions, retains five checked
source/fixture explanations and leaves zero unresolved. Both simulators pass
all-slot fields/conditions, wide native SRAM routines, urgent preemption,
GETK/LDIH, busy-CALL and reset checks. These component observations do not
transfer to chip wildcard groups. Full/lean/chip and protocol-matrix review
remain open; Phase 4 remains 3/9.

The subsequent [wide timed SHIFT prefix/restart campaign](reports/PHASE4_LONG_PERIOD_COVERAGE.md)
passes all sixteen native cases, adding four full and 78 lean directions. The
exact full/lean/chip unresolved totals are now 346/171/1,446; lane baseline review
is complete. Original counters and separate source/proof explanations remain.
Finite prefixes/restarts are not a complete long-duration waveform theorem.

[Finite actual-L1 cold-read evidence](reports/PHASE4_I2C_NATIVE_READ_WITNESS.md) now
independently decodes the full FF byte, real owner routing and exact native SRAM
returns through advance_read completion (pointer 1/cache FF/M_WAIT). This uses
actual compiled L1, but is a fixed finite witness, not unbounded native-L1
acceptance or later/controller/recovery composition. L5b remains open.

[Wide native BITSYNC frames](reports/PHASE4_BS_WIDE_COVERAGE.md) pass sixteen
native cases and add 118 full-unit observations. Full now has 1,209 exercised
original zeros, 36 source explanations and 228 unresolved. Frames complete up
to 2,047 bits with exact DATA/verdict/clocks; this is general primitive coverage,
not expanded CAN or a whole functional/matrix gate claim.

## Claims added on 2026-12-24 (v1.1.0 hardware, unchanged)

| Claim | Evidence | Limits |
| --- | --- | --- |
| Random programs agree between RTL and model, 560 of 560, and 490 of 490 with bit-sync settings | [Report](reports/RANDOM_LOCKSTEP.md), BUGS #157–#173 | Known chip faults are told to the model. RTL simulation, not a proof |
| UART, SPI target and I²C target at once, each in both directions | [Report](reports/THREE_AT_ONCE.md) | One simulated partner each, UART 115200, SPI up to 200 kHz, I²C 100 and 400 kHz. The host must pace what it sends |
| On an FPGA, the shipped I²C controller sets up a real audio chip and reads it back at 100 and 385 kHz | [Results](../fpga/pynq-z2/RESULTS.md#a-real-device-the-audio-chip) | One device, on short wires of the same board. Not our silicon |
| On an FPGA, it plays sound through that audio chip at 16,276 samples per second for each ear | [Results](../fpga/pynq-z2/RESULTS.md#sound-in-headphones) | One listener, no measurement of the sound. Up to 60 s at a time. Not our silicon |
| On an FPGA, one program plays music to that audio chip over I²S and changes its volume over SPI at the same time | [Results](../fpga/pynq-z2/RESULTS.md#the-audio-chip-over-spi-while-it-plays) | The audio chip makes the sound clocks. SPI at 1 MHz during the music. The music was checked with a phone's recording, not with instruments. Not our silicon |
| On an FPGA, one program takes keys over UART, sets the volume of that audio chip over SPI and gives a laptop the volume as a monitor's name over I²C, all at the same time | [Results](../fpga/pynq-z2/RESULTS.md#uart-spi-and-ic-at-once-with-an-audio-chip-and-a-laptop) | One laptop. The other end of UART is a Xilinx block in the same FPGA and only sends. TRIPWIRE does not read the volume back. The music does not pass through TRIPWIRE. Not our silicon |
| A USB low-speed keyboard as a firmware demo | [Report](reports/LINK_DEMOS.md) | Not USB support. Simulated PC, no delays |
| A monitor's identity memory (EDID) that a PC can read over I²C at 100 kHz | `test_internal/chip/test_edid_monitor.py`, and [a real laptop](../fpga/pynq-z2/RESULTS.md#a-laptop-finds-a-monitor) with the FPGA | RTL simulation, and one of its two cases on the submitted netlist. On the FPGA, one laptop read the name and a second one did not. No picture. Not our silicon |
| HDMI-CEC, the control wire of a TV: sends, receives, confirms, and gives way to another sender | `test_internal/chip/test_cec.py` (sigrok agrees), `tools/kernels/tests/test_cec.py`, and [a real LG TV](../fpga/pynq-z2/RESULTS.md#a-tv-obeys) with the FPGA | The simulations run 50 times faster than real time, with a simulated TV. On the FPGA, one TV answered and went off and on. It ignored the volume keys. The text on the screen is drawn by a separate circuit in the FPGA, not by TRIPWIRE. Not our silicon |
| On an FPGA, the shipped UART carries a login to the board's Linux at 115200 baud, and 70,000 random bytes each way without an error | [Results](../fpga/pynq-z2/RESULTS.md#a-linux-terminal-over-uart) | The other end is a Xilinx UART in the same FPGA, not a separate device. One speed. Not our silicon |
| Low-speed USB control transfers and 10BASE-T frames as firmware demos | [Report](reports/LINK_DEMOS.md) | Not USB or Ethernet support. Simulated peers, no delays |
| The chip computes the CRC-32 of 10BASE-T frames that it sends (up to 342 bytes before the CRC) and checks it in frames that it receives (up to 285), as firmware demos (2026-12-25) | [Report](reports/LINK_DEMOS.md) | Not Ethernet support. Simulated line, up to 5 ns of jitter (3 ns on the netlist). 40 MHz to send, 50 MHz to receive. Short frames only on the netlist, no delays |
| Of 16 protocols picked by public randomness, 13 pass, 1 is partial, 2 do not fit | [Report](reports/RANDOM_DRAW.md), pools pushed in `69f3daa6` and earlier, before each drand round | One role each, in simulation. We wrote the peers, and sigrok checks only the first draw. DCF77 ran at real speed for one good minute, by hand. The eSPI program and the I3C test were corrected after the draw (BUGS #174, #175) |
| An urgent rule at the top of its lane keeps the 7-clock pin-to-pin reaction with all 12 rules in use, a routine running and the host moving tokens: 400 of 400 input changes, and 800 of 800 with both lanes full | [Test](../test_internal/chip/test_reaction_full_lane.py), in Icarus and Verilator, and on the submitted netlist without delays (local run, 2026-12-25) | A measurement of one firmware, not a proof. The proof of 2026-12-26 below covers a full lane. Each ready rule above adds one clock, a rule that is not urgent can lose one clock to a routine step, and a full output holds the rule |
| 50 protocol cases pass on the submitted netlist | [22 cases](reports/phase3_host_out_protocol_replay_51461985884.json), [28 cases](reports/phase3_host_out_showcase_replay_51461990642.json) | Functional cells, no delays |
| Area by block | [Script](../writeup/source/layout.py) on the official DEF | Gates are assigned by their neighbors, so the shares are estimates |

The 100-million-clock lockstep covers one receive program with two instructions, on commit `3cf28714`.

## Claims added on 2026-12-26 (v1.1.0 hardware, unchanged)

[Verification of v1.1.0, claim by claim](reports/VERIFICATION_CLOSEOUT.md) has the command for each.

| Claim | Evidence | Limits |
| --- | --- | --- |
| The released netlist and the Verilog are the same design. Proven, any length of time | `scripts/formal_netlist_equivalence.py`: 9,453 points equal, 12 of 12 changed netlists and one wrong hint refused | No delays, no power-on values (see the recordings below). The insides of the clock gates and the SRAM are not compared |
| Every lane instruction does what `ISA.md` says. Proven, any length of time after a reset | `scripts/formal_lane_reference.py`, 34 of 34 planted mistakes found | Against a second lane that we wrote from the document |
| A channel from any of the nine senders to any of the nine receivers never loses, repeats or changes a word. Proven, any length of time | `scripts/formal_channel_all.py`, 17 of 17 planted mistakes found | The connections do not change |
| Pin to pin in at most 7 clocks for an urgent rule at the top of its lane, with any other rules, routines, second lane and host traffic. Proven, any length of time | `scripts/formal_pin_reaction_busy.py` | Nothing else writes to the same output |
| The host link and its address map follow the specification, also with a host that has its own clock, up to SCK = clk/8. Proven, any length of time after a reset | `scripts/formal_host_link.py`, 18 of 18 planted mistakes found, and 4 of 4 hosts that break the rules | Without the delays of pads and wires |
| Every write and read of the host reaches the right part of the chip. Settings, connections, pads and turns at the memory are wired as `ARCHITECTURE.md` says, and what the proofs of lanes and pin units take for granted is true. Proven, any length of time after a reset | `scripts/formal_proof_conditions.py`, 57 of 57 planted mistakes found | Lanes, pin units, the SPI receiver and the memory macro are stand-ins that may do anything |
| A pin unit follows `ARCHITECTURE.md` around its engines: pins, edges, open drain, LATE, OVERRUN. Proven, any length of time after a reset | `scripts/formal_pin_unit_reference.py`, both kinds of unit, 25 of 25 planted mistakes found | Its engines have proofs of their own, in the next rows |
| The receiver of a pin unit follows `ARCHITECTURE.md`. Proven, any length of time after a reset | `scripts/formal_pin_rx_reference.py`, both kinds of unit, 31 of 31 planted mistakes found | But for BUGS #160. PERIOD is at least one clock. Against a second receiver that we wrote from the document |
| The linked sender of a pin unit (SPI and I²C targets) follows `ARCHITECTURE.md`. Proven, any length of time after a reset | `scripts/formal_pin_linked_tx_reference.py`, both kinds of unit, 23 of 23 planted mistakes found | But for BUGS #165. The clock of a `LEVEL` or `OE` command is taken from the real sender |
| The sender of a pin unit with timed commands follows `ARCHITECTURE.md`: levels, output enable, shifts, clock bursts, pulses, carrier, WAIT, LATE. Proven, any length of time after a reset | `scripts/formal_pin_timed_tx_reference.py`, both kinds of unit, 41 of 41 planted mistakes found | But for BUGS #159, #189 and #190. PERIOD is at least one clock, two for clock bursts. All programs in `programs/` keep to that, `tools/tripc/tests/test_proof_conditions.py` |
| The bit-sync mode of U0 follows `ARCHITECTURE.md`: bit clock, receiver, sender. Proven, any length of time after a reset | `scripts/formal_bitsync_clock_reference.py`, `..._rx_reference.py`, `..._tx_reference.py`, 17, 44 and 40 planted mistakes, all found | But for BUGS #158, #161 to #164, #166, #173, #182, #185 to #188 and #210. Frames below 2,048 line bits, a sample point at least one clock after the start of its bit |
| The tests of 104 of 136 programs and the rule tests of the model give the same pads and the same state on the Verilog as in the model, 84.1 million clocks | `scripts/programs_on_rtl.sh`, [CI run 52188590260](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52188590260) | Without the SPI link. The tests of the other 32 programs are slow or do not fit this method |
| 880 more random programs agree with the model, the words that the host reads included | [Report](reports/RANDOM_LOCKSTEP.md) | The test tells the model about the known faults |
| All 146 recordings give the same outputs on the released netlist, 50,871,352 clocks. The same with five power-up states: all storage 0, all 1, and three random ones | `scripts/gl_replay.sh` | No delays |
| Random programs, chip tests and proofs together noticed all of 2,000 randomly drawn faults that can have an effect: 1,823. The other 177 have none. A second draw of 500, with nothing changed, gave 450 of 450. | [Report](reports/PLANTED_FAULTS.md), `scripts/planted_faults.py`, `scripts/faults_against_proofs.py` | One changed wire at a time. The proofs were improved with some of the first 2,000 |
| The protocol programs work with inputs that do not keep to the chip's clock, but for the limits in the report. 233 of 256 chip test cases pass as they are, 17 count one clock more or less, 6 show a limit | [Report](reports/INPUT_UNCERTAINTY.md), `scripts/input_jitter.sh` | Digital simulation. Without Ethernet reception |
| Six short programs run on the released netlist with the delays of the finished layout | [Report](reports/GATE_DELAYS.md) | UART, SPI and I²C at three corners, CAN at two, SWD and JTAG at one. No setup or hold checks |
| Five more protocols from the random lists: EM4100, SD card commands, smart card and RMII pass, LPC does not fit | [Report](reports/RANDOM_DRAW.md#going-on-in-the-same-order) | One role each, in simulation. RMII is a sender only and not Ethernet support |

## Claims added on 2026-12-29 (the v1.2 chip)

The source is step 5 of [the plan](design/V1_2_PLAN.md), `63d29c70`. The layout of the branch `v1.2-asic` ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52488838736)) gave the same netlist
as the layout of the step ([run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845945)), SHA-256 `97070c7a…`. [Claim by claim](reports/VERIFICATION_CLOSEOUT.md) has the commands.

| Claim | Evidence | Blind spot |
| --- | --- | --- |
| The layout passes Tiny Tapeout's flow, precheck and gate-level tests, with no violation of timing or layout rules at three corners | [Run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52448845945) | Magic's design rule check and the XOR of two layouts are off, as in v1.1.0 (D-185) |
| The slowest path has 1.48 ns of 20 ns to spare at the slow corner. v1.1.0 has 0.57 ns | [Timing audit](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52474547861) | Calculated, not measured |
| All 21 known faults of v1.1.0 are fixed. Each has a test that fails on v1.1.0, and we know of no other fault | [BUGS](BUGS.md#bugs-in-the-released-chip), [plan](design/V1_2_PLAN.md) | We know of none. That does not mean that there is none |
| The gates and the Verilog are the same design. Proven, any length of time | `scripts/formal_netlist_equivalence.py`: 9,443 points equal, 13 of 13 changed netlists refused | No delays, no power-on values. The insides of the clock gates and the SRAM are not compared |
| Lanes, channels, host link, pin units and the wiring between them follow `ISA.md` and `ARCHITECTURE.md`. Proven, any length of time after a reset, without exceptions for known faults | [CI run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52475193020), all planted mistakes found. A second solver gives the same results | Against second designs that we wrote from the same documents. The conditions are in the table of each proof |
| Two clocks of reset and a load give the same chip, whatever it held at power-on. A clear without a reset leaves nothing of the old program. Proven | `scripts/formal_clear.py` | How the supply comes up. Memory that a program reads although nobody wrote it |
| 1,200 random programs agree with the model, 2.9 million clocks | [Report](reports/RANDOM_LOCKSTEP.md) | Two differed at first: a mistake in the model and one in the test. Mistakes that model and chip share stay hidden |
| The tests of 106 of 137 programs give the same pads and the same state on the Verilog as in the model, 137.2 million clocks | [CI run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/52475193020) | Without the SPI link. The tests of the other 31 programs are slow or do not fit this method |
| 213 recordings give the same outputs on the gates, 204.8 million clocks, with five power-up states | `scripts/gl_replay.sh` | No delays. `random.clear_89005` differs in one clock in Verilator and in none in Icarus (BUGS #216) |
| Seven short programs run on the gates with their real delays, 14 runs | [Report](reports/GATE_DELAYS.md) | No setup or hold checks. Not every program at every corner |
| Random programs, chip tests and proofs together noticed all 442 of 500 randomly drawn faults that can have an effect. The other 58 have none | [Report](reports/PLANTED_FAULTS.md) | One changed wire at a time. For 12 of them the sign is a proof that does not go through any more |
| In an FPGA at 50 MHz: 213 of 213 recordings match, 300 of 300 rounds of changing programs without a reset, 12,904 random rounds in an hour, none failed | [Results](../fpga/pynq-z2/RESULTS.md#the-v12-chip) | The other devices are inside the same FPGA. The audio chip, the TV and the laptops ran with v1.1.0 only |

## Current README claims on the frozen design

These rows are from Phase 5, about the design frozen on December 21 (`ac0f660e`), and are kept for their evidence.

| README claim | Evidence and scope |
| --- | --- |
| Firmware drives the triggered lanes, timed pin units and multicast fabric, with routines in SRAM | [Architecture](design/ARCHITECTURE.md) and [ISA](design/ISA.md) |
| Two lanes, U0 full, U1–U3 lean, 512×16 SRAM, 8×4 tiles and 50 MHz | [Architecture](design/ARCHITECTURE.md), [project configuration](../info.yaml) and [freeze report](reports/PHASE4_FREEZE_AC0F660E.md) |
| Phase 4 complete | [Exit checklist](design/phases/PHASE4_STRETCH_AND_FREEZE.md) and [official receipt](reports/phase4_freeze_official_ac0f660e.json) |
| Official hardening, precheck, gate smoke tests and viewer pass | [Official run](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50911089914) |
| 44,157 standard cells, 57.73% utilization, 20 ns clock and zero signoff timing violations | [Frozen physical results](reports/AREA.md) |
| 58 functional CI jobs, 991/994 source lines exercised and all whole-chip toggle directions accounted for | [Coverage closure](reports/phase4_coverage_closure.json), [line receipt](reports/phase4_line_coverage_3b581f28.json) and [exact toggle ledger](reports/phase4_combined_exact_toggle_receipt.json) |
| I2C target, UART RX and SPI target program proofs under their stated bounds | [L5b receipt](reports/phase4_l5b_combined_ci_1412f52b.json) |
| SPI modes 0–3 at 8/16 bits and UART even parity | [Firmware matrix](reports/PHASE4_FIRMWARE_MATRIX.md) and [protocol support](guides/protocols.md) |
| Phase 5 digital tolerance and mutation evidence | [Verification report](reports/VERIFICATION_REPORT.md). These measurements retain their model or test scope. |
| Pad electrical behavior, board interoperability and silicon measurements remain open | [Verification report](reports/VERIFICATION_REPORT.md) and [FPGA implementation receipt](reports/phase4_freeze_basys3_ac0f660e.json) |
