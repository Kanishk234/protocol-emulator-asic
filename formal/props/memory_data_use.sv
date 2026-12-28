// When do the lane and the host look at the memory's data? Used by scripts/six_faults.py for fault M07.
// Two copies of the block get the same inputs. The memory data are the same only in the clock after the block's own read. In
// every other clock each copy sees a word of its own, which can be anything. If both copies still always do the same, the block
// never uses the data in any other clock. M07 changes the data only after a write, so then nothing can come of it.
// CONTROL is a planted mistake in this check itself: one data word of two is also different after a read. That must be found.
`default_nettype none
`include "trw_defs.vh"
`ifdef CONTROL
`define SAME read && any_a[0]
`else
`define SAME read
`endif

module two_lanes(input wire clk);
    (* anyseq *) reg [12*`TRW_SLOT_BITS+192:0] in;
    (* anyseq *) reg [15:0] data, any_a, any_b;
    (* anyseq *) reg rst_n;
    wire [172:0] out_a, out_b;
    wire [599:0] state_a, state_b;                          // every register of the lane
    wire [1:0]   ret;                                       // "the memory data are what I read"
    reg started = 1'b0, read = 1'b0;
    always @(posedge clk) begin started <= 1; read <= out_a[0] && !out_a[1]; end
    always @* if (!started) assume (!rst_n);
    one_lane a(.clk(clk), .rst_n(rst_n), .in(in), .data(`SAME ? data : any_a), .out(out_a), .state(state_a), .ret(ret));
    one_lane b(.clk(clk), .rst_n(rst_n), .in(in), .data(`SAME ? data : any_b), .out(out_b), .state(state_b), .ret());
    always @(posedge clk) if (started) begin
        assert (out_a == out_b);
        assert (state_a == state_b);
        assert (read || ret == 0);
    end
endmodule

module one_lane(input wire clk, rst_n, input wire [12*`TRW_SLOT_BITS+192:0] in, input wire [15:0] data, output wire [172:0] out,
                output wire [599:0] state, output wire [1:0] ret);
    trw_lane u(.clk(clk), .rst_n(rst_n), .mem_rdata(data), .z_state(state), .z_ret(ret),
        .run(in[0]), .step(in[1]), .my_slot(in[2]), .host_we(in[3]), .host_sel(in[6:4]), .host_wdata(in[22:7]), .time_now(in[38:23]),
        .in_avail(in[40:39]), .out_all_taken(in[42:41]), .in_head(in[78:43]), .k(in[142:79]), .slots(in[143 +: 12*`TRW_SLOT_BITS]),
        .mem_en(out[0]), .mem_we(out[1]), .mem_addr(out[10:2]), .mem_wdata(out[26:11]), .in_take(out[28:27]), .out_valid(out[30:29]),
        .out_seq(out[32:31]), .out_tok(out[68:33]), .out_load(out[70:69]), .dbg_regs(out[134:71]), .dbg_state(out[138:135]),
        .dbg_flags(out[142:139]), .dbg_pend(out[145:143]), .dbg_rpc(out[154:146]), .dbg_rir_valid(out[155]), .dbg_rir(out[171:156]),
        .dbg_rz(out[172]));
endmodule

module two_hosts(input wire clk);
    (* anyseq *) reg [572:0] in;
    (* anyseq *) reg [15:0] data, any_a, any_b;
    (* anyseq *) reg rst_n;
    wire [126:0] out_a, out_b;
    wire [599:0] state_a, state_b;                          // every register of the host and its SPI
    wire ret;                                               // "the memory data are what I read"
    reg started = 1'b0, read = 1'b0;
    always @(posedge clk) begin started <= 1; read <= out_a[0] && !out_a[1]; end
    always @* if (!started) assume (!rst_n);
    one_host a(.clk(clk), .rst_n(rst_n), .in(in), .data(`SAME ? data : any_a), .out(out_a), .state(state_a), .ret(ret));
    one_host b(.clk(clk), .rst_n(rst_n), .in(in), .data(`SAME ? data : any_b), .out(out_b), .state(state_b), .ret());
    always @(posedge clk) if (started) begin
        assert (out_a == out_b);
        assert (state_a == state_b);
        assert (read || !ret);
    end
endmodule

module one_host(input wire clk, rst_n, input wire [572:0] in, input wire [15:0] data, output wire [126:0] out,
                output wire [599:0] state, output wire ret);
    trw_host #(.NL(2), .NU(4), .NC(9)) u(.clk(clk), .rst_n(rst_n), .mem_rdata(data), .z_state(state), .z_ret(ret),
        .csn(in[0]), .sck(in[1]), .mosi(in[2]), .time_now(in[18:3]), .lane_dbg(in[378:19]), .port_state(in[468:379]),
        .dropped(in[540:469]), .overrun(in[544:541]), .late(in[548:545]), .own_q(in[551:549]), .hin_free(in[552]),
        .hout_avail(in[553]), .hout_head(in[571:554]), .host_slot(in[572]),
        .mem_en(out[0]), .mem_we(out[1]), .mem_addr(out[10:2]), .mem_wdata(out[26:11]), .miso(out[27]), .irq(out[28]), .run(out[30:29]),
        .step(out[32:31]), .live(out[33]), .slot_we(out[35:34]), .slot_waddr(out[41:36]), .lane_hwe(out[43:42]), .lane_hsel(out[46:44]),
        .wdata(out[62:47]), .port_we(out[71:63]), .clr_dropped(out[80:72]), .pcfg_we(out[84:81]), .pcfg_waddr(out[89:85]),
        .clr_overrun(out[93:90]), .clr_late(out[97:94]), .own_we(out[98]), .own_waddr(out[102:99]), .own_raddr(out[106:103]),
        .hin_load_req(out[107]), .hin_tok(out[125:108]), .hout_take(out[126]));
endmodule
