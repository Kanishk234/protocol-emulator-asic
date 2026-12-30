// Channels between any sender and any receiver, with the chip's own fabric and its nine senders. For sender SOURCE
// (a parameter, so nine proofs) and all nine receivers at once:
//   1. a receiver is offered a token exactly when it listens to SOURCE and a token that it accepts is not yet taken;
//   2. what it is offered is the last token that SOURCE sent, unchanged;
//   3. SOURCE can not send while a blocking receiver still has a token to take, so nothing is lost or overwritten;
//   4. SOURCE can send again as soon as every blocking receiver is done, so nothing is stuck;
//   5. a receiver that is switched off, or whose `sel` names no sender, is offered nothing;
//   6. a tap that misses a token of SOURCE counts exactly one in its DROPPED, up to 255. A write by the host clears it.
// Free, in every clock: what each sender wants to send, what each receiver takes, and every settings write by the
// host, also in the middle of traffic. CODE is the receiver's `sel` value for SOURCE (15: it has no such wire),
// WIRES the number of senders that it has a wire to.
// Both come from spec/tripwire.yaml, not from the RTL.
module channel_all #(
    parameter SOURCE = 0,
    parameter [35:0] CODE = 36'hfffffffff,
    parameter [35:0] WIRES = 36'h000000000
) (input wire clk);
    reg started = 0;
    always @(posedge clk) started <= 1;
    wire rst_n = started;
    (* anyseq *) reg [8:0] request, take, cfg_we, clear;
    (* anyseq *) reg [161:0] tokens;
    (* anyseq *) reg cfg_en, cfg_tap;
    (* anyseq *) reg [3:0] cfg_sel, cfg_accept;
    wire [8:0] free, load, valid, seq, all_taken, avail;
    wire [161:0] tok, head;
    wire [71:0] dropped;
    genvar g;
    generate for (g = 0; g < 9; g = g + 1) begin : senders
        trw_chan_prod sender(.clk(clk), .rst_n(rst_n), .load_req(request[g]), .tok_in(tokens[18*g +: 18]),
            .all_taken(all_taken[g]), .free(free[g]), .load(load[g]), .valid(valid[g]), .seq(seq[g]),
            .tok(tok[18*g +: 18]));
    end endgenerate
    trw_fabric fabric(.clk(clk), .rst_n(rst_n), .p_valid(valid), .p_seq(seq), .p_load(load), .p_tok(tok),
        .all_taken(all_taken), .take(take), .avail(avail), .head(head), .cfg_we(cfg_we), .cfg_en(cfg_en),
        .cfg_tap(cfg_tap), .cfg_sel(cfg_sel), .cfg_accept(cfg_accept), .clr_dropped(clear), .port_state(),
        .dropped(dropped));

    // The rules above, with their own small bookkeeping. It feeds nothing back into the chip's logic.
    reg sent = 0;
    reg [17:0] last;
    wire sends = request[SOURCE] && free[SOURCE];
    always @(posedge clk) if (sends && rst_n) begin sent <= 1; last <= tokens[18*SOURCE +: 18]; end
    wire [8:0] waits;                                       // blocking receivers with a token still to take
    generate for (g = 0; g < 9; g = g + 1) begin : receivers
        reg off = 1, listens = 0, tap = 0, open = 0;                 // open: a token was sent and is not yet taken or skipped
        reg [3:0] accept = 0;
        reg missed = 0, cleared = 0, watched = 1;
        reg [7:0] before = 0;                               // DROPPED is 0 after a reset
        wire wired = CODE[4*g +: 4] != 4'd15;
        wire offered = listens && open && accept[last[17:16]];
        assign waits[g] = listens && open && !tap;
        always @(posedge clk) if (rst_n) begin
            if (cfg_we[g]) begin
                off <= !cfg_en || cfg_sel >= WIRES[4*g +: 4];
                listens <= cfg_en && wired && cfg_sel == CODE[4*g +: 4];
                tap <= cfg_tap;
                accept <= cfg_accept;
                open <= sends;                              // new settings start with the next token
            end else if (sends) open <= 1;
            else if (listens && open && (take[g] || !accept[last[17:16]])) open <= 0;
            missed <= offered && tap && !take[g] && sends && !cfg_we[g];
            cleared <= clear[g]; before <= dropped[8*g +: 8]; watched <= listens || off;
            if (watched) assert(dropped[8*g +: 8] == (missed ? before + (before != 8'd255) : cleared ? 8'd0 : before));
            if (listens) assert(avail[g] == offered);
            if (off) assert(!avail[g]);
            if (offered) assert(head[18*g +: 18] == last);
            if (sends) assert(!waits[g]);
            cover(CODE[4*g +: 4] == 4'd15 || (offered && !tap && take[g] && sent));
        end
    end endgenerate
    always @(posedge clk) if (rst_n) begin
        assert(free[SOURCE] == (!sent || waits == 0));
        cover(waits != 0 && (waits & (waits - 1'b1)) != 0 && request[SOURCE] && sent);
    end
endmodule
