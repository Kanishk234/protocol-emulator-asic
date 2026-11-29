    // Timed SHIFT with stable idle. Check the local edge
    // recurrence and visible level, including replacement at a boundary.
    wire check_boundary = p_act && !p_sw && bt < BT_ONE;
    wire check_bit = check_boundary && rem != 0;
    wire check_tail = check_boundary && rem == 0;
    reg check_effect_seen = 1'b0;
    reg check_idle;
    reg check_level, check_driven, check_timer, check_word;
    reg [BW-1:0] check_bt;
    reg [15:0] check_sreg;
    reg [4:0] check_rem;
    reg [3:0] check_bi;

    always @(posedge clk) begin
        check_effect_seen <= 1'b1;
        check_idle <= idle;
        check_driven <= !rst_n || restart || check_bit || due_lvl_v || check_tail;
        check_level <= rst_n && !restart &&
                       (check_bit ? (sreg[bi] ^ idle) : due_lvl_v && due_lvl != idle);
        check_timer <= rst_n && !restart && p_act && !p_sw &&
                       !check_model_start && !check_tail;
        check_bt <= bt - BT_ONE + (check_boundary ? {per, 1'b0} : {BW{1'b0}});
        check_word <= rst_n && !restart && ((tk && h_shift) || check_bit);
        if (tk && h_shift) begin
            check_sreg <= pay;
            check_rem <= {1'b0, lenm1} + 5'd1;
            check_bi <= order ? lenm1 : 4'd0;
        end else begin
            check_sreg <= sreg;
            check_rem <= rem - 5'd1;
            check_bi <= order ? bi - 4'd1 : bi + 4'd1;
        end
    end

    always @* begin
        assume(tshift);
        assume(!m_clk && !m_pulse);
        assume(idle_next == idle);
        if (!check_effect_seen)
            assume(!rst_n);
        else begin
            assume(idle == check_idle);
            assert(!p_sw);
            if (check_timer)
                assert(bt == check_bt);
            if (check_word)
                assert({sreg, rem, bi} == {check_sreg, check_rem, check_bi});
            if (check_driven) begin
                assert(lvx == check_level);
                assert(lvl == ((check_level && !check_carrier_phase) ^ idle));
            end
        end
    end
