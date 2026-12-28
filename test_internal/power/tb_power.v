// Gate-level bench for power estimates: the chip-test bench (tb_chip_gl.v) plus two recorders.
//   dump = 1 : every net of the chip goes to +vcd=FILE, and each clock the SRAM pins go to +sram=FILE.
// The SRAM pins are read 1 ns before each rising clock edge, which is what the macro is about to act on.
`default_nettype none
`timescale 1ns / 1ps
module tb_chip (
    input  wire       clk, rst_n, ena, loop0, dump,
    input  wire [7:0] ui_drv, uio_in,
    output wire [7:0] ui_in, uo_out, uio_out, uio_oe
);
    assign ui_in = {ui_drv[7:1], loop0 ? uo_out[0] : ui_drv[0]};

    tt_um_tripwire u_dut (
        .clk (clk), .rst_n (rst_n), .ena (ena), .ui_in (ui_in),
        .uo_out (uo_out), .uio_in (uio_in), .uio_out (uio_out), .uio_oe (uio_oe)
    );

    reg [8*512-1:0] vcd, sram;
    integer fd = 0;
    initial begin
        if (!$value$plusargs("vcd=%s", vcd) || !$value$plusargs("sram=%s", sram)) begin
            $display("need +vcd= and +sram="); $finish(1);
        end
        @(posedge dump);
        fd = $fopen(sram, "w");
        $fwrite(fd, "time_ps,men,wen,ren,addr,din\n");
        $dumpfile(vcd);
        $dumpvars(0, u_dut);
        @(negedge dump);
        $dumpoff;
        $fclose(fd);
        fd = 0;
    end
    always @(posedge clk) begin
        #19;
        if (fd != 0)
            $fwrite(fd, "%0d,%b,%b,%b,%b,%b\n", $rtoi(($realtime + 1.0) * 1000.0),
                    u_dut.\u_chip.u_sram.sram .A_MEN, u_dut.\u_chip.u_sram.sram .A_WEN,
                    u_dut.\u_chip.u_sram.sram .A_REN, u_dut.\u_chip.u_sram.sram .A_ADDR,
                    u_dut.\u_chip.u_sram.sram .A_DIN);
    end
endmodule
`default_nettype wire
