    // PULSE with stable idle. Check phase loading and expiry
    // against the programmed symbol durations in tick/remainder form.
    wire check_boundary = p_act && pt == 0 && ps == 0;
    wire check_symbol = check_boundary && rem != 0;
    wire check_second = check_boundary && pl_ph;
    wire check_tail = check_boundary && rem == 0 && !pl_ph;
    wire [11:0] check_ticks = sreg[bi] ?
        (pl_ph ? sym1_t2 : sym1_t1) : (pl_ph ? sym0_t2 : sym0_t1);
    wire check_first = sreg[bi] ? sym1_first : sym0_first;

    reg check_effect_seen = 1'b0;
    reg check_idle, check_level, check_driven, check_phase;
    reg [11:0] check_pt;
    reg [7:0] check_ps;
    always @(posedge clk) begin
        check_effect_seen <= 1'b1;
        check_idle <= idle;
        check_driven <= !rst_n || restart || check_symbol || check_second || due_lvl_v || check_tail;
        check_level <= rst_n && !restart &&
            ((check_symbol || check_second) ? (check_first ^ pl_ph ^ idle) :
                (due_lvl_v && due_lvl != idle));
        check_pt <= pt;
        check_ps <= ps;
        check_phase <= pl_ph;
        if (!rst_n || restart || check_model_start) begin
            check_pt <= 0;
            check_ps <= 0;
            check_phase <= 1'b0;
        end else if (check_symbol || check_second) begin
            check_pt <= check_ticks == 0 ? 12'd0 : check_ticks - 12'd1;
            check_ps <= check_ticks == 0 ? 8'd0 : presc;
            check_phase <= !pl_ph;
        end else if (p_act && !check_boundary) begin
            check_pt <= ps == 0 ? pt - 12'd1 : pt;
            check_ps <= ps == 0 ? presc : ps - 8'd1;
        end
    end

    always @* begin
        assume(m_pulse && !m_clk && !m_shift && !linked);
        assume(idle_next == idle);
        if (!check_effect_seen)
            assume(!rst_n);
        else begin
            assume(idle == check_idle);
            assert(!p_sw);
            assert({pt, ps, pl_ph} == {check_pt, check_ps, check_phase});
            if (check_driven) begin
                assert(lvx == check_level);
                assert(lvl == ((check_level && !check_carrier_phase) ^ idle));
            end
        end
    end
