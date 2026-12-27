// The gate-level bench of test_internal/chip with the layout's delays loaded at the start.
`timescale 1ns/1ps
module delays;
    reg [8*512-1:0] list;
    initial begin
        if (!$value$plusargs("delays=%s", list)) begin $display("no +delays=LIST"); $finish(1); end
        $path_delays(list, `TB.u_dut);
    end
endmodule
