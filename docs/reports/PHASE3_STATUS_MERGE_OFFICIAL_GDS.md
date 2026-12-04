# D-192 official GDS result

**Historical investigation diary.** This report begins with failed candidates and preserves their original next steps. The accepted outcome is [official main GDS 47246278170](phase3_main_official_green_47246278170.json), with passing extracted timing and both routed replay suites. Use [the baseline](../BASELINE.md) and [evidence index](README.md) for current results. Early screens and recipes below are not current build instructions.

The [official GDS run on 76d8c82](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44672634790) failed at extracted slow-corner setup. The [pre-routing screen](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44633793811) passed. The routed artifact was reviewed from `GDS_logs` under `runs/wokwi`.

| Extracted check | Result |
| --- | --- |
| Slow setup worst slack | −1.342952 ns |
| Slow setup violations | 9 |
| Fast hold worst slack | +0.166769 ns |
| Hold violations across all corners | 0 |
| Final route DRC, KLayout DRC, LVS and antenna violations | 0 |
| Slew and capacitance violations across all corners | 0 |
| Precheck, gate-level tests and viewer | Skipped after the GDS failure |

The slow `58-openroad-stapostpnr` maximum-path report identifies eight failures launched at the U0 `bitsync_active` latch. Seven end in the U2/U3 RX timer registers and one in the fabric consumer's `last_seq`. The remaining violation is a U0 configuration latch to the U0 producer's `tok[14]`. The worst mode-latch path arrives at 22.379742 ns against a requirement of 21.036789 ns. Its hold delay cell contributes 0.796733 ns. Even subtracting that entire contribution would leave about 0.546 ns of negative slack before any effect on hold or downstream timing.

The official final pre-routing STA step emits fresh typical-corner metrics only. Earlier slow-corner metrics carried in its state file do not represent a fresh slow-corner measurement. The independent screen measured its own estimated parasitics. Extracted timing remains decisive.

The next experiment should target the mode launch and distribution cone and inspect the independent producer path. Keep this candidate off the qualified baseline until the unchanged official flow passes and extracted setup and hold are reviewed. The two formal and repository-audit failures on this branch are separate from this physical result.

## Cross-unit path trace

The worst slow-corner timing path shares gates `_25243_` and `wire11995` with the routed driver chain of `uo_out[5]` before continuing to U3's RX timer. This matches the architectural path through the pad owner selection and immediate output feedback in `trw_chip`, where all units sense `uo_out` directly. That contract makes simply registering the feedback a functional change.

The timing report lists seven hold delay cells on this path: `hold8937`, `hold8209`, `hold10718`, `hold10719`, `hold10617`, `hold8484`, and `hold8485`. Their reported slow-corner cell delays sum to 4.839 ns. These cells may protect other endpoints, and subtracting their delays is not a prediction of the timing after changing placement or repair. A useful controlled experiment is to preserve the output timing and predecode more of the pad selection before the late level signal arrives, then measure extracted setup and hold on all affected branches. Compare against the previously rejected pad-owner variants before replacing the existing mux.

## Root-clock follow-up

[Screen 44801334512](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44801334512) failed the fanout gate. The repeated PnR and signoff audits each found one violation at all three corners. Driver `_25615_/Y` (`sg13cmos5l_a221oi_1`) drives U3's `b_in` with fanout 9 against a limit of 8. Estimated slow functional setup reserve was +0.917259 ns and fast hold was +0.125274 ns. Routing overflow and fresh antenna counts were zero. The worst functional setup report still starts at U0's BITSYNC mode signal, now a root-clock flop, and ends at the U2 RX timer. The next experiment should reduce the load on the U3 B input and repeat the same screen gates before detailed routing.

The audited netlist connects seven logic inputs, one hold-delay input and one antenna diode to this driver. A useful comparison is the same net immediately before antenna repair and hold repair to establish when it reaches fanout nine. Keep the diode and hold protection in place while evaluating a reduced logic load or an earlier split.

The archived synthesis netlist starts at eight loads. Post-CTS timing repair replaces one direct logic load with hold cell `hold10263`, leaving eight. Post-global-route timing repair still has eight. The final antenna pass adds `ANTENNA_2`, bringing the total to nine. The design-wide constraint is 10, while the pinned standard-cell Liberty declares a default fanout limit of eight. The fresh audit enforces eight on this driver.

A scratch RX event qualifier rewrite passed all 274 Yosys equivalence points on the RX module. In isolated typical-Liberty mapping, it still drove three input loads and increased mapped cell count from 667 to 701. This does not justify screening that rewrite. A tighter implementation fanout target with one load of headroom is a more direct diagnostic. Its effect on buffer count, overflow, setup and hold would need to be screened and any adopted config change would need fresh qualification under the frozen-config rule.

The staged `root-mode-fanout7` diagnostic sets `MAX_FANOUT_CONSTRAINT` to seven in the isolated root-mode copy. The stage test verifies this is the only changed input compared with root-mode. The native resolved config must report seven, and the fresh audits use the same tighter config with the existing timing, electrical, antenna and overflow checks. This may produce failures on other nets if late repairs consume the headroom. Compare the resolved fanout, violation sites, all-corner timing and congestion against run 44801334512 before deciding whether to route. The diagnostic is locally prepared and has no physical results yet.

A structural Yosys count using standard-cell Liberty pin directions found 2,304 standard-cell drivers with eight direct cell input loads before final antenna repair and none above eight. After repair there were 2,303 at eight and exactly one above eight, `_25615_/Y`. This excludes non-standard-cell input loads and does not substitute for STA. A global target of seven can affect thousands of existing eight-load drivers, so check buffer growth and slack regressions alongside the original violation.

