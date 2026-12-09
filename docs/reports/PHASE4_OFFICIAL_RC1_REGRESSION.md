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

At proposal time, the workflow/helper and acceptance tests were prepared as a
separate diagnostic. Project `src/config.json` and official workflows stayed
unchanged. The later results and disposition are recorded below; the margin
experiment was not adopted.

Trial [48168609766](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48168609766)
reached post-global-routing timing repair in about 27 minutes. Its last
hardening command was `repair_timing -setup -setup_margin 2.0`.
The job hit its 350-minute limit inside that command, before detailed routing.
The final metrics file was absent, so there is no extracted result to compare.

The separate `phase4-rc1-margin-screen.yaml` diagnostic compared 0.5 ns and
1.0 ns targets on the pinned source and toolchain. It did not produce post-
repair STA within its 75-minute budget and did not qualify a candidate for
official GDS.

## Follow-up results and disposition (December 9, 2026)

The 0.5/1.0 ns post-GRT screen (48224326873) and 0.5/1.0 ns placement-margin
screen (48358808653) also ended inside the setup-optimization invocation.
Run 48358808653 explicitly used a 75-minute GNU timeout and both matrix jobs
failed at that cap with exit 137 before post-repair STA. The visible 0.5 ns log
tail still showed OpenROAD optimizer iterations; this was not a reported timing
or DRC gate failure. Its downloaded artifacts did not preserve the failing
step's intermediate state/log, so the exact OpenROAD inner substep is not
established. The placement variant also continued through `STAMidPNR-3`, rather
than stopping after placement. No result from these screens predicts final
timing.

The official `gds.yaml` and frozen `src/config.json` remain unchanged. The
separate margin screens altered the physical recipe, so they are not acceptance
evidence. Disposition: stop setup-margin screens and work from the official
extracted path report. Any physical claim for a subsequent RTL candidate must
come from the unchanged official GDS workflow on that exact candidate commit.

## Current RTL candidate

The local D-211 candidate rewrites the TX `late` predicate as a direct cursor-
versus-delay comparison, targeting the seven U2 fractional-cursor paths above.
It leaves the subtractor for cursor state and underflow behavior intact. The
exact arithmetic property, including its boundary mutation, passes its formal
runner; lean and full TX tests pass 19/19 each, and whole-design Verilator lint
passes. This is not physical timing evidence. `src/config.json` and
`.github/workflows/gds.yaml` remain unchanged; the next physical result must be
from the unchanged official workflow on the exact revision containing D-211.
