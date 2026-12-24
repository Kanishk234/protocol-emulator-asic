// Second top module beside tb_chip (bound into it for Verilator): writes the chip's pins at every clock edge, run-length encoded.
// Each line is one 64-bit word of fpga/pynq-z2/replay.v, with the values the chip samples and drives at
// the edge: {clocks[21], last, check, rst_n, uio_oe, uio_out, uo_out, uio_in, ui_in}.
`timescale 1ns/1ps
module recorder;
    integer file;
    reg [8*1024-1:0] name;
    reg [41:0] held, now;
    reg [20:0] count = 0;
    wire [23:0] out = {tb_chip.uio_oe, tb_chip.uio_out, tb_chip.uo_out};
    reg [1:0] resets = 0;                       // nothing is defined before the first reset
    wire known = (^out !== 1'bx) && (resets == 2'd2);
    initial begin
        if (!$value$plusargs("trace=%s", name)) $fatal(1, "no +trace");
        file = $fopen(name, "w");
    end
    always @(posedge tb_chip.clk) begin
        now = {known, tb_chip.rst_n === 1'b1, known ? out : 24'd0, tb_chip.uio_in, tb_chip.ui_in};
        if (^now[15:0] === 1'bx) now[15:0] = 16'h0010;
        if (count != 0 && (now !== held || count == 21'h1FFFFF)) begin
            $fdisplay(file, "%016x", {count, 1'b0, held});
            count = 0;
        end
        held = now;
        count = count + 1;
        if (tb_chip.rst_n === 1'b0 && resets != 2'd2) resets = resets + 1;
        if (tb_chip.ena !== 1'b1 && tb_chip.rst_n === 1'b1) $fatal(1, "ena is low: not replayable");
    end
    final begin
        $fdisplay(file, "%016x", {count, 1'b1, held});
        $fclose(file);
    end
endmodule
`ifdef VERILATOR
bind tb_chip recorder recorder_i ();
`endif