[Fanout-seven run 44854556261](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44854556261) completed native pre-routing and failed only fanout in the final audit. Its repeated fast and slow PnR reports list five drivers, all clock buffers with eight loads against the diagnostic limit of seven. The original U3 signal fanout violation is absent from those reports. Before changing the candidate again, compare the same saved views with the original qualified constraint policy and verify every remaining corner and implementation cost. Keep the stricter screen result recorded as failed.

The complete fanout-seven reports confirm the same five clock-buffer violations in all twelve audits. Each buffer has eight loads against the configured limit of seven. Both screen versions have zero antenna violations and zero preceding full-route overflow.

| Final pre-routing metric | Root mode | Fanout seven |
| --- | ---: | ---: |
| Slow functional setup reserve | +0.917259 ns | +0.206176 ns |
| Fast hold slack | +0.125274 ns | +0.073803 ns |
| Standard cells | 43,189 | 44,713 |
| Standard-cell area | 646,244 µm² | 661,917 µm² |
| Timing repair buffers | 12,315 | 13,751 |

The tighter target added 1,436 timing repair buffers and consumed 0.711 ns of estimated slow setup reserve. Even if a separate audit using the original constraint policy clears the clock buffers, the fanout-seven build is a poor route candidate on these measurements. Prioritize a targeted reduction in load on the root-mode U3 B-input cone. Set aside reuse of the global seven setting unless a later controlled run recovers setup margin. Both results remain pre-routing only.

A targeted scratch rewrite shared pin B's rising/falling terms between TX, LINKED_RX and event qualification. Yosys proved all 1,659 lean and 2,868 full pin-unit equivalence points. Isolated lean synthesis reduced direct B-input loads from two to one. Matched flattened root-mode chip synthesis did not reproduce that result: U3 stayed at two loads, U1 stayed at two, and U2 rose from two to three, despite a 48-cell reduction. This mapping uses a local typical Liberty and is a structural proxy for the native flow. The rewrite remains scratch and was not staged for another multi-hour screen.

The native synthesis netlist already has eight direct loads on U3 B: seven combinational inputs and the B history flop. The initial two-load local mapping used Yosys's default ABC strategy and underrepresented the native cone. Reusing the archived DELAY 0 script and ABC constraints locally moved the root-mode proxy to four U3 loads. In that proxy, the B-edge rewrite moves U3 from four to three loads, leaves U2 at four and moves U1 from three to four (37 fewer mapped cells overall). The proxy still misses the native baseline of eight and uses a different Yosys build and synthesis setup. Before a physical screen, test the rewrite at the pinned native synthesis stage with a matched baseline and compare every unit's direct loads.

The pinned native synthesis rerun reproduced the root-mode loads at 7/5/7/8 for U0–U3 (44863436159). B-edge sharing reduced them to 2/4/3/2 (44863438174) with four fewer mapped cells, 29,652 versus 29,656. Both receipts use the same merged config and engine, with only the RX and pin-unit files differing. Commit ff4c0f5 launched full pre-routing screen 44864256912 on the exact synthesis candidate and original fanout policy. Review post-repair margins and violations before routing.

## B-edge RTL regression

The simulation source hashes match the staged inputs from synthesis run 44863438174. The Icarus lean and full pin-unit suites each passed 60/60. The Verilator chip L3 run passed 22/22 with no failures or skips and sigrok enabled for cases with decoder checks. An initial sandbox run returned an empty UART decode after the waveform check passed. The same capture decoded correctly outside the sandbox, and the passing rerun used that environment. These are RTL results. Post-repair timing and electrical checks are pending in run 44864256912.

| Local result | XML SHA-256 |
| --- | --- |
| Lean pin unit | `bb0e02fd49e191e61ecba9f7cb43f09df6b5ef994db335b269a7c985317239f5` |
| Full pin unit | `072a605f5257fab6a3134d9388d1a5f81cfe563e0ed0c91950623fea55738577` |
| Whole-chip L3 | `cdb15f92fd9275dbf279d48ee86c53033c45f1406f04128a26ae22677b2e9d19` |

## Passing B-edge screen and official trial

[Run 44864256912](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44864256912) passed the pre-routing audit with +2.042368 ns estimated slow functional setup reserve, +0.114573 ns fast hold, zero timing or electrical gate failures, zero antenna violations and zero preceding full-route overflow. The final pre-routing state contains 43,173 standard cells and 12,299 timing-repair buffers. Verified the screen result against its trial and engine hashes and matched all screened input hashes to the synthesis artifact. The exact four changed RTL files were published as ad30aad on `tripwire/d192-b-edge`. The unchanged [official GDS workflow 44871062205](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/44871062205) started on that branch. Extracted timing, detailed-route violations and official downstream jobs remain pending.

## B-edge extracted setup failure

Official run 44871062205 completed Build GDS with a setup failure. The
final metrics report zero route DRC, antenna, electrical and KLayout DRC
violations. Fast hold is +0.106438 ns. Precheck, gate-level tests and viewer
were skipped. The slow-corner max-path report shows all six violations
launching from `_50125_`, U0's configuration latch for `PERIOD[1]`.

| Capture register | Slow setup slack |
| --- | ---: |
| U0 BITSYNC `ts_p` | −0.064993 ns |
| Fabric consumer 0 `last_seq` | −0.270084 ns |
| Fabric consumer 1 `last_seq` | −0.239508 ns |
| Fabric consumer 2 `last_seq` | −0.280696 ns |
| Fabric consumer 3 `last_seq` | −0.334733 ns |
| Fabric consumer 8 `last_seq` | −0.890324 ns |

The endpoint names come from the final netlist. The common hold cell
`hold10175` adds 1.090065 ns on the worst setup path. Three downstream
hold cells add another 1.889703 ns on that path. Removing those cells would
change hold closure. The targeted scratch trial uses enabled root-clock
flops for the eight fractional PERIOD bits in the full pin unit, following
the existing IDLE write-edge behavior. Verify the phase behavior and
re-measure hold before any physical adoption.

