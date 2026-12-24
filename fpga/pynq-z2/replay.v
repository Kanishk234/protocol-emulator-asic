// Test player: drives every chip input from a recorded simulation and compares every chip output on every
// clock. The recording (scripts/record_replays.py) includes the replies of the simulated devices. They are
// valid replies only while the outputs match, so the first mismatch is the result and later ones follow
// from it.
//
// Stream word: [7:0] ui_in, [15:8] uio_in, [23:16] uo_out, [31:24] uio_out, [39:32] uio_oe, [40] rst_n,
// [41] compare, [42] last word, [63:43] clocks to hold.
//   0x00 CTRL     W [0] enable: 1 fills the FIFO, 0 stops and empties it. [1] start
//   0x04 STATUS   R [0] running, [1] done, [2] ran out of data, [31:16] FIFO words
//   0x08 CLOCKS   R clocks played           0x0C COMPARED  R clocks compared
//   0x10 ERRORS   R clocks that differ      0x14 FIRST     R clock of the first one
//   0x18 EXPECTED R {uio_oe, uio_out, uo_out} there        0x1C ACTUAL R the same pins of the chip
`default_nettype none
module replay #(parameter BITS = 11) (
    (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axi:s_axis, ASSOCIATED_RESET s_axi_aresetn" *)
    input  wire        s_axi_aclk,
    input  wire        s_axi_aresetn,
    input  wire [15:0] s_axi_awaddr,
    input  wire [2:0]  s_axi_awprot,
    input  wire        s_axi_awvalid,
    output wire        s_axi_awready,
    input  wire [31:0] s_axi_wdata,
    input  wire [3:0]  s_axi_wstrb,
    input  wire        s_axi_wvalid,
    output wire        s_axi_wready,
    output wire [1:0]  s_axi_bresp,
    output reg         s_axi_bvalid,
    input  wire        s_axi_bready,
    input  wire [15:0] s_axi_araddr,
    input  wire [2:0]  s_axi_arprot,
    input  wire        s_axi_arvalid,
    output wire        s_axi_arready,
    output reg  [31:0] s_axi_rdata,
    output wire [1:0]  s_axi_rresp,
    output reg         s_axi_rvalid,
    input  wire        s_axi_rready,
    input  wire [63:0] s_axis_tdata,
    input  wire        s_axis_tvalid,
    output wire        s_axis_tready,
    output reg         active,
    output wire [7:0]  ui_in,
    output wire [7:0]  uio_in,
    output wire        rst_n,
    input  wire [23:0] pins
);
    wire clk = s_axi_aclk;
    reg enable, start, running, done, starved;
    reg [31:0] clocks, compared, errors, first;
    reg [23:0] expected, actual;

    wire write = s_axi_awvalid && s_axi_wvalid && !s_axi_bvalid;
    assign s_axi_awready = write;
    assign s_axi_wready = write;
    assign s_axi_bresp = 2'b00;
    assign s_axi_rresp = 2'b00;
    assign s_axi_arready = !s_axi_rvalid;

    // FIFO with a registered output word, so `head` is valid whenever `head_ok` is.
    reg [63:0] mem [0:(1<<BITS)-1];
    reg [63:0] head;
    reg head_ok;
    reg [BITS:0] wr, rd;
    wire [BITS:0] level = wr - rd;
    wire take;
    wire fetch = (level != 0) && (!head_ok || take);
    assign s_axis_tready = enable && !level[BITS];
    always @(posedge clk) begin
        if (s_axis_tvalid && s_axis_tready) mem[wr[BITS-1:0]] <= s_axis_tdata;
        if (fetch) head <= mem[rd[BITS-1:0]];
    end
    always @(posedge clk) begin
        if (!s_axi_aresetn || !enable) begin
            wr <= 0; rd <= 0; head_ok <= 1'b0;
        end else begin
            if (s_axis_tvalid && s_axis_tready) wr <= wr + 1'b1;
            if (fetch) begin rd <= rd + 1'b1; head_ok <= 1'b1; end
            else if (take) head_ok <= 1'b0;
        end
    end

    // The word on the pins now. Outputs are compared at the clock edge that ends each clock.
    reg [42:0] word;
    reg [20:0] left;
    reg drive;
    wire step = !drive || left == 21'd1;
    assign take = running && head_ok && step && !(drive && word[42]);
    assign {rst_n, uio_in, ui_in} = {word[40], word[15:0]};
    reg check;                          // one pipeline stage: compare registered copies
    reg [23:0] want, got;
    reg [31:0] at;
    always @(posedge clk) begin
        check <= running && drive && word[41];
        want <= word[39:16];
        got <= pins;
        at <= clocks;
        if (!s_axi_aresetn) begin
            enable <= 1'b0; start <= 1'b0; s_axi_bvalid <= 1'b0; s_axi_rvalid <= 1'b0; s_axi_rdata <= 32'd0;
            active <= 1'b0; running <= 1'b0; drive <= 1'b0; done <= 1'b0; starved <= 1'b0; left <= 21'd0;
            word <= 43'h10; check <= 1'b0; clocks <= 0; compared <= 0; errors <= 0; first <= 0;
            expected <= 0; actual <= 0;
        end else begin
            if (write) s_axi_bvalid <= 1'b1;
            else if (s_axi_bready) s_axi_bvalid <= 1'b0;
            start <= 1'b0;
            if (write && s_axi_awaddr[4:2] == 3'd0) begin
                enable <= s_axi_wdata[0];
                start <= s_axi_wdata[1] && s_axi_wdata[0];
            end
            if (s_axi_arvalid && s_axi_arready) begin
                s_axi_rvalid <= 1'b1;
                case (s_axi_araddr[4:2])
                    3'd1: s_axi_rdata <= {{(15-BITS){1'b0}}, level, 13'd0, starved, done, running};
                    3'd2: s_axi_rdata <= clocks;
                    3'd3: s_axi_rdata <= compared;
                    3'd4: s_axi_rdata <= errors;
                    3'd5: s_axi_rdata <= first;
                    3'd6: s_axi_rdata <= {8'd0, expected};
                    3'd7: s_axi_rdata <= {8'd0, actual};
                    default: s_axi_rdata <= {30'd0, active, enable};
                endcase
            end else if (s_axi_rready) s_axi_rvalid <= 1'b0;

            active <= enable;
            if (!enable) begin
                running <= 1'b0; drive <= 1'b0; word <= 43'h10;     // chip in reset, host SPI deselected
            end else if (start) begin
                running <= 1'b1; done <= 1'b0; starved <= 1'b0;
                clocks <= 0; compared <= 0; errors <= 0; first <= 0;
            end else if (running) begin
                if (drive) begin clocks <= clocks + 1; left <= left - 21'd1; end
                if (take) begin
                    word <= head[42:0]; left <= head[63:43]; drive <= 1'b1;
                end else if (drive && left == 21'd1) begin
                    running <= 1'b0; drive <= 1'b0; done <= word[42]; starved <= !word[42];
                end
            end
            if (check) begin
                compared <= compared + 1;
                if (want != got) begin
                    errors <= errors + 1;
                    if (errors == 0) begin first <= at; expected <= want; actual <= got; end
                end
            end
        end
    end
    wire _unused = &{1'b0, s_axi_awprot, s_axi_arprot, s_axi_wstrb, s_axi_wdata[31:2], s_axi_awaddr[15:5],
                     s_axi_awaddr[1:0], s_axi_araddr[15:5], s_axi_araddr[1:0]};
endmodule
`default_nettype wire
