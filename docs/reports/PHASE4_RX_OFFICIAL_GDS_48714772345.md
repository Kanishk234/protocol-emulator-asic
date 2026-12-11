# RX-only official qualification: setup failure

Official [48714772345](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/48714772345)
at `62bd4bf4` fails slow setup with two paths. Worst slack is
**−0.398676658526 ns**; the other path is **−0.146525 ns**. Both launch at
U0 configuration word0 bit6, the open-drain setting, and end at fabric
consumer `last_seq` flops (`u_c3` and `u_c1`). The worst report traverses
pad-feedback selection and downstream event/publication logic, with several
buffer chains. These legal configuration paths remain timed.

Fast hold slack is **+0.148829786041 ns**. Reported hold, slew, capacitance,
fanout, route DRC, antenna, power-grid, KLayout DRC and LVS violation counts
are zero under the existing documented SRAM/Magic policy. Those results do
not override setup failure. Official precheck/gate replay/viewer qualification
is not established by this run.

The downloaded source files and project config match the RX-only source.
The frozen physical configuration and official workflow jobs were unchanged.
[The receipt](phase4_rx_official_gds_48714772345.json) binds physical inputs,
exact routed reports/netlist and mapped path names. Raw output remains ignored.

The separately confirmed maximum-run BITSYNC flag bug still needs adoption.
That necessary one-expression fix is the next hardware delta to qualify on
a separate branch. It is not claimed to fix these setup paths; its effect
must be measured. Do not rerun an identical failed source or alter timing
constraints/signoff gates to obtain a pass. The older qualified source remains
a historical physical reference with its stated functional limits.
