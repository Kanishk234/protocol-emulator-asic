# BITSYNC configuration-delta timing experiment (2026-12-22)

## Scope and motivation

The accepted-functionality BITSYNC draft head 20702e88c734c171daa73f465d1e8731d03cbd17 added the pending flag/abort priority guard. Its physical run [51129529068](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/51129529068) failed at the unchanged 20 ns target, slow 1.08 V/125 C corner, with exactly one setup violation (WNS/TNS -0.0538467064 ns). Hold, route/KLayout DRC and LVS were clear. Precheck/gate-level/viewer did not run. The matched main run [50987834801](https://github.com/Kanishk234/protocol-emulator-asic/actions/runs/50987834801) passed.

Extracted STA reports U0 PERIOD[8] configuration latch (_49951_/Q) to HOST_OUT reader sequence (_51861_/D), arrival 21.145969 ns vs required 21.092123 ns. First arithmetic gates _34081_ and _34848_ combine the PERIOD[8], SAMPLEOFS[8] and cached delta borrow. The subsequent XNOR/AOI/OAI ripple chain makes the configuration-only upper subtraction a concrete candidate for shortening; four inserted hold delay cells also contribute 2.679332 ns. This is not simply a path from the new flag-priority gate. Cause of the P&R variation is not established.

Change only trw_pin_cfg.v's combinational high sample_delta calculation: two 8-bit pieces with an explicit parallel midpoint borrow comparison. Existing configuration latches, gate timing, reset behavior, bit positions, arithmetic widths/result, pin interfaces, BITSYNC priority guard, frequency goal, physical scripts and historical receipts are unchanged. This is an experiment that must pass actual routed STA; equivalence does not establish a physical improvement.

## Deterministic qualification evidence before dispatch

Define a and b as the upper sixteen bits of SAMPLEOFS and PERIOD, c as the cached low-byte borrow. For all legal or arbitrary a, b, c the following two results are identical (17-bit modular signed-difference representation):

```verilog
module split_equiv(input [15:0] a,b,input c,output ok);
wire [17:0] old_sub = {1'b0,a,1'b0} - {1'b0,b,c};
wire [8:0] mid_sub={a[7:0],1'b0}-{b[7:0],c};
wire mid_borrow=(a[7:0]<b[7:0])||((a[7:0]==b[7:0])&&c);
wire [9:0] high_sub={1'b0,a[15:8],1'b0}-{1'b0,b[15:8],mid_borrow};
assign ok=old_sub[17:1]=={high_sub[9:1],mid_sub[8:1]};
endmodule
```

Yosys 0.72+34 (f91aacab1): save as equiv.v, then run:

```sh
yosys -p 'read_verilog equiv.v; prep -top split_equiv; sat -verify -prove ok 1 -show-inputs'
```

PASS: no counterexample for all 33 input bits. Full behavioral trw_pin_cfg module equivalence also passed: 863 cells via direct proof, 24 via induction, total 887/887. Use a copy of the exact prior head src/ as reference/ and current src/:

```yosys
read_verilog -formal -Ireference reference/trw_pin_cfg.v
hierarchy -top trw_pin_cfg
proc; opt; clk2fflogic; opt
rename trw_pin_cfg gold
design -stash gold
read_verilog -formal -Isrc src/trw_pin_cfg.v
hierarchy -top trw_pin_cfg
proc; opt; clk2fflogic; opt
rename trw_pin_cfg gate
design -stash gate
design -copy-from gold -as gold gold
design -copy-from gate -as gate gate
equiv_make gold gate equiv
hierarchy -top equiv
equiv_simple -undef
equiv_induct -undef -seq 4
equiv_status -assert
```

The -formal front-end uses the behavioral clock gate/latch model; clk2fflogic models clocked storage. This is not technology-library timing or gate-level equivalence.

Icarus 14.0 devel, cocotb 2.0.1, seed 4194304, tb_pin FULL=1 FRAC=8, SIM_ASSERT=1 plus existing fixture feature macros, passed 63/63 without skips: test_pin_bs_flag_priority, test_pin_config_boundaries, test_pin_clock_boundaries, test_pin_timer_boundaries, test_pin_long_periods, test_pin_bs, test_pin_bs_b3, test_pin_bs_frame, test_pin_bs_tx and test_pin_bs_wide_frames. Use the repository pin Makefile or equivalent cocotb Icarus runner with these modules. Candidate cfg SHA256 f87ddb30b181a14c5099a7e112d14aa7b59dd921733a1d86e74de1a6eb53d004; XML SHA256 913fd28ef716f0a1a53ef73fed146d42d29c4423edc5976a13bff2196ff29ca1.

## Remaining gates

The original draft baseline/candidate/revert flag-priority check was 8/12, 12/12, 8/12; the timing candidate separately passes the same 12 flag-priority vectors. Native Windows App Control blocks local Verilator executables; no bypass. Require official current-source digital, formal and physical checks, including same-netlist timing, protocol and showcase replays. Do not transfer old qualification manifests or proof receipts to current source, even where the local arithmetic equivalence passes. No clock/constraint relaxation or historical re-stamping. This report is a scoped diagnostic, not signoff.