// Transformation property only. The mode-cache premise is checked separately
// against the source-extracted config block and chip next-mode expression.
reg check_started = 1'b0;
reg check_next_mode;
always @(posedge clk) begin
    check_started <= 1'b1;
    check_next_mode <= bitsync_next;
end
always @* begin
    if (FULL == 0) assume(!bitsync_next);
    if (check_started) begin
        assume(bitsync_active == check_next_mode);
        assert(lvl == (bs_on ? lvl_b : lvl_t));
        assert(n_out == (!(bs_on ? lvl_b : lvl_t) && !(bs_on && se0_b)));
    end
end
