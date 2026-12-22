    // Reference the next clock in tick/remainder coordinates. A stable
    // prescaler makes this equivalent to reducing the remaining delay by one.
    reg check_seen = 1'b0;
    reg [7:0] check_presc;
    reg check_pending;
    reg [15:0] check_due_eq;
    reg [7:0] check_due_er;
    reg [2:0] check_due_kind;
    reg [4:0] check_due_payload;
    reg check_rxset, check_sample;
    reg [4:0] check_rxset_pin;
    reg check_burst_started;
    reg [FRAC-1:0] check_burst_fraction;
    wire [15:0] check_base_eq = w_fire || (use_pe && pe_m1) ? 16'hffff :
                               use_pe ? 16'd0 : eq;
    wire [7:0] check_base_er = w_fire || (use_pe && pe_m1) ? presc :
                              use_pe ? 8'd0 : er;
    wire [15:0] check_delta = check_base_eq - {4'd0, h_d};
    wire signed [17:0] check_signed_delta =
        $signed({{2{check_base_eq[15]}}, check_base_eq}) - $signed({6'd0, h_d});
    wire check_late = check_signed_delta >= 18'sd0;
    wire check_immediate = check_late ||
        (check_signed_delta == -18'sd1 && check_base_er == presc);
    wire check_model_due = check_pending && check_due_eq == 16'hffff && check_due_er == presc;
    wire check_model_now = tk_timed && check_immediate;
    wire check_model_start = (check_model_due && check_due_kind == K_START) ||
                             (check_model_now && start_new);
    always @(posedge clk) begin
        check_seen <= 1'b1;
        check_presc <= presc;
        check_rxset <= rst_n && !restart &&
                        ((check_model_due && check_due_kind == K_RXS) ||
                         (check_model_now && h_rxs));
        check_sample <= rst_n && !restart &&
                         ((check_model_due && check_due_kind == K_SMP) ||
                          (check_model_now && c_smp));
        check_rxset_pin <= check_model_now && h_rxs ? arg[4:0] : check_due_payload;
        check_burst_started <= rst_n && !restart && check_model_start;
        check_burst_fraction <= tk_timed && check_late ? {FRAC{1'b0}} : cf_b;
        if (!rst_n || restart)
            check_pending <= 1'b0;
        else if (tk_timed && !check_immediate) begin
            check_pending <= 1'b1;
            check_due_eq <= check_base_er == presc ? check_delta + 16'd1 : check_delta;
            check_due_er <= check_base_er == presc ? 8'd0 : check_base_er + 8'd1;
            check_due_kind <= h_lvl ? K_LVL : c_oe ? K_OE :
                              h_rxs ? K_RXS : c_smp ? K_SMP : K_START;
            check_due_payload <= (h_lvl || c_oe) ? {4'd0, h_v} : arg[4:0];
        end else if (check_model_due)
            check_pending <= 1'b0;
        else if (check_pending) begin
            check_due_eq <= check_due_er == presc ? check_due_eq + 16'd1 : check_due_eq;
            check_due_er <= check_due_er == presc ? 8'd0 : check_due_er + 8'd1;
        end
    end

    always @* begin
        if (!check_seen)
            assume(!rst_n);
        else begin
            assume(presc == check_presc);
            assert(er <= presc);
            assert(pend_v == check_pending);
            assert(pend_go == check_model_due);
            assert(load_proc == check_model_start);
            assert(rxset == check_rxset && smp == check_sample);
            if (check_rxset)
                assert(rxset_n == check_rxset_pin);
            if (check_burst_started) begin
                assert(p_act && !ph && p_first && !p_sw);
                assert(bt == {16'd0, check_burst_fraction, 1'b0});
            end
            if (tk_timed) begin
                assert(check_signed_delta >= -18'sd32768);
                assert(tk_now == check_immediate);
                assert(tk_late == check_late);
            end
            assert(late_set == (tk_timed && check_late &&
                (c_lvl || c_oe) && arg[10:0] != 11'd0));
            if (pend_v) begin
                assert(eq[15]);
                assert(e_own && !w_v);
                assert(eq == check_due_eq && er == check_due_er);
                assert(pend_k == check_due_kind && pend_a == check_due_payload);
            end
        end
    end
