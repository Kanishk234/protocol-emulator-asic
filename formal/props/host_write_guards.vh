    reg check_pending_write_while_running = 1'b0;
    always @(posedge clk)
        check_pending_write_while_running <= hp_v && hp_we && (|run);

    always @* begin
        assert((slot_we & run) == 0);
        if (|run) begin
            assert(!(|pcfg_we));
            assert(!(mem_en && mem_we));
        end
        if (check_pending_write_while_running)
            assert(!(hp_v && hp_we));
    end
