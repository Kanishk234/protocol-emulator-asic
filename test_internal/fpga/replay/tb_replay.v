// The FPGA build of the chip behind replay.v, playing a recording made on the ASIC RTL.
//   +words=FILE (hex), +corrupt=N flips an expected output bit in word N, +stall=1 starves the stream
`timescale 1ns/1ps
`default_nettype none
module IOBUF (input wire I, input wire T, output wire O, inout wire IO);
    assign IO = T ? 1'bz : I;
    assign O = IO;
endmodule
module tb_replay;
    reg clk = 0, rst_n = 0, awvalid = 0, arvalid = 0;
    always #10 clk = ~clk;
    reg [15:0] awaddr = 0, araddr = 0;
    reg [31:0] wdata = 0;
    wire [31:0] rdata;
    wire rvalid, tready, active, chip_rst_n;
    wire [7:0] ui, uio;
    wire [23:0] pins;
    reg [63:0] words [0:4194303];
    reg [1023:0] name;
    integer count, corrupt = -1, stall = 0, index = 0, i;
    reg [31:0] value [0:7];
    wire tvalid = index < count && !(stall != 0 && index > count / 2);
    replay player (
        .s_axi_aclk(clk), .s_axi_aresetn(rst_n), .s_axi_awaddr(awaddr), .s_axi_awprot(3'd0), .s_axi_awvalid(awvalid),
        .s_axi_awready(), .s_axi_wdata(wdata), .s_axi_wstrb(4'hF), .s_axi_wvalid(awvalid), .s_axi_wready(),
        .s_axi_bresp(), .s_axi_bvalid(), .s_axi_bready(1'b1), .s_axi_araddr(araddr), .s_axi_arprot(3'd0),
        .s_axi_arvalid(arvalid), .s_axi_arready(), .s_axi_rdata(rdata), .s_axi_rresp(), .s_axi_rvalid(rvalid),
        .s_axi_rready(1'b1), .s_axis_tdata(words[index]), .s_axis_tvalid(tvalid), .s_axis_tready(tready),
        .active(active), .ui_in(ui), .uio_in(uio), .rst_n(chip_rst_n), .pins(pins)
    );
    tripwire_pynq_core core (
        .clk50(clk), .clk_peer(clk), .control(8'd0), .reset_button(1'b0), .spi_cs_n(1'b1), .spi_sck(1'b0),
        .spi_mosi(1'b0), .spi_miso(), .stream_active(1'b0), .stream_cs_n(1'b1), .stream_sck(1'b0), .stream_mosi(1'b0),
        .replay_active(active), .replay_rst_n(chip_rst_n), .replay_ui(ui), .replay_uio(uio), .chip_pins(pins),
        .irq(), .core_running(), .uart_txd(1'b1), .uart_rxd(), .peer_sck(1'b0), .peer_mosi(1'b0), .peer_cs_n(1'b1),
        .peer_miso(), .iic_sda_low(1'b0), .iic_scl_low(1'b0), .iic_sda(), .iic_scl(), .pmodb(), .ar(), .pmoda(), .led()
    );
    always @(posedge clk) if (tvalid && tready) index <= index + 1;
    task write(input [31:0] data);
        begin @(negedge clk); wdata = data; awvalid = 1; @(negedge clk); awvalid = 0; @(negedge clk); end
    endtask
    task read(input integer which);
        begin
            @(negedge clk); araddr = which * 4; arvalid = 1; @(negedge clk); arvalid = 0;
            value[which] = rdata; @(negedge clk);
        end
    endtask
    initial begin
        if (!$value$plusargs("words=%s", name) || !$value$plusargs("count=%d", count)) $fatal(1, "no +words/+count");
        if ($value$plusargs("corrupt=%d", corrupt)) begin end
        if ($value$plusargs("stall=%d", stall)) begin end
        $readmemh(name, words, 0, count - 1);
        if (corrupt >= 0) words[corrupt] = words[corrupt] ^ 64'h10000;
        repeat (5) @(negedge clk); rst_n = 1;
        write(1); repeat (3000) @(negedge clk);
        write(3); value[1] = 1;
        while (value[1][0]) begin repeat (500) @(negedge clk); read(1); end
        for (i = 1; i < 8; i = i + 1) read(i);
        $display("RESULT done %0d starved %0d clocks %0d compared %0d errors %0d first %0d expected %h actual %h",
                 value[1][1], value[1][2], value[2], value[3], value[4], value[5], value[6][23:0], value[7][23:0]);
        $finish;
    end
endmodule
`default_nettype wire
