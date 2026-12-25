// Testbench for lane scheduling & fairness variant qualification (Issue #11).
// Exposes read-only per-lane arbitration probes identically on Icarus and Verilator.
`timescale 1ns/1ps
`default_nettype none

module tb_lane_fairness (
    input  wire [7:0]  ui_drv,
    input  wire        loop0,
    output wire [7:0]  ui_in,
    output wire [7:0]  uo_out,
    input  wire [7:0]  uio_in,
    output wire [7:0]  uio_out,
    output wire [7:0]  uio_oe,
    input  wire        ena,
    input  wire        clk,
    input  wire        rst_n,
    // Read-only white-box probes (identical hierarchy on Icarus & Verilator)
    output wire [1:0]  wb_run,
    output wire [1:0]  wb_l_en,
    output wire        wb_h_en,
    output wire        wb_s_en,
    output wire        wb_l0_fire,
    output wire        wb_l0_rt,
    output wire        wb_l0_rt_ok,
    output wire [11:0] wb_l0_onehot,
    output wire [11:0] wb_l0_ready,
    output wire        wb_l1_fire,
    output wire        wb_l1_rt,
    output wire        wb_l1_rt_ok,
    output wire [11:0] wb_l1_onehot,
    output wire [11:0] wb_l1_ready
);
    assign ui_in = {ui_drv[7:1], loop0 ? uo_out[0] : ui_drv[0]};
    trw_chip u_chip (
        .ui_in  (ui_in),
        .uo_out (uo_out),
        .uio_in (uio_in),
        .uio_out(uio_out),
        .uio_oe (uio_oe),
        .ena    (ena),
        .clk    (clk),
        .rst_n  (rst_n)
    );
    assign wb_run       = u_chip.run;
    assign wb_l_en      = u_chip.l_en;
    assign wb_h_en      = u_chip.h_en;
    assign wb_s_en      = u_chip.s_en;
    assign wb_l0_fire   = u_chip.g_lane[0].u_lane.fire;
    assign wb_l0_rt     = u_chip.g_lane[0].u_lane.rt_take;
    assign wb_l0_rt_ok  = u_chip.g_lane[0].u_lane.rt_ok;
    assign wb_l0_onehot = u_chip.g_lane[0].u_lane.onehot;
    assign wb_l0_ready  = u_chip.g_lane[0].u_lane.ready;
    assign wb_l1_fire   = u_chip.g_lane[1].u_lane.fire;
    assign wb_l1_rt     = u_chip.g_lane[1].u_lane.rt_take;
    assign wb_l1_rt_ok  = u_chip.g_lane[1].u_lane.rt_ok;
    assign wb_l1_onehot = u_chip.g_lane[1].u_lane.onehot;
    assign wb_l1_ready  = u_chip.g_lane[1].u_lane.ready;
endmodule