The fractional PERIOD storage [screen 45889902134](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/45889902134) passed with +1.918533 ns estimated slow functional setup reserve, +0.133569 ns fast hold, zero electrical and antenna violations, and zero preceding full-route overflow. The staged inputs matched the screen's complete candidate digest map. The exact candidate was committed at 9d9d1e1 on `tripwire/d192-period-root`, with only `trw_pin_cfg.v` changed among physical inputs compared with the earlier B-edge trial. The unchanged [official run 45900025983](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/45900025983) started. Extracted timing and downstream checks remain pending.

## Fractional PERIOD extracted result

[Run 45900025983](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/45900025983) completed detailed routing and missed slow setup at −0.831264 ns, with nine violating endpoints. Fast hold was +0.163210 ns. Electrical, antenna, detailed-route DRC and KLayout DRC counts were zero, and the LVS step was clear. Precheck, gate-level test and viewer were skipped.

The extracted reports and final netlist show that all nine failures launch from U0 BITSYNC `drv_b` (`_48304_`) and share `hold10980`. The capture set is U0 BITSYNC `tb[24:22]`, U2 RX `rt[23]`, fabric consumer 0/2/8 `last_seq` and consumer 0/2 `pending_drop_n`. The earlier `PERIOD[1]` latch is absent from the failing path set. The worst `drv_b` to `tb[24]` path includes the common hold cell, several distribution buffers and two downstream hold cells. Evaluate the shared launch and pad-feedback segment before staging any further variant.

All nine failing paths share the distribution prefix ending at
`net12980`. Eight enter the AND3 at `_25188_`, and the U2 RX path enters
its NAND3 counterpart at `_25189_`. Both cells combine the distributed
`drv_b` with the registered SE0 state. A scoped induction proof on the
exact candidate proved `se0_r -> drv` after reset, so the extra
`drv &&` is redundant at `tx_se0`. The one-line variant passed all 60
full pin-unit cases and 54 CI-helper tests. Diagnostic commit c071211
launched [screen 45921497134](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/45921497134)
with only that BITSYNC RTL difference over the prior physical candidate.
The mask-based self-drive comparator prototype remains parked.

The SE0 follow-up [screen 45921497134](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/45921497134) passed the repeated all-corner checks. It reported +2.485875 ns slow functional setup reserve, +0.120712 ns fast hold, zero slew/capacitance/fanout and antenna violations, and zero preceding full-route overflow. All 35 candidate input hashes matched the download. Relative to prior official trial 9d9d1e1, the only physical-input change is the one-line redundant SE0 qualifier removal in `trw_pin_bs.v`. Official GDS workflow bytes match. The screen stops before detailed routing and extraction. The exact follow-up patch is staged locally under `build/` for isolated official qualification.

## SE0 official extracted setup failure

Official run [45926954285](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/45926954285)
on bd023fc completed detailed routing but failed extracted slow setup at
−1.437336 ns, with −19.197251 ns TNS and 52 failing register-to-register
endpoints. Fast hold was +0.150384 ns. Final routing DRC, KLayout DRC,
antenna, electrical and LVS checks were clear. Magic extraction reported
10 illegal overlaps under the existing nonfatal policy. Build GDS failed
and precheck, gl_test and viewer were skipped. The worst reported paths
launch from U0 `bitsync_active` and pass through U0 `a_in`. This is a
different launch cone from the preceding official trial's `drv_b` path.
Next compare the extracted path to the matching screen path across
placement and signoff before choosing an RTL experiment.

### Matching the screen path to extraction

Compared `_47918_/Q` to `_49360_/D` in the slow-corner screen frontier
and the official post-route setup report. All 152 reported pin transitions
match, including both clock paths. The routed netlist identifies the
endpoint as `u_chip.u_fab.u_c8.last_seq`. The slack fell from +2.635313 ns
to −1.437336 ns on this same path.

| Segment | Screen (ns) | Extracted (ns) | Change (ns) |
| --- | ---: | ---: | ---: |
| Launch through clock-to-Q | 1.599 | 1.937 | +0.338 |
| Launch Q to U0 `a_in` driver | 5.876 | 8.030 | +2.155 |
| U0 `a_in` driver to fabric endpoint D | 10.688 | 12.596 | +1.908 |
| Data required time | 20.798 | 21.126 | +0.328 |

The largest individual data-path increments were +0.410 ns at
`_25163_/Y`, +0.342 ns at `_25147_/Y`, and +0.289 ns at `_25040_/Y`.
The degradation spans both the pad-feedback and downstream logic.
Prioritize reducing the mode-to-feedback combinational path while
preserving same-clock pad observation, and measure the downstream
fabric endpoint as well. The matching path provides an extracted
reference for judging a follow-up beyond its prescreen WNS.

A scratch cone experiment moved the BITSYNC mux after ordinary-mode and
BITSYNC-mode output calculations. Yosys SAT proved all four output bits
equivalent for arbitrary cone inputs. Generic mapping grew from 11 to
18 cells, while the longest `bs_on`-to-output depth stayed at four
gates. Pin A data depth grew from two to three gates. The isolated
result did not justify a physical run or production RTL change.

A second scratch experiment replaced the bounded A-pad indexed read with a
decoded 24-way reduction. Yosys proved all nine module equivalence points.
In full-chip generic synthesis with matched source order, the U0
`bitsync_active`-to-`a_in` path stayed at 18 logic levels and cell count rose
from 31,843 to 32,063. The generic mapping did not expose a traceable path
to the extracted fabric D endpoint, so it cannot serve as a proxy for that
part of the path. The change was kept out of physical qualification.

