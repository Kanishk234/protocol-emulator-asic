// PYNQ-Z2 adapter: reset control, host SPI at the overlay's 3.125 MHz, and Pmod B wiring.
`timescale 1ns/1ps
module IOBUF (input I, input T, output O, inout IO);
    assign IO = T ? 1'bz : I;
    assign O = IO;
endmodule

module tb_pynq_core;
    reg clk = 0, host_rst_n = 0, button = 0, cs_n = 1, sck = 0, mosi = 0;
    wire miso, irq, running;
    wire [7:0] pmodb, pmoda;
    wire [3:0] led;
    integer i, edges;
    reg [15:0] got;
    always #10 clk = !clk;
    assign pmodb[0] = 1'b1;     // idle peer levels on ui0, ui1 and ui2
    assign pmodb[2] = 1'b0;
    assign pmodb[5] = 1'b1;

    tripwire_pynq_core dut (
        .clk50(clk), .clk_peer(clk), .control({7'd0, host_rst_n}), .reset_button(button),
        .replay_active(1'b0), .replay_rst_n(1'b0), .replay_ui(8'h10), .replay_uio(8'hFF), .chip_pins(),
        .stream_active(1'b0), .stream_cs_n(1'b1), .stream_sck(1'b0), .stream_mosi(1'b0),
        .uart_txd(1'b1), .peer_sck(1'b0), .peer_mosi(1'b0), .peer_cs_n(1'b1), .iic_sda_low(1'b0), .iic_scl_low(1'b0),
        .spi_cs_n(cs_n), .spi_sck(sck),
        .spi_mosi(mosi), .spi_miso(miso), .irq(irq), .core_running(running),
        .pmodb(pmodb), .pmoda(pmoda), .led(led)
    );

    task shift(input [15:0] value, input integer bits);
        for (i = bits - 1; i >= 0; i = i - 1) begin
            mosi = value[i]; #160; sck = 1; got = {got[14:0], miso}; #160; sck = 0;
        end
    endtask
    task start; begin cs_n = 0; #320; end endtask
    task stop; begin #320; cs_n = 1; #640; end endtask
    task write(input [15:0] address, input [15:0] value);
        begin start; shift(16'h80, 8); shift(address, 16); shift(value, 16); stop; end
    endtask
    task check(input ok, input [8*40-1:0] what);
        if (ok !== 1'b1) $fatal(1, "FAIL: %0s", what);
    endtask
    task check_id;
        begin
            start; shift(16'h00, 8); shift(16'h00FE, 16); shift(0, 8);
            shift(0, 16); check(got == 16'h0102, "version");
            shift(0, 16); check(got == 16'h7157, "id");
            stop;
        end
    endtask

    initial begin
        #200;
        check(!running && pmodb[7] === 1'bz && pmodb[3] === 1'bz && pmodb[1] === 1'bz, "pads released in PS reset");
        host_rst_n = 1; #200;
        check(running && pmodb[7] === 1'b0 && pmodb[3] === 1'b0 && pmodb[1] === 1'b0, "uo pads driven out of reset");
        check(pmodb[4] === 1'bz && pmodb[6] === 1'bz, "uio pads released before load");
        check_id;
        write(16'h30C2, 16'd2);                         // owner of uo2
        start; shift(16'h00, 8); shift(16'h30C2, 16); shift(0, 8); shift(0, 16);
        check(got == 16'd2, "owner readback"); stop;
        button = 1; #100; check(!running, "button resets"); button = 0; #200;
        start; shift(16'h00, 8); shift(16'h30C2, 16); shift(0, 8); shift(0, 16);
        check(got == 16'd7, "reset clears state"); stop;
        check_id;
        check(pmoda[0] === cs_n && pmoda[3] === miso && pmoda[5] === 1'b1, "analyzer mirror");
        $display("PYNQ adapter: PASS"); $finish;
    end
endmodule
