// host_stream alone, against a host that always has a token and always has room. Words are queued one at
// a time at every clock of a transfer, so each one meets an empty FIFO. Every word must reach the wire once.
`timescale 1ns/1ps
module tb_host_stream;
    reg clk = 0, rst_n = 0, awvalid = 0;
    reg [15:0] awaddr = 0;
    reg [31:0] wdata = 0;
    wire cs_n, sck, mosi;
    always #10 clk = ~clk;
    host_stream #(.RX_BITS(14), .TX_BITS(4)) dut (
        .s_axi_aclk(clk), .s_axi_aresetn(rst_n), .s_axi_awaddr(awaddr), .s_axi_awprot(3'd0),
        .s_axi_awvalid(awvalid), .s_axi_awready(), .s_axi_wdata(wdata), .s_axi_wstrb(4'hF),
        .s_axi_wvalid(awvalid), .s_axi_wready(), .s_axi_bresp(), .s_axi_bvalid(), .s_axi_bready(1'b1),
        .s_axi_araddr(16'd0), .s_axi_arprot(3'd0), .s_axi_arvalid(1'b0), .s_axi_arready(), .s_axi_rdata(),
        .s_axi_rresp(), .s_axi_rvalid(), .s_axi_rready(1'b1),
        .active(), .cs_n(cs_n), .sck(sck), .mosi(mosi), .miso(1'b1), .irq(1'b1)
    );
    reg [63:0] frame;
    integer bits = 0, sent = 0, got = 0, wrong = 0, phase;
    always @(negedge cs_n) bits = 0;
    always @(posedge sck) begin frame = {frame[62:0], mosi}; bits = bits + 1; end
    always @(posedge cs_n) if (bits == 40) begin
        got = got + 1;
        if (frame[39:0] !== {8'h80, 16'h6000, got[15:0]}) begin
            wrong = wrong + 1;
            if (wrong < 5) $display("push %0d sent %h", got, frame[39:0]);
        end
    end
    task write(input [15:0] address, input [31:0] value);
        begin
            @(negedge clk); awaddr = address; wdata = value; awvalid = 1;
            @(negedge clk); awvalid = 0;
        end
    endtask
    initial begin
        repeat (5) @(negedge clk);
        rst_n = 1;
        write(0, 1);
        for (phase = 0; phase < 700; phase = phase + 1) begin   // a receive takes 668 clocks
            @(negedge cs_n);
            repeat (phase) @(negedge clk);
            sent = sent + 1;
            write(8, sent);
            repeat (1500) @(negedge clk);
        end
        if (wrong != 0 || got != sent) begin
            $display("host_stream: FAIL, %0d wrong words, %0d of %0d sent", wrong, got, sent); $fatal;
        end
        $display("host_stream: PASS, %0d words", got); $finish;
    end
endmodule