The 52 extracted failing endpoints all launch at U0 `bitsync_active`; 49
reports also pass through U0 `a_in`. The endpoint split is 27 BITSYNC
registers, 14 producer token bits, nine fabric bookkeeping registers and
two RX timer bits. A fabric-only rewrite leaves most failing endpoints
outside its scope. A same-edge `last_seq` toggle was equivalent at all 55
points of the six-source port, but grew the full generic map by 146 cells.
With enable pins included in the depth walk, the mode-to-fabric enable
proxy worsened from 50 to 53 levels. No physical run was scheduled.

A narrower scratch experiment distributed the pin N SE0 override into the
BITSYNC arm alone. Yosys SAT checked the Boolean identity for arbitrary
mode/data inputs. With identical source order, the full generic map grew
from 31,843 to 31,910 cells. Mode-to-`a_in` depth went from 18 to 20 and
mode-to-fabric enable depth from 50 to 53. This output-only rewrite was
rejected before physical screening.

### Remove redundant A-pad index guard

The existing A-pad output already returns idle when the selected index
is unattached. The scratch variant removes a second, inner index guard.
All nine pin I/O equivalence points passed. An Icarus comparison matched
98,304 observations across all pin-A/pin-S codes, idle polarities,
walking pad values and injected unknowns on the pad bus.

With matched source order, the full generic map dropped from 31,843 to
31,807 cells. U0 mode-to-a_in depth dropped from 18 to 17 and mode-to-
fabric enable depth from 50 to 47. These are logic-depth proxies.
The separate diagnostic screen option stages exactly this one-file change
over the previous SE0 candidate. All 35 physical input hashes matched
the staged manifest. No official GDS workflow or production physical
input changed.

The saved qualified official run 44189196098 and the earlier B-edge
official run 44871062205 also each report 10 Magic extraction overlaps
and clear LVS. The SE0 overlap count matches both references. A count
comparison alone establishes no geometric identity.

Exact-candidate whole-chip Verilator L3 with sigrok enabled passed
22/22 with zero failures or skips. Every simulated RTL file matched the
staged screen input manifest. Protocol XML SHA-256:
`5e400c47e650006ba9e800b864043debc5b873296d73358b6a3f7ec9d341db38`.

[A-pad screen 46046756683](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46046756683)
passed with +1.432584 ns slow functional setup reserve, +0.107614 ns
fast hold, and zero electrical, antenna, and preceding full-route
overflow. Compared with SE0 screening, the pre-route setup reserve
fell by 1.053291 ns and the worst reported endpoint moved from U0
pad-feedback/fabric logic to U1's RX timer. Final screened standard-cell
count fell by 486 to 42,492. Matched all 35 staged inputs against the
artifact and isolated official branch. The only physical input change
from bd023fc is trw_pin_io.v. Exact candidate 250589c started
[official GDS 46173741326](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46173741326).
Extracted setup and downstream signoff remain open.

Local proofs used the hash-verified A-pad candidate RTL. The standalone
RX and producer proof passed unbounded ABC PDR and reached its bounded
covers. All five RX and producer fault controls produced counterexamples.
The full pin-unit status queue and sticky-flag integration proof also
passed unbounded ABC PDR, and its bounded covers were reached. The
integration uses the existing static configuration, legal period,
monotonic LIVE, and stable pending-TX premises. This evidence applies
to the isolated candidate. It does not close the formal gate on main.

The separately staged A-pad plus D-193 host guard overlay passed all
22 whole-chip L3 Verilator tests with sigrok enabled, with no failures
or skips. All physical input hashes matched the A-pad screen manifest
apart from the exact host source in e8ecf0a. Protocol XML SHA-256:
`10d996e916655caf2c033b7ce4bc54f6b6ff07a7b8b0f7c0cee4d90acb01e82b`.
The overlay has local functional evidence and awaits physical
qualification.

## A-pad extracted timing result

[Official run 46173741326](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46173741326)
completed detailed routing on 250589c and failed slow setup.
WNS was −0.855685 ns and TNS was −2.738053 ns across five endpoints.
Compared with SE0, WNS improved by approximately 0.582 ns and the
failing endpoint count fell from 52 to five. Fast hold was +0.157383 ns.
Final electrical, antenna, routing DRC, and KLayout DRC counts were
zero and LVS was clear. Magic reported the same ten overlap count under
the existing nonfatal policy. Precheck, GL, and viewer were skipped.

| Path | Screen setup reserve | Extracted setup slack |
| --- | ---: | ---: |
| U0 mode to U1 RX timer bit 21 | +1.432584 ns | −0.855685 ns |
| SRAM read to L0 output reservation | +2.296321 ns | −0.731500 ns |

The other three failing endpoints are bits 19, 22, and 23 of the same
U1 RX timer. Both path groups need attention before another run.

## Follow-up screen comparison

Compare the RX and routine variants separately against screen 46046756683.
Record slack for RX bits 19, 21, 22, and 23 and L0 reservation bit 0 at
the same slow corner, with the same path group and timing constraints.
If synthesis renames an endpoint, establish its logical correspondence
before quoting a delta. Compare fast hold, electrical violations, antenna,
overflow and standard-cell count for each variant, including paths outside
the intended change.

The baseline screen-to-extraction slack losses were 2.288269 ns for RX
bit 21 and 3.027821 ns for L0 reservation bit 0. These are observations
from one design, useful as a scale for the improvements to look for.
Only stock detailed route and extracted signoff can establish closure
for a new candidate. The D-193 host policy still needs separate physical
qualification.

### RX timer screen result

[Screen 46207119577](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46207119577)
passed. All 35 physical inputs matched their hashes. Only
`src/trw_pin_rx.v` differed from A-pad screen 46046756683.

