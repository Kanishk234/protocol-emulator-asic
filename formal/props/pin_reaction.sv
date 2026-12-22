`include "trw_defs.vh"
`include "reaction_fixture.vh"
// Verification fixture: one rising-edge -> immediate LEVEL reflex. All routing,
// RX/TX state and pad ownership use native modules from the qualified design.
module pin_reaction(input wire clk);
    reg [1:0] boot = 0;
    always @(posedge clk) if (boot != 3) boot <= boot + 1'b1;
    wire rst_n = boot != 0;
    wire running = boot == 3;
    (* anyseq *) reg trigger;
    reg external_level = `REACTION_INITIAL_LEVEL;
    reg triggered = 0;
    (* anyconst *) reg [3:0] position;
    reg [3:0] age = 0;
    always @(posedge clk) begin
        assume(position<12);
        if (running && trigger) begin
            external_level <= `REACTION_RESPONSE_LEVEL;
            triggered <= 1;
        end
        if (triggered && age != 15) age <= age + 1'b1;
    end
    wire synced;
    trw_sync #(.W(1)) synchronizer(.clk(clk), .d(external_level), .q(synced));
    wire [15:0] pad_out, pad_oe;
    wire [23:0] pads = {8'd0,pad_out[7:0],7'd0,synced};
    wire [8:0] p_valid, p_seq, p_load, take, avail, released;
    wire [161:0] p_tok, head;
    wire rx_free, rx_load;
    wire [1:0] rx_tag;
    wire [15:0] rx_data;
    wire rx_valid, rx_seq;
    wire [17:0] rx_token;
    wire [1:0] lane_valid, lane_seq, lane_load, lane_take;
    wire [35:0] lane_token;
    wire tx_take, tx_level, tx_oe;
    wire rx_overrun, tx_overrun, rx_late, tx_late;
    reg [63:0] now = 0;
    always @(posedge clk) now <= now + 1'b1;
    reg [`TRW_SLOT_BITS-1:0] image [0:11];
    initial $readmemh("slots.hex", image);
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar s;
    generate for (s=0;s<12;s=s+1) begin
        assign slots[s*`TRW_SLOT_BITS +: `TRW_SLOT_BITS] = position==s ? image[0] : 0;
    end endgenerate
    reg [`TRW_PC_BITS-1:0] config [0:1];
    initial $readmemh("pins.hex", config);
    reg [15:0] k_word [0:0];
    initial $readmemh("k.hex", k_word);

    assign p_valid = {3'd0,lane_valid,3'd0,rx_valid};
    assign p_seq = {3'd0,lane_seq,3'd0,rx_seq};
    assign p_load = {3'd0,lane_load,3'd0,rx_load};
    assign p_tok = {54'd0,lane_token,54'd0,rx_token};
    assign take = {3'd0,tx_take,3'd0,lane_take};
    trw_fabric fabric(
        .clk(clk), .rst_n(rst_n), .p_valid(p_valid), .p_seq(p_seq),
        .p_load(p_load), .p_tok(p_tok), .take(take), .avail(avail), .head(head),
        .all_taken(released), .cfg_we(boot == 1 ? 9'd33 : 9'd0),
        .cfg_en(1'b1), .cfg_tap(1'b0), .cfg_sel(4'd0), .cfg_accept(4'b1111),
        .clr_dropped(9'd0), .port_state(), .dropped()
    );
    trw_chan_prod producer(
        .clk(clk), .rst_n(rst_n), .load_req(rx_load), .tok_in({rx_tag,rx_data}),
        .all_taken(released[0]), .free(rx_free), .load(),
        .valid(rx_valid), .seq(rx_seq), .tok(rx_token)
    );
    trw_lane lane(
        .clk(clk), .rst_n(rst_n), .run(running), .step(1'b0), .slots(slots),
        .k({48'd0,k_word[0]}), .time_now(now[15:0]),
        .in_avail(avail[1:0]), .in_head(head[35:0]), .in_take(lane_take),
        .out_all_taken(released[5:4]), .out_valid(lane_valid), .out_seq(lane_seq),
        .out_tok(lane_token), .out_load(lane_load), .my_slot(1'b0),
        .mem_rdata(16'd0), .mem_en(), .mem_we(), .mem_addr(), .mem_wdata(),
        .host_we(1'b0), .host_sel(3'd0), .host_wdata(16'd0),
        .dbg_regs(), .dbg_state(), .dbg_flags(), .dbg_pend(), .dbg_rpc(),
        .dbg_rir_valid(), .dbg_rir(), .dbg_rz()
    );
    trw_pin_unit #(.FULL(1),.USE_LEVEL_CACHE(1),.USE_MERGED_LEVEL(1),
                  .USE_SAMPLE_DELTA(1),.USE_BITSYNC_ACTIVE(1)) rx(
        .clk(clk), .rst_n(rst_n), .restart(1'b0), .live(running),
        .idle_next(`REACTION_INITIAL_LEVEL), .cfg(config[0]), .sample_delta(25'd0),
        .carrier_active(1'b0), .bitsync_active(1'b0), .bitsync_next(1'b0),
        .pads(pads), .tx_avail(1'b0), .tx_tag(2'd0), .tx_data(16'd0), .tx_take(),
        .rx_free(rx_free), .rx_load(rx_load), .rx_tag(rx_tag), .rx_data(rx_data),
        .a_out(), .a_oe(), .n_out(), .n_oe(), .late(rx_late), .overrun(rx_overrun),
        .clr_late(1'b0), .clr_overrun(1'b0)
    );
    trw_pin_unit #(.FULL(0),.USE_LEVEL_CACHE(1),.USE_MERGED_LEVEL(1),
                  .USE_SAMPLE_DELTA(1),.USE_BITSYNC_ACTIVE(1)) tx(
        .clk(clk), .rst_n(rst_n), .restart(1'b0), .live(running),
        .idle_next(`REACTION_INITIAL_LEVEL), .cfg(config[1]), .sample_delta(25'd0),
        .carrier_active(1'b0), .bitsync_active(1'b0), .bitsync_next(1'b0),
        .pads(pads), .tx_avail(avail[5]), .tx_tag(head[107:106]),
        .tx_data(head[105:90]), .tx_take(tx_take),
        .rx_free(1'b1), .rx_load(), .rx_tag(), .rx_data(),
        .a_out(tx_level), .a_oe(tx_oe), .n_out(), .n_oe(),
        .late(tx_late), .overrun(tx_overrun), .clr_late(1'b0), .clr_overrun(1'b0)
    );
    trw_pins #(.NU(4)) owners(
        .clk(clk), .rst_n(rst_n), .own_we(boot==1), .own_waddr(4'd0),
        .own_wdata(3'd1), .own_raddr(4'd0), .own_q(),
        .a_out({2'd0,tx_level,1'b0}), .a_oe({2'd0,tx_oe,1'b0}),
        .n_out(4'd0), .n_oe(4'd0), .pin_a({5'd31,5'd31,5'd8,5'd0}),
        .pin_n({4{5'd31}}), .pad_out(pad_out), .pad_oe(pad_oe)
    );
    always @(posedge clk) if (running) begin
        if (!triggered) assert(pad_out[0]==`REACTION_INITIAL_LEVEL);
        if (age >= 7) assert(pad_out[0]==`REACTION_RESPONSE_LEVEL && pad_oe[0]);
        assert(!rx_overrun && !tx_overrun && !rx_late);
        cover(age >= 7 && pad_out[0]==`REACTION_RESPONSE_LEVEL && pad_oe[0] && position==0);
        cover(age >= 7 && pad_out[0]==`REACTION_RESPONSE_LEVEL && pad_oe[0] && position==11);
    end
endmodule
