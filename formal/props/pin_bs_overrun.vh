// BITSYNC producer (P26): an independent list of the tokens of this clock, in the order in which they must leave.
// The oldest is loaded if the producer is free. One more may wait: the oldest status, or else the oldest word. All others are lost, and OVERRUN tells.
reg         want_v;                         // what must be waiting
reg  [17:0] want_t;
reg  [17:0] item [0:4];
integer     items, left, wi;
reg         want_load;
reg  [17:0] want_out, stay;
wire [15:0] want_rb = 16'h8000 | ({15'd0, a_in} << 14) | ((tmode != 1) ? 16'h2000 : 16'd0)
                    | ((tmode == 3) ? 16'h1000 : 16'd0) | ({5'd0, lcnt} << 1);
always @* begin
    for (wi = 0; wi < 5; wi = wi + 1) item[wi] = 18'd0;
    items = 0;
    if (want_v)          begin item[items] = want_t;                         items = items + 1; end
    if (fr_want)         begin item[items] = {fr_tag, fr_data};              items = items + 1; end
    if (live && rb_ev)   begin item[items] = {`TRW_TAG_EVENT, want_rb};      items = items + 1; end
    if (live && sync_ev) begin item[items] = {`TRW_TAG_EVENT, 16'h9001};     items = items + 1; end
    if (live && ref_ev)  begin item[items] = {`TRW_TAG_EVENT, 16'hc001};     items = items + 1; end
    want_load = rx_free && (items != 0);
    want_out  = item[0];
    left      = items - want_load;
    stay      = item[want_load];
    for (wi = 4; wi >= 0; wi = wi - 1)
        if (wi >= want_load && wi < items && item[wi][17:16] == `TRW_TAG_EVENT && item[wi][15]) stay = item[wi];
end
reg formal_bs_past = 0;
always @(posedge clk) begin
    formal_bs_past <= 1;
    if (!rst_n || restart || !active) begin
        want_v <= 1'b0;
        want_t <= 18'd0;
    end else begin
        want_v <= (left != 0);
        want_t <= stay;
    end
    if (formal_bs_past && rst_n) begin
        assert(st_v == want_v);
        if (want_v) assert({st_t, st_d} == want_t);
        assert(!rx_load || rx_free);
        assert(rx_load == want_load);
        if (want_load) assert({rx_tag, rx_data} == want_out);
        assert(ovr_set == (left > 1));
        cover(want_v && fr_want && rx_free && !ovr_set);
        cover(fr_want && live && rb_ev && !rx_free && !want_v && ovr_set);
        cover(want_v && !want_t[15] && live && rb_ev && !rx_free);
    end
end