| Screen measurement | A-pad | RX timer |
| --- | ---: | ---: |
| Worst reported slow functional setup reserve | +1.432584 ns | +0.965201 ns |
| Fast hold slack | +0.107614 ns | +0.126395 ns |
| Standard cells after antenna repair | 42,492 | 43,975 |
| Standard-cell area after antenna repair | 641,327 µm² | 656,365 µm² |
| Electrical, antenna, and preceding full-route overflow | 0 | 0 |

All five previously failing extracted endpoints fell outside the RX
variant's five-path functional frontier. The fifth reported path was
+2.069489 ns. The new worst path was U0 `bitsync_active` to channel 3
`last_seq`. Channels 8 and 1 also appeared in the top five from the same
launch signal. The timer rewrite changed the critical path and incurred
1,483 cells and 15,038 µm². The artifact does not report exact slack at
the five original endpoints for this variant. The screen establishes
positive estimated setup, with 0.467383 ns less overall reserve than
A-pad. Detailed routing and extraction were outside this run. Compare
the SRAM variant before choosing the next official candidate.

Exact-screen Verilator L3 passed all 22 cases with sigrok available
and enabled, with zero failures or skips. The 35 input hashes still
matched after replay. Protocol XML SHA-256:
`c291e642c627fd77a9fe3de086910c9b2f2568bd54f91a85fc996f33fbb17d2d`.

### Fractional RX timer prototype

When SHIFT_RX samples, the timer being reloaded has zero whole clocks
remaining. The prototype computes the fractional sum, selects the
appropriate whole-clock reload using its carry, and retains the late
start/tracking select. The integer-only parameter setting keeps a
separate legal implementation. Sequential equivalence against A-pad
passed at FRAC 0, 1, 4 and 8, with 258 proven points at FRAC 8.
The exact prototype UART RX framing test passed on Icarus with sigrok.

| Generic full-design mapping | A-pad | First RX rewrite | Fractional prototype |
| --- | ---: | ---: | ---: |
| Mapped cells | 31,807 | 32,716 | 32,247 |
| U0 BITSYNC mode to U1 RX timer maximum logic levels | 60 | 57 | 25 |
| U0 BITSYNC mode to fabric channels 1, 3 and 8 `last_seq` | 47 | 48 | 47 |
| U0 BITSYNC mode to UO5 logic levels | 10 | 8 | 9 |

Logic depth and generic cell count are synthesis proxies. The
`root-mode-b-edge-period-se0-a-index-rx-split-fraction` diagnostic option
is prepared locally. Its input test verifies that only
`src/trw_pin_rx.v` differs from A-pad. Confirm setup, fast hold, area
and electrical/antenna/overflow checks on the physical screen before
using this variant in stock GDS.

### SRAM arbitration screen result

[Screen 46207121736](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/46207121736)
passed. All 35 physical input hashes matched and only `src/trw_lane.v`
differed from A-pad. Worst reported slow functional setup reserve
fell from +1.432584 ns to +0.708999 ns. Fast hold rose from +0.107614 ns
to +0.120479 ns.
Electrical, antenna and prior full-route overflow were zero.
The design used 43,266 standard cells after antenna repair, up 774.

The new worst path is U0 `bitsync_active` to U0 RX timer bit 20.
Four of the five reported paths end at that timer. The old SRAM
reservation endpoint is absent from the five-path report, so its exact
slack change is unknown. The setup reserve regression gives insufficient
evidence to promote this variant on its own. The prepared fractional RX
timer is the next isolated candidate to screen against A-pad.

The staged fractional candidate passed unbounded ABC PDR and depth-16
cover for both qualified pin-unit variants, including the full
BITSYNC queue oracle. Reproduce this exact-source check with
`python scripts/formal_status_candidate_integration.py --rtl-dir build/fractional-rx-expanded-frontier/src --output build/formal-fractional-rx-receipt`
in the project venv after staging the diagnostic. The runner records
source and instrumented harness hashes. The default candidate proof
and cover also passed after adding the staged-source option.

The exact fractional candidate passed 22/22 Verilator L3 protocol
tests with sigrok enabled and zero failures or skips. The 35 physical
input hashes matched after replay. Protocol XML SHA-256:
`ec93fa01f725a54f9295cfbef37d3b8de8df8052c70d05dac4144e81536e12ba`.

### Combined fractional RX and host guard

Host screen 46292294462 stages the fractional RX candidate with the
exact D-193 host source from e8ecf0a. All 35 physical inputs were
compared against official fractional candidate 2d38880 plus that host
file. The combined candidate passed 22 Verilator protocol cases and
the SRAM rotation case with sigrok enabled, zero failures or skips.
All physical input hashes still matched after replay. XML SHA-256:
`750c25ef6d9deb38e0edb4cb5102f422a38613e680b6da7a3d6a1ded0f344046`.

Promotion also needs D-193's policy-aware host tests, independent model
SRAM write guard and its semantics checks. Those files are already
reviewed on the isolated host-policy branch. The legacy main host test
expects a pin-config write during RUN to succeed; the policy version
checks rejection before halt and success afterward. All seven host
cases and the direct SPI policy probe passed on the combined candidate.
Both 2×4 and 3×6 host formal configurations passed, with all four
guard-removal controls detected in each. Physical qualification remains
open pending the combined screen and stock official hardening.

Combined host screen 46292294462 passed with +2.174902 ns slow
functional setup reserve and +0.127861 ns fast hold. Electrical,
antenna and prior full-route overflow counts were zero. The design
used 43,292 standard cells and 650,083 µm² after antenna repair.
The new worst endpoint is fabric channel 8 last_seq. This improves
worst setup reserve by 0.099037 ns over fractional RX alone.

Published official combined revision 456ae2f on
tripwire/d193-fractional-host-official. All 35 physical inputs match
the screen artifact. Only trw_host.v differs physically from 2d38880.
The branch also carries the policy-aware host tests and independent
model changes. Official GDS run 46298734200 started with the template
jobs intact. Extracted timing and downstream signoff remain open.

