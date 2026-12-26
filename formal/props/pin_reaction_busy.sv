`include "trw_defs.vh"
`include "reaction_fixture.vh"
// The 7-clock reaction in a busy lane. As pin_reaction.sv, but everything around the watched rule is free:
//   - the slots after it hold any rules, and the slots before it are empty;
//   - the SRAM returns any word in any clock, so any routine may run, and lane 1 may do anything with the memory;
//   - every other channel producer and consumer does anything, and so do the host's writes to the lane.
// Three conditions remain, all visible below: the watched rule is urgent and its own condition on STATE and the
// flags holds, nothing else in the lane writes to its output, and one edge arrives on a quiet pin.
module pin_reaction_busy(input wire clk);
    reg [1:0] boot = 0;
    always @(posedge clk) if (boot != 3) boot <= boot + 1'b1;
    wire rst_n = boot != 0;
    wire running = boot == 3;
    (* anyseq *) reg trigger;
    reg external_level = `REACTION_INITIAL_LEVEL;
    reg triggered = 0;
    (* anyconst *) reg [3:0] any_position;
    wire [3:0] position = any_position < 12 ? any_position : 4'd0;
    reg [3:0] age = 0;
    always @(posedge clk) begin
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
    (* anyconst *) reg [12*`TRW_SLOT_BITS-1:0] other;
    // The watched rule may look at STATE and the flags in any way.
    (* anyconst *) reg w_se;
    (* anyconst *) reg [3:0] w_sv, w_fm, w_fv;
    // Any word, but an OUT to O0 becomes an OUT to O1.
    (* anyseq *) reg [15:0] any_word;
    wire out_to_o0 = any_word[15] && any_word[`TRW_RT_SUB_MSB:`TRW_RT_SUB_LSB] == `TRW_RT_SUB_OUT
                  && !any_word[`TRW_RT_OUT_PORT_LSB];
    wire [15:0] mem_word = any_word | ({15'd0, out_to_o0} << `TRW_RT_OUT_PORT_LSB);
    (* anyseq *) reg host_write;
    (* anyseq *) reg [2:0] host_what;
    (* anyseq *) reg [15:0] host_value;
    (* anyseq *) reg [8:0] any_valid, any_seq, any_load, any_take;
    (* anyseq *) reg [161:0] any_token;
    (* anyseq *) reg [8:0] any_we;
    (* anyseq *) reg [3:0] any_sel, any_accept;
    (* anyseq *) reg any_en, any_tap;
    (* anyconst *) reg first_turn;
    reg turn = 0;
    always @(posedge clk) turn <= !turn;
    wire my_slot = turn ^ first_turn;
    wire [3:0] state, flags;
    wire [2:0] pend;
    wire rir_valid;
    genvar s;
    generate for (s=0;s<12;s=s+1) begin
        // Any rule, but one that would write to O0 writes to O1 instead. (CALL writes to no output.)
        wire [`TRW_SLOT_BITS-1:0] any = other[s*`TRW_SLOT_BITS +: `TRW_SLOT_BITS];
        wire to_o0 = any[`TRW_SLOT_DST_MSB:`TRW_SLOT_DST_LSB] == `TRW_DST_O0
                  && any[`TRW_SLOT_OP_MSB:`TRW_SLOT_OP_LSB] != `TRW_OP_CALL;
        wire [`TRW_SLOT_BITS-1:0] legal = any ^ ({{(`TRW_SLOT_BITS-3){1'b0}},
            to_o0 ? `TRW_DST_O0 ^ `TRW_DST_O1 : 3'd0} << `TRW_SLOT_DST_LSB);
        assign slots[s*`TRW_SLOT_BITS +: `TRW_SLOT_BITS] = s < position && !`REACTION_RIVAL ? 0 : s != position ? legal :
            image[0] | ({{(`TRW_SLOT_BITS-1){1'b0}}, w_se} << `TRW_SLOT_SE_LSB)
                     | ({{(`TRW_SLOT_BITS-4){1'b0}}, w_sv} << `TRW_SLOT_SV_LSB)
                     | ({{(`TRW_SLOT_BITS-4){1'b0}}, w_fm} << `TRW_SLOT_FM_LSB)
                     | ({{(`TRW_SLOT_BITS-4){1'b0}}, w_fv} << `TRW_SLOT_FV_LSB);
    end endgenerate
    reg [`TRW_PC_BITS-1:0] config [0:1];
    initial $readmemh("pins.hex", config);
    reg [15:0] k_word [0:0];
    initial $readmemh("k.hex", k_word);

    assign p_valid = {any_valid[8:6],lane_valid,any_valid[3:1],rx_valid};
    assign p_seq = {any_seq[8:6],lane_seq,any_seq[3:1],rx_seq};
    assign p_load = {any_load[8:6],lane_load,any_load[3:1],rx_load};
    assign p_tok = {any_token[161:108],lane_token,any_token[71:18],rx_token};
    assign take = {any_take[8:6],tx_take,any_take[4:2],lane_take};
    // Consumer 0 (the lane's I0) and consumer 5 (the output pin unit) are set up in the first clock and then left alone.
    wire first = boot == 1;
    wire [8:0] fabric_we = first ? 9'd33 : (any_we & ~9'd33);
    trw_fabric fabric(
        .clk(clk), .rst_n(rst_n), .p_valid(p_valid), .p_seq(p_seq),
        .p_load(p_load), .p_tok(p_tok), .take(take), .avail(avail), .head(head),
        .all_taken(released), .cfg_we(fabric_we),
        .cfg_en(first || any_en), .cfg_tap(!first && any_tap), .cfg_sel(first ? 4'd0 : any_sel),
        .cfg_accept(first ? 4'b1111 : any_accept),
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
        .out_tok(lane_token), .out_load(lane_load), .my_slot(my_slot),
        .mem_rdata(mem_word), .mem_en(), .mem_we(), .mem_addr(), .mem_wdata(),
        .host_we(host_write), .host_sel(host_what), .host_wdata(host_value),
        .dbg_regs(), .dbg_state(state), .dbg_flags(flags), .dbg_pend(pend), .dbg_rpc(),
        .dbg_rir_valid(rir_valid), .dbg_rir(), .dbg_rz()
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
    // The rule's own condition must hold from the edge on, until it has fired. A run where it does not is not judged.
    reg fired = 0, excused = 0;
    wire holds = (!w_se || state == w_sv) && ((flags ^ w_fv) & w_fm) == 0 && ({1'b0, pend} & w_fm) == 0;
    always @(posedge clk) begin
        if (lane_take[0]) fired <= 1;
        if (triggered && !fired && !holds) excused <= 1;
    end
    reg [3:0] steps = 0;                                    // clocks in which a routine step waited
    always @(posedge clk) if (running && rir_valid && steps != 15) steps <= steps + 1'b1;
    // The surroundings are really busy. Each of these must be reachable; the script asks for them one by one.
    wire [3:0] reachable = {
        age == 7 && lane_valid[1] && w_se && w_fm != 0,     // the lane's other output is in use, the rule has a condition
        triggered && lane_take[0] && rir_valid,             // a routine step waits in the clock in which the rule is chosen
        age == 7 && position == 10 && steps > 2,
        age == 7 && position == 0 && steps > 2};
    always @(posedge clk) if (running && !excused) begin
`ifdef REACTION_REACH
        assert(!reachable[`REACTION_REACH]);
`else
        if (!triggered) assert(pad_out[0]==`REACTION_INITIAL_LEVEL);
        if (age >= 7) assert(pad_out[0]==`REACTION_RESPONSE_LEVEL && pad_oe[0]);
        assert(!rx_overrun && !tx_overrun && !rx_late);
`endif
    end
endmodule
