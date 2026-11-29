    // Check the carrier timebase against the configured half-period
    // and the reference active/idle state at the output.
    reg check_carrier_seen = 1'b0;
    reg check_carrier_idle, check_carrier_level, check_carrier_phase;
    reg check_carrier_timer;
    reg [24:0] check_ct;
    wire check_carrier_on = (FULL != 0) && carrier_active;
    wire check_mask = check_carrier_on && nlvx[0] && lvx &&
                      ((ct < 25'd512) ? !cph : cph);

    always @(posedge clk) begin
        check_carrier_seen <= 1'b1;
        check_carrier_idle <= idle_next;
        check_carrier_level <= (rst_n && !restart && nlvx[0] && !check_mask) ^ idle_next;
        check_carrier_phase <= rst_n && !restart && check_mask;
        check_carrier_timer <= rst_n && !restart && check_carrier_on && nlvx[0];
        if (!lvx)
            check_ct <= {1'b0, carrier} - 25'd512;
        else
            check_ct <= ct - 25'd512 + (ct < 25'd512 ? {1'b0, carrier} : 25'd0);
    end

    always @* begin
        if (!check_carrier_seen)
            assume(!rst_n);
        else begin
            assert(cph == check_carrier_phase);
            if (check_carrier_timer)
                assert(ct == check_ct);
            if (USE_LEVEL_CACHE != 0 || idle == check_carrier_idle)
                assert(lvl == check_carrier_level);
        end
    end
