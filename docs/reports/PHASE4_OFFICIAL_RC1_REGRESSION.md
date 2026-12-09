# Official rc1 setup regression

[Official run48120028489](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48120028489)
uses combined source f4d7aba3. Hardening reaches final signoff but fails slow
setup; precheck, gate simulation and viewer are skipped. The independent
[review receipt](phase4_official_gds_48120028489.json) binds the raw metrics,
timing report, resolved configuration, final netlist and job log.

| Check | Result |
|---|---:|
| Slow setup WNS | −1.433854ns |
| Slow setup violating paths |8|
| Fast hold worst slack |+0.120082ns|
| Final route/antenna/KLayout/LVS errors |0|
| Required electrical violations |0|

Seven paths run from fabric U2-TX selection to U2's fractional cursor bits.
The eighth runs from U0 pin configuration to a fabric sequence register.
Four inserted hold cells contribute about2.50ns on the worst slow setup path.
They cannot simply be deleted: fast hold remains a requirement.

The passing native diagnostic used LibreLane3.1.0.dev8 and support-tools79afbe46.
Official hardening used3.1.0rc1 and tools1ab70c74. The PDK revision is identical,
and resolved physical configuration matches after removing filesystem paths
and engine metadata. This does not establish binary, generated-SDC or path
name equivalence. The old result does not qualify the newer toolchain.
Midpoint state files also carry inherited corner metrics; those values are
not fresh measurements of every corner after each physical stage.

D-210 proposes one experiment: request2ns of post-global-routing setup repair
margin using the stock optimizer. The20ns clock, SDC, hold targets and signoff
checks stay fixed. The separate workflow pins the observed official action,
engine and support tools, and places source at the same workspace location.
It adds no custom physical Tcl or cell/netlist patch. A separate read-only STA
report retains the positive functional-setup check and verifies that corner
slacks and physical inputs match the completed hardening. More repair can increase
area and congestion; this is an experiment, not a predicted green result.

The workflow/helper and acceptance tests are prepared locally. Project
src/config.json and official workflows are unchanged. If the trial passes,
adopt its one configuration change and rerun official GDS on that commit.
If it fails, inspect the new extracted paths before selecting another target.

Trial [48168609766](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48168609766)
reached post-global-routing timing repair in about 27 minutes. Its last
hardening command was `repair_timing -setup -setup_margin 2.0`.
The job hit its 350-minute limit inside that command, before detailed routing.
The final metrics file was absent, so there is no extracted result to compare.

The separate `phase4-rc1-margin-screen.yaml` diagnostic compares 0.5 ns and
1.0 ns at the same repair stage on the pinned source and toolchain. Each
hardening invocation has a 75-minute budget and stops at post-repair STA.
Review completed reports for timing, electrical violations, antenna counts
and overflow before choosing a full trial. A completed diagnostic run alone
does not qualify the candidate for official GDS.
