    // In LEVEL mode, compare the visible outputs two edges after the
    // cursor decides an action is due. Immediate commands win collisions.
    reg check_level_seen = 1'b0;
    reg check_idle;
    reg check_due_lvl, check_due_oe;
    reg check_lvl_payload, check_oe_payload;
    reg check_visible_lvl, check_visible_oe;
    reg check_lvl, check_oe;

    always @(posedge clk) begin
        check_level_seen <= 1'b1;
        check_idle <= idle;
        check_due_lvl <= rst_n && !restart &&
                         ((check_model_due && check_due_kind == K_LVL) || (check_model_now && h_lvl));
        check_due_oe <= rst_n && !restart &&
                        ((check_model_due && check_due_kind == K_OE) || (check_model_now && c_oe));
        check_lvl_payload <= check_model_now && h_lvl ? h_v : check_due_payload[0];
        check_oe_payload <= check_model_now && c_oe ? h_v : check_due_payload[0];
        check_visible_lvl <= rst_n && !restart && check_due_lvl;
        check_visible_oe <= rst_n && !restart && check_due_oe;
        check_lvl <= check_lvl_payload;
        check_oe <= check_oe_payload;
    end

    always @* begin
        assume(m_level);
        assume(idle_next == idle);
        if (!check_level_seen)
            assume(!rst_n);
        else begin
            assume(idle == check_idle);
            if (check_visible_lvl)
                assert(lvl == (((check_lvl ^ idle) && !check_carrier_phase) ^ idle));
            if (check_visible_oe)
                assert(oe == check_oe);
        end
    end
