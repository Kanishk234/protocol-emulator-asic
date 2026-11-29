    // Check the active/idle half-period timer and visible pin level,
    // including the hold while a stretched clock reads active.
    wire check_boundary = p_act && !p_sw && bt < BT_ONE;
    wire check_active_edge = check_boundary && ph;
    wire check_idle_edge = check_boundary && !ph;
    wire check_resume = p_act && p_sw && a_in == idle;
    wire check_finished = (c_tail && check_boundary) || c_swend;
    reg check_effect_seen = 1'b0;
    reg check_idle, check_driven, check_level, check_timer, check_stretch_hold;
    reg check_stretch_enter;
    reg [BW-1:0] check_bt;

    always @(posedge clk) begin
        check_effect_seen <= 1'b1;
        check_idle <= idle;
        check_driven <= !rst_n || restart || check_active_edge || check_idle_edge || due_lvl_v;
        check_level <= rst_n && !restart &&
            (check_active_edge || (!(check_idle_edge && p_first) && due_lvl_v && due_lvl != idle));
        check_timer <= rst_n && !restart && p_act && !check_model_start &&
            (!check_finished || (tx_take && h_ext)) &&
            (!p_sw || check_resume);
        check_bt <= (check_resume ? {1'b0, per} :
            bt + (check_boundary ? {1'b0, per} : {BW{1'b0}})) - BT_ONE;
        check_stretch_hold <= rst_n && !restart && p_act && p_sw && a_in != idle &&
                              !check_model_start;
        check_stretch_enter <= rst_n && !restart && check_idle_edge && stretch &&
                               !p_first && !check_model_start &&
                               (!c_tail || (tx_take && h_ext));
    end

    always @* begin
        assume(m_clk);
        assume(idle_next == idle);
        if (!check_effect_seen)
            assume(!rst_n);
        else begin
            assume(idle == check_idle);
            if (check_timer)
                assert(bt == check_bt);
            if (check_stretch_hold || check_stretch_enter)
                assert(p_sw);
            if (check_driven) begin
                assert(lvx == check_level);
                assert(lvl == ((check_level && !check_carrier_phase) ^ idle));
            end
        end
    end