### Combined extracted result

Official combined run 46298734200 failed slow setup with WNS
−2.065741 ns, TNS −25.100717 ns and 51 failing endpoints.
Fast hold was +0.096518 ns. Electrical, antenna, route and KLayout DRC
counts were zero, LVS was clear and the existing ten Magic overlaps
remained. Precheck, GL and viewer could not proceed.

Of the 51 failing endpoints, 49 launched at U0 bitsync_active and two
at L1 output token bit 35. Worst was bitsync_active to HOST_OUT channel
8 last_seq. The worst reported RX-only and combined paths each contain
approximately 6.9 ns of buffer cell-arc delay, plus 2.13 and 1.93 ns
respectively in hold-cell arcs. These sums exclude interconnect
increments and cover different worst paths. The repeated launch cone
and similar worst slack point to the shared mode-control/fabric path
as the next repair target. Host policy correctness remains required.

### Synchronization activity-gating candidate

The corrected BITSYNC rewrite passed sequential equivalence at default
and qualified cache settings, full/lean integration proofs and covers,
and all 23 Verilator protocol/rotation cases with sigrok enabled.
XML SHA-256:
`7f11c5cc0553acdda814bb8f69cc69c04a53036d32b050e8413dc0ea482ffdd5`.

Screen 46320393715 passed with +1.827821 ns worst slow setup reserve,
+0.111564 ns fast hold, and zero electrical, antenna and prior routing
overflow. Post-antenna count was 43,088 cells and area 647,744 µm².
Worst path moved to U2 TX timer; U0 mode to HOST_OUT last_seq reported
+2.619181 ns. Overall reserve is lower than the previous combined screen.
Only extracted official results can resolve the effect on routed timing.

Published exact candidate c11d369 on tripwire/d193-active-gating-official
and started official GDS 46339588913. All 35 physical inputs matched the
screen and replay. The only physical change from 456ae2f is trw_pin_bs.v.

Official gating run 46339588913 failed extracted slow setup with
WNS −1.308344 ns, TNS −11.087270 ns and 26 failing endpoints.
This improves WNS by 0.757398 ns over the combined baseline and
reduces failures from 51 to 26. All 26 launch from U0 bitsync_active;
worst endpoint remains HOST_OUT last_seq. Fast hold is +0.179476 ns.
Electrical, antenna, routed and KLayout DRC counts are zero. Existing
Magic overlap count remains ten under the reviewed policy.

The additional 12 RTL Phase 3 cases passed with no skips, including
memory/recovery, ACK bounds, programmed scaling and permutation.
The improvement supports the direction of shortening the mode-to-fabric
cone, but 1.308344 ns of extracted setup deficit remains.

### Pad selector alternatives

Two independently mapped selector rewrites were checked against active
gating at c11d369. A uses eight-pad banks in one prototype and four-pad
banks in the other. Both passed all 53 module equivalence points.
Neither improved the measured full-design mode-to-HOST_OUT/CRC cones.

| Generic mapping | Cells | HOST_OUT levels | CRC levels |
|---|---:|---:|---:|
| Current active gating | 32,233 | 46 | 39 |
| Eight-pad banks | 32,359 | 49 | 42 |
| Four-pad banks | 32,263 | 47 | 40 |

Both alternatives remain ignored scratch diagnostics. Neither is being
promoted to a physical experiment on this evidence.

### Pre-freeze hardware audit, December 3

The newest merged-level/SE0 prototype changes exactly four RTL files
from c11d369: trw_chip, trw_pin_unit, trw_pin_tx and trw_pin_bs.
Its 35 protocol/rotation/memory/ACK/metamorphic cases passed without
failures or skips. Full/lean output transformation proofs pass under
the documented next-mode correspondence, which is separately proved
against the mode-cache update. The source-extracted queue proof also
passes on its exact BITSYNC source with the original failing baseline
and all three semantic fault controls retained.

The required host-write guard is already present in this prototype.
The historical status-queue collision repair is also included. The
original one-unit I2C late-byte STOP limitation remains documented;
the guarded firmware personality has existing recovery evidence and
uses the current hardware. C-pad strict-width cleanup remains an
unadopted warning cleanup, separate from an observed functional bug.

A Phase 3 green GDS run supplies physical qualification for its exact
inputs. Final RTL freeze is a Phase 4 gate and additionally requires
the program-specific proofs, coverage and lockstep obligations already
listed there. Discovering a firmware, checker or proof-tool issue does
not itself imply an RTL change; a demonstrated hardware-contract
failure does. Physical changes after qualification require fresh
hardening. Evidence for later software-only changes should remain
bound to the qualified physical input hashes.

Before adopting this prototype, reconcile the historical CI proof
entry points with the final RTL, publish model/contract/tests alongside
the required host policy, and run the full chip and peer checks on
the selected revision. The exact-source queue CLI added on main
preserves the historical source verification needed for the baseline
control; final CI still needs an explicit immutable baseline fixture
or equivalent binding when the new source replaces main.

### D-195 merged pad-output screen

Screen 47183695685 passed at workflow revision 8e20a14. Compared with
active gating, worst slow setup reserve improved from +1.827821 ns to
+2.924184 ns and fast hold from +0.111564 ns to +0.130740 ns.
Electrical, antenna and prior full-route overflow counts were zero.
Post-antenna cost was 43,167 cells and 649,049 µm², versus 43,088 cells
and 647,744 µm² for active gating. Worst endpoint is now U0 TX er[7]
from a configuration latch. The old mode-launched failures are absent
from the top-25 report. Extracted closure remains unproven.

