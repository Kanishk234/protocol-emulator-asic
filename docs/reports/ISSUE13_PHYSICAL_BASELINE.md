# Issue #13 — physical baseline and measurement research

Status: scoped research and measurement tooling only. Related to [#13](https://github.com/Kanishk234/protocol-emulator-asic/issues/13); do not close. No RTL, physical config, constraints, firmware, acceptance checks, official workflows, or historical qualification receipts are changed. No integrated or silicon signoff.

## Exact-source inventory (2026-12-25)

- Remote main inspected: `8335e4c7386214ca7fb1226cbbc4691f5e5bd24f`, tree `346ae1819a9326adef3e5eab443651a6c8f71ce3`.
- Stock historical qualified source `900aa40a4713ff56fa6e3bf7907ffa818d706b71`: [GDS 51429060071](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51429060071), [timing 51461981663](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51461981663), [protocol 51461985884](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51461985884), [showcase 51461990642](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51461990642). All four GDS jobs passed; same source/netlist bound by receipts. Stock NL SHA256 `00f1e03fbb3b81d0828894f39eea6916e0af812ca094cb048ec1dcb652c7a4bd`. Local archive independently matched all 37 Git blobs (src, macro, info.yaml, gds workflow), 36 manifest physical SHA256 entries and workflow hash. Live main differs only in info.yaml author metadata within this inventory; raw manifest hash is still different, so do not restamp historical receipts. Software/test/formal/script path changes remain separate.
- Experimental PR #17 historical source `1c877faf2cb799cf5f8663eac9db6965fc5b133f`: [GDS 51743611997](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51743611997), [timing 51761732248](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51761732248), [protocol 51761784360](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51761784360), [showcase 51761832152](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51761832152). NL SHA256 `2de6de6ba5a2c62bb36811076ad39e0495b72779f71070f058b379be1642cc76`. This is a separate design with nine physical-inventory path differences vs main. OD config timing-flop change is not a proven stock optimization.
- v1.1.0 historical `a04661389a8c6cf2ca8123534ca801d7d2bfed6d`, [GDS 51506495934](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51506495934), [area ledger](AREA.md): 44,068 std cells, 2,436 flops, 2,062 latch bits; 57.67% utilization, zero global overflow, M3 usage 52.08%, 55 min detailed route. Timing repair 12,137 buffers and delay cells, 145,061 µm² (~21% cell+SRAM area), including 4,749 delay cells. Same hardware blobs as stock except info.yaml metadata vs inspected main; not new measurements.
- Flow: IHP CMOS5L, LibreLane 3.1.0, PDK e73adb4045731ddec21634146d536380057f6a26; 8x4 tiles, 20 ns, 2 lanes/4 pin units/one 512x16 macro. Preserve D-184/D-185/D-196 constraints, SRAM placement, PDN and qualified latch policy. KLayout full GDS DRC checked; Magic full DRC excluded per documented policy. Gate-level replays functional without SDF.

| Metric | Stock historical | PR17 historical | Current main / candidate |
| --- | ---: | ---: | --- |
| Ordinary all-endpoint setup WS fast/typ/slow ns | 0/0/0 | 0/0/0 | Not freshly measured |
| Functional setup reserve fast/typ/slow ns | 11.677567/7.609645/0.571722 | 11.622587/7.354310/0.029035 | Not freshly measured |
| Hold WS fast/typ/slow ns | 0.108252/0.314862/0.683202 | 0.143936/0.361469/0.766979 | Not freshly measured |
| Setup/hold / routing/KLayout/LVS/antenna/electrical/grid violations | zero | zero | Not freshly measured |
| TNS / detailed path composition | Not measured in inspected receipts | Not measured in inspected receipts | Not measured |
| Reported area field (not mapped cell sum) | 1,198,260 µm² | 1,198,260 µm² | Not measured |
| Routed function protocol/showcase | 22/22, 28/28 | 22/22, 28/28 | Not freshly measured |
| Workload power, energy per delivered byte, matched physical latency | Not measured | Not measured | Not measured |

Positive functional reserve excludes latch endpoints; ordinary setup WS remains zero. PR17 slow reserve is just 29.035 ps (0.145% period); the difference from stock does not isolate OD as the cause. Source-bound historic timing reports exist as artifacts 17717172220 and 17838823202; the raw path contents were not inspected locally. Logs alone don't identify critical start/end, clock skew, cell vs routing delay, fanout or hotspot. Do not invent those values. Local environment did not support fresh synthesis or route; no new GDS jobs started.

## Research and independent ranking

Industry sources: [OpenROAD Resizer](https://openroad.readthedocs.io/en/latest/main/openroad/rsz/README.html) for targeted fanout/RC and setup/hold; [Global placement](https://openroad.readthedocs.io/en/latest/main/openroad/gpl/README.html) for RUDY/routability diagnostics; [OpenSTA examples](https://github.com/The-OpenROAD-Project/OpenSTA/blob/master/doc/Examples.md) for activity annotation; [Peh and Dally HPCA 2001](https://people.eecs.berkeley.edu/~kubitron/cs258/handouts/papers/dally-specmodel.pdf) for explicit pipeline/credit tradeoffs; [Cisco Nexus 3550-F](https://www.cisco.com/c/en/us/products/collateral/switches/nexus-3550-series/datasheet-c78-743963.html) for distinction between direct and aggregating routes (vendor product metrics not chip predictions).

Recent research: [Pilato, 2026](https://arxiv.org/abs/2612.09567) equivalent-flow perturbations and statistical robustness; [Chen/Han PPAPlace 2026](https://arxiv.org/abs/2608.13790) post-GRT screening; [Shi et al. DATE 2025](https://arxiv.org/abs/2503.11674) path-centric placement; [Fang et al. E-Layout 2026](https://arxiv.org/abs/2610.26432) local equivalence-preserving physical restructuring; [Huang et al. 2026](https://arxiv.org/abs/2608.30954) clock-gating gate-level hazards; [IHP comparison 2026](https://arxiv.org/abs/2512.06122) matched activity and model scope. These use distinct designs, libraries/flows and workload assumptions; no transfer of measured improvements.

Independent ordinal ranking (timing/30, area/congestion/20, power/20, correctness/20, feasibility/10):
| Candidate | Score | Next gate |
| --- | ---: | --- |
| Localize/reduce timing repair burden without reducing required hold/setup targets | 67 | Actual min paths, repair instance/region topology |
| Same-cycle critical logic cone restructuring | 65 | Actual top extracted paths, formal equivalence |
| Single positive post-GRT setup repair target diagnostic | 53 | Justified timing repair mechanism; all constraints and acceptance fixed; fresh decision and qualification |
| Activity-justified operand isolation | 50 | Real annotated toggle/trace data, no latency change |
| Localized congestion-driven placement | 49 | Fresh physical hotspot evidence; historical overflow zero |
| Retain stock | 30 | Immediate recommended fallback despite no incremental benefit |

Scores are pre-measurement leverage, not PPA deltas. No candidate RTL or config adopted. SRAM/lane scheduling and compact host variants await owner review; pipeline changes require explicit latency-contract tradeoff.

## Activity diagnostic (not full-chip power)

`scripts/ci/physical_activity.py` reads only exact, SHA-allowlisted stock 512x16 Liberty models and a complete pre-rising-edge macro-pin ledger, including MEN=0. Record a CSV header `time_ns,A_MEN,A_WEN,A_REN` with canonical integral ns and every edge in a half-open interval at 20ns. Caller must verify source, waveform/ledger generator, exact hierarchy, BIST disabled, workload and scoreboard independently. No waveform is supplied in this PR. The tool estimates the *A_CLK internal-power arcs only* using the joint enable states, not independent marginal probabilities. Stock WEN/REN complementary, fall arcs zero. Library leakage is a model parameter, not workload measurement. Does not sum data/control pins, nets, clock tree or standard-cell energy. Does not claim power per byte.

```sh
python scripts/ci/physical_activity.py macro/RM_IHPSG13_1P_512x16_c2_bm_bist/RM_IHPSG13_1P_512x16_c2_bm_bist_typ_1p20V_25C.lib edges.csv --start-ns 0 --end-ns 80 --first-edge-ns 5 --source-sha <exact-commit>
python -m unittest discover -s scripts/ci -p test_physical_activity.py -v
```

Synthetic test only: four edges, one read, one write and two disabled edges, 43.8723 pJ / 80ns = 548.40375 µW estimated clock-arc mean. Eleven tests passed against real vendored corner models and synthetic fixtures, including malformed/duplicate/missing/unknown/state/interval, strict CSV and changed model negative controls. Independent review found input validation gaps and corrections were tested. Actual workload power remains unmeasured.

## Integration gate

Recover exact source raw timing artifact reports and inspect top-N paths, corner/resolved libraries/SDC, setup/hold, logic depth, cell vs net delay, skew, clock uncertainty and repair distribution. For power, freeze idle/sparse, active SRAM, individual UART/SPI/I2C, simultaneous, latency/recovery/contention workloads; preserve scored successful deliveries, window, VCD/SAIF plus routed netlist/Liberty/SDC/SPEF. Use actual annotation coverage and group estimates, don't double count the macro diagnostic, report unsupported data as not measured. Energy/byte = window energy / successful bytes only. No unapproved clock gating/constraint relaxation. Complete full fresh physical qualification on approved integrated #10/#11/#14 selection, preserve prior digital jobs including both compiler monitors, all eight protocol jobs, both SRAM suites and formal/synthesis checks, fairness, stock regressions, GDS/precheck/LVS/DRC, routed functional suites, power. #18 physical board validation remains separate.
