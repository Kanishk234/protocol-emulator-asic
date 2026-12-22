// Independent v1 encoding and read/write decode assertions, applied to actual
// host RTL with SPI word-address and request outputs cut to arbitrary values.
wire f_alias = (ra >= 16'h9000) && (ra <= 16'h91ff);
wire f_footer = f_alias && (ra[1:0] == 2'd3);
wire f_stock = (ra >= 16'h8000) && (ra <= 16'h81ff);
wire [5:0] f_overrun = overrun;
wire [5:0] f_late = late;
always @* begin
    if (f_alias) begin
        assert(h_rd == (rd_req && !f_footer));
        if (f_footer)
            assert(rd_data == {3'b101, hin_free, f_late, f_overrun});
        else
            assert(rd_data == h_rq);
    end
    if (f_stock) begin
        assert(h_rd == rd_req);
        assert(rd_data == h_rq);
    end
    if (!f_alias && !f_stock)
        assert(!h_rd);
    if (wa >= 16'h9000 && wa <= 16'h91ff) begin
        assert(!w_run && !w_step && !w_irqe && !w_uf && !w_sl && !w_pt &&
               !w_dr && !w_pc && !w_ow && !w_ln && !w_hi && !w_sr);
        assert(!slot_we && !lane_hwe && !port_we && !clr_dropped &&
               !pcfg_we && !clr_overrun && !clr_late && !own_we && !hin_load_req);
    end
    assert(!mem_en || host_slot);
end

reg f_past = 1'b0;
always @(posedge clk) begin
    f_past <= 1'b1;
    if (f_past && $past(rst_n)) begin
        if ($past(h_rd && !w_sr)) begin
            assert(hp_v && !hp_we);
            assert(hp_addr == $past(ra[8:0]));
        end
        if ($past(rd_ack && f_alias))
            assert(!out_pend);
    end
end