Official candidate 704d243 on tripwire/d195-merged-pad-official matches
all 35 screened physical input hashes. Official GDS 47197304610 started
with unchanged template jobs. The four RTL changes implement the same
single merged-output transformation over c11d369. The required host
guard and its policy-aware tests/model remain included.

### Current-engine failure and D-196 correction

Official47197304610 failed before placement/routing at GeneratePDN:
PSM-0069 VPWR, with four PSM-0043 SRAM Metal4 obstruction overlaps.
It did not produce a new extracted setup result. The action now selects
LibreLane3.1.0.dev8/PDK e73adb4045731ddec21634146d536380057f6a26 and
support-tools53ac72e47ea11d042505263ca35e0a7683d12a86, whereas the
screen above pinned dev4/PDK89d42ee. That screen is not current-engine
qualification.

D-196 preserves the vendor macro and generates a separate LEF with
four stripe-width apertures in conservative Metal4 obstructions.
The actual hierarchical GDS has no Metal4 within0.21µm of those
apertures. The generated LEF SHA256 is
0095c96a61577d15f8ad3cdde3389978c3f3f45f40e194435b9659e69bcdee7d.
The sole config delta selects this derived LEF. Actual power-grid
checking and all final gates remain enabled; PDN validation and full
current-engine hardening are pending.

The candidate's strict whole-chip lint passes after explicitly
accounting for retained alternate-mode signals. Updated pin harness
supplies bitsync_next and tests production merged/cache parameters;
Verilator lean/full each pass60/60 without failures/skips. Exact queue
proof/cover, original failing baseline and three mutations pass; actual
full/lean integration proof/cover also pass. Historical control source
is now an immutable hash-checked fixture. Maintained helper tests pass
66/66, including real-metal and vendor-corruption rejection controls.
The historical qualified-input audit remains strict; this candidate
cannot claim its baseline's physical qualification.

Local native OpenROAD26Q4 replay on official47197304610's exact pre-PDN ODB
reproduces the original four overlap failures. Loading the derived LEF into
a separate library and swapping the SRAM master, with no other design
change, makes VPWR and VGND connectivity pass. This is a diagnostic package
replay, not the official container's signoff. The hash receipt is
phase3_current_pdn_local_result.json. All120Icarus lean/full pin checks
also pass, zero failures/skips. Candidate54ec314 triggered official
GDS47200778860; lint47200779089 passes. The separate historical
qualified-input guard still rejects the unqualified candidate as designed.

### Official current-engine success: 47200778860

The full official workflow is green at54ec314: GDS, precheck, gl_test
and viewer all pass. GDS job duration2h44m53s. All36 committed physical
inputs are hash-bound in phase3_official_green_47200778860.json; archived
source files match the exact candidate revision. Template jobs are unchanged.

Final setup/hold violations are0at all three corners. Fast/typical/slow
hold slack is+0.146526906/+0.340438909/+0.696669187ns. Aggregate setup
WS is0ns at each corner, not a positive reserve claim. All1000standard
max paths per corner end at borrowing latches; they do not quantify
functional flop/output reserve. A separate read-only extracted timing
audit will measure that reserve with identical20ns/native constraints.

Final electrical(slew/cap/fanout), antenna, power-grid, routingDRC,
KLayoutDRC and LVS counts are all0. Raw Magic illegal overlap count is
also0with the derived LEF; RUN_MAGIC_DRC remains disabled under D-185,
so this is not a claim that all MagicDRC rules ran. Final standard-cell
count43,930; area650,179µm²; reported non-fill utilization57.5653%.

Official gate-level smoke coverage is3/3. Full22-protocol replay47230863512
is launched against this exact successful official netlist with required
independent decoding. Broader Phase3 replay/adoption and current-input
qualification binding remain separate; main RTL is not replaced yet.

### Extracted reserve and full replay both pass

Read-only audit47232256501 passes with actual functional setup reserve
fast+11.726777ns, typical+7.594975ns, slow+0.359268ns. Each report
sorts the worst25paths to2,435flop-data endpoints and24outputs.
The sourceODB, final netlist and extracted SPEF hashes match the exact
official artifact. Fresh ordinary setup/hold slacks reproduce official
values to1fs tolerance; no repair or constraint change is used. Ordinary
all-path setupWS remains0ns because latch borrowing endpoints remain
covered. Positive functional reserve does not replace those checks.

Full routed protocol replay47230863512 passes22/22 with no failures/skips,
on exact netlist84c8f0085091ffebe18b83969f9fd4520014740488f62a643ac0d240f5dded1b,
Tiny Tapeout Icarus13and required sigrok. It is functional gate-level
simulation, not SDF-annotated timing simulation or real hardware evidence.
Compact receipts: phase3_official_functional_timing_47232256501.json and
phase3_official_full_replay_47230863512.json. Qualification/adoption into
main and its complete CI remain the next integration step.

### Parallel final-candidate verification

Five-group Phase3netlist replay47237528033 targets28additional port-level
cases on the exact successful submission: memory/ACK4, personalities6,
recorded captures3, metamorphic13 and independent peer2. The RTL-only
ACK entry monitor and SRAM rotation monitor are explicitly outside GL;
their existing RTL/formal evidence is retained rather than relabeled.

Local routed startup checks pass3/3 on UART/SPI/I2C firmware, checking
pad resolution and2,435resettable flop outputs after loading. Default
compiled images and full host load sequences match for all27programs
between current compiler and official source. The staged matching
D-193model passes74semantics tests; main is not yet changed.

Exact official-netlist peer preflight passes2/2, including measured
1MHzclocking,14read bytes per profile and required sigrok. The initial
sandbox-only attempt produced an empty decode after libusb initialization
was blocked; the same recorded trace decodes outside that sandbox and
the complete rerun passes. No waveform or checker relaxation was used.

