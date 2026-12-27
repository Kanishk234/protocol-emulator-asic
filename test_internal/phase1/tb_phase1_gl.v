// Phase 1 gate-level & SDF harness for frozen tt_um_tripwire (v1.1.0).
// Configured via generated phase1_defs.vh (-DUSE_PHASE1_DEFS -I<work_dir>):
//   `define SDF_FILE "..."     -> $sdf_annotate back-annotation onto u_dut
//   `define SDF_MTM  "..."     -> "MINIMUM" | "TYPICAL" | "MAXIMUM"
//   `define VCD_FILE "..."     -> full DUT-internal VCD dump (gated by $dumpon/$dumpoff!)
//   `define LEDGER_FILE "..."  -> pre-rising-edge SRAM macro A_MEN/A_WEN/A_REN capture
// Note: zero production RTL changes; test harness only.
`default_nettype none
`timescale 1ns / 1ps
`ifdef USE_PHASE1_DEFS
`include "phase1_defs.vh"
`endif

module tb (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       ena,
    input  wire [7:0] ui_drv,
    input  wire       loop0,
    input  wire [7:0] uio_in,
    output wire [7:0] ui_in,
    output wire [7:0] uo_out,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe
);
    assign ui_in = {ui_drv[7:1], loop0 ? uo_out[0] : ui_drv[0]};

    tt_um_tripwire u_dut (
        .clk (clk), .rst_n (rst_n), .ena (ena), .ui_in (ui_in),
        .uo_out (uo_out), .uio_in (uio_in), .uio_out (uio_out), .uio_oe (uio_oe)
    );

`ifdef SDF_FILE
    initial begin
        `ifndef SDF_MTM
        `define SDF_MTM "MAXIMUM"
        `endif
        $display("[phase1] Annotating SDF: %s (MTM=%s)", `SDF_FILE, `SDF_MTM);
        $sdf_annotate(`SDF_FILE, u_dut, , , `SDF_MTM);
    end
`endif

`ifdef VCD_FILE
    initial begin
        $dumpfile(`VCD_FILE);
        $dumpvars(0, u_dut);
    end
`endif

    // Real-time clk->uo_out[0] transition delay probe (proves nonzero SDF back-annotation!)
    realtime last_clk_rise_ps = 0.0;
    integer  uo0_changes = 0;
    always @(posedge clk) last_clk_rise_ps = $realtime * 1000.0;
    always @(uo_out[0]) begin
        if (rst_n === 1'b1 && uo0_changes < 12) begin
            $display("[phase1_delay] uo0=%b t_ps=%0.1f clk_to_uo0_ps=%0.1f",
                     uo_out[0], $realtime * 1000.0, ($realtime * 1000.0) - last_clk_rise_ps);
            uo0_changes = uo0_changes + 1;
        end
    end

`ifdef LEDGER_FILE
    integer fd_ledger;
    initial begin
        fd_ledger = $fopen(`LEDGER_FILE, "w");
        $fwrite(fd_ledger, "time_ns,A_MEN,A_WEN,A_REN\n");
    end
    // Sample pre-edge control pins on the macro's own A_CLK pin in GL (not ideal tb.clk).
    `ifdef GL_TEST
    always @(posedge u_dut.\u_chip.u_sram.sram .A_CLK) begin
        if (fd_ledger)
            $fwrite(fd_ledger, "%0d,%b,%b,%b\n", $rtoi($realtime),
                u_dut.\u_chip.u_sram.sram .A_MEN,
                u_dut.\u_chip.u_sram.sram .A_WEN,
                u_dut.\u_chip.u_sram.sram .A_REN);
    end
    `else
    always @(posedge u_dut.u_chip.u_sram.sram.A_CLK) begin
        if (fd_ledger)
            $fwrite(fd_ledger, "%0d,%b,%b,%b\n", $rtoi($realtime),
                u_dut.u_chip.u_sram.sram.A_MEN,
                u_dut.u_chip.u_sram.sram.A_WEN,
                u_dut.u_chip.u_sram.sram.A_REN);
    end
    `endif
`endif
endmodule

`default_nettype wire
