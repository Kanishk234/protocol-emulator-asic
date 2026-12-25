// Testbench for SRAM bandwidth & read-efficiency variant qualification (Issue #10).
// Instantiates the unmodified chip top (trw_chip) with behavioral IHP 512x16 SRAM macro.
`timescale 1ns/1ps
`default_nettype none

module tb_sram_bw (
    input  wire [7:0] ui_drv,
    input  wire       loop0,
    output wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire       ena,
    input  wire       clk,
    input  wire       rst_n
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
endmodule