The status integration proof now explicitly enables production merged
outputs for full/lean qualified tasks. Both unbounded safety proofs and
both depth16cover tasks pass, retaining all existing assertions and
adding the explicit static next-mode/cache premise. A separate maintained
proof checks full/lean output equivalence under next-mode correspondence
and derives that correspondence from actual native configuration and
chip expressions. All four unbounded proofs pass; wrong level, suppressed
SE0and ignored mode-write controls fail as required. These are scoped
properties, not whole-chip proofs. Receipts bind every RTL input to the
green official source; see phase3_final_production_integration_formal.json
and phase3_final_merged_output_formal.json. No physical input changed.


### Integration qualification

Showcase workflow 47237528033 passes all five groups and its aggregate:
28 selected cases, zero failures/skips, exact official netlist and required
sigrok. The final-core FPGA build also passes internal 50 MHz timing:
+3.157 ns setup, +0.037 ns hold, zero routing errors and DRC findings.

The integration preserves all 36 qualified physical input hashes and the
four official workflow files. Only the approved D-185/D-196 config policy
is admitted; current evidence includes successful official jobs, positive
functional reserve, unchanged hold limits and both complete routed replays.
Twenty new qualification tests reject bad metrics, missing corners,
insufficient hold, mismatched identities and unauthorized config changes,
even when receipt hashes are updated. All 103 helper tests pass.

Historical screen staging tests now use an immutable checkout of
`fc1e7a15bc669505062754cd57a57c519b94d02e`, rather than applying old patches
to the new production RTL. The current repository audit still checks the
current source. For local helper reproduction, create a detached worktree
at that revision and set `TRIPWIRE_HISTORICAL_ROOT` to its absolute path
when running `PYTHONPATH=scripts/ci python -m pytest -q scripts/ci`.
The old dev4 screen remains historical evidence, not current qualification.

## Main adoption and remaining acceptance — December 4

The qualified physical inputs are adopted on main at `aa4a243`. Official main run [47246278170](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278170) is running. The required scoped formal checks passed on that revision in [47246278262](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47246278262); the [formal acceptance receipt](phase3_main_formal_acceptance.json) records the source bindings and per-property limits. Unit CI exposed an omitted policy-aware host test, corrected by test/docs-only follow-up `258f1f4`; local host suites pass 7/7 on each simulator. The full corrected unit workflow is [47247559767](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/47247559767). The follow-up leaves the running GDS and all physical inputs unchanged.

After the official run completes:

1. Require all four official jobs to succeed, inspect final violation counts and actual detailed-routing duration, and bind its physical source inventory to the qualified manifest.
2. Retrieve the final netlist, ODB and extracted SPEF. Compare their hashes, constraints and PDK/model identity with the already qualified official artifacts. Source equality alone does not establish artifact equality.
3. Use the existing read-only timing audit against run `47246278170` to measure functional setup reserve and reproduce its corner slack. Keep the ordinary latch-limited setup result separate from the functional reserve. No repair or constraint change is permitted.
4. Determine replay reuse from exact netlist, cell-model and test/program identity. If those inputs differ, run the maintained 22-case protocol and 28-case Phase 3 workflows with `official_run=47246278170` and `expected_branch=main`. If they are byte-identical, record the identity transfer to the existing successful receipts; do not claim a new replay ran. No equivalence or pass is assumed before inspecting the artifacts.
5. Require corrected unit CI and the other main checks to pass before closing the final exit gate and completing the phase summary.

## Main official qualification result

Official main run 47246278170 passed GDS, precheck, gl_test and viewer. All required final violation counts are zero. All 10 prechecks and 3 official GL tests pass. The GDS job took 2h48m41s; detailed routing took 1h22m15.154s. Read-only audit 47268837447 passes: functional setup fast +11.726777 ns, typical +7.594975 ns, slow +0.359268 ns; hold fast +0.146526906 ns, typical +0.340438909 ns, slow +0.696669187 ns. Aggregate setup remains 0 ns because of the documented latch endpoints. [Main acceptance](phase3_main_official_green_47246278170.json), [fresh timing](phase3_main_functional_timing_47268837447.json).

Final netlist and routed ODB match the qualified candidate byte for byte. Parsing both GDS streams and zeroing only BGNLIB/BGNSTR timestamps produces identical bytes; removing only SPEF DATE records also produces identical content. Thus the GDS hash difference represents timestamps, not changed geometry. All 36 source physical inputs match; 25 are also embedded in the GDS logs and match independently. Remaining inputs are bound to the official source commit rather than falsely described as embedded files.

Four replay software files differ: tools/tripc/__main__.py, compiler.py, service.py and tests/test_service.py. The old replay cannot be reused as an unchanged complete software-input receipt. Full protocol 47269784566 and showcase 47269784558 now run against the successful main GDS with expected_branch=main. Both are progressing without a reported failed job. These are functional netlist checks, not new hardening.

## Current-source replay refresh complete

Protocol 47269784566 and showcase 47269784558 both completed successfully. Aggregates record 22/22 and 28/28 with no selected failures/skips. Independent checks verify all protocol XML names, every showcase group/case inventory, exact official main source/netlist/PDK identity and all 185 source-bound software inputs. The active manifest is updated to these successful main receipts, with the original historical candidate records preserved. Repository audit and all 103 helper tests pass. Final evidence-commit unit 47270260626 still has Icarus running after Python/Verilator success; no additional hardware or GDS run is required.

## Phase 3 exit accepted

Latest unit 47270260626 completed successfully across Python, Icarus and Verilator. All six push workflows are green on validated main6f9c4aa. The final 22/28-case replay receipts and current-main qualification manifest are verified, with all103helpertests passing. All11exititems have evidence; Phase3is closed against that validated revision. This closing publication changes only documentation/evidence; its ordinary CI is checked before Phase4implementation. No further physical change or GDS run was introduced for closure.
