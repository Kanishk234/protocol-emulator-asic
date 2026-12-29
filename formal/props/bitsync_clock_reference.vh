// The bit clock of the bit-sync engine (CAN, USB, HDLC), written from ARCHITECTURE.md rules P20 to P22.
// scripts/formal_bitsync_clock_reference.py puts it into trw_pin_bs.v and proves that every bit starts and is sampled in the
// clock that the document asks for.
//
// Times are in 1/256 clocks. Taken from the real engine: bus idle, the level that we drive ourselves, and whether our own
// frame starts at this bit. Conditions: PERIOD is at least one clock, SAMPLEOFS is less than one bit, and the settings change
// only with a restart, and a reset lasts two clocks (H1).
    reg z_on = 1'b0;
    always @(posedge clk) z_on <= 1'b1;
    always @* if (!z_on) assume (!rst_n);
    wire [73:0] z_settings = {idle, resync_both, period, sampleofs, sjw};
    reg  [73:0] z_before;
    reg         z_a_before;
    reg         z_rst = 1'b1, z_rst2 = 1'b1;               // no reset one and two clocks ago
    always @(posedge clk) begin z_rst <= rst_n; z_rst2 <= z_rst; end
    always @(posedge clk) begin z_before <= z_settings; z_a_before <= a_in; end
    always @* begin
        assume (active && period >= 24'd256 && sampleofs < period && sample_delta == {1'b0, sampleofs} - {1'b0, period});
        if (z_on) assume (a_prev == z_a_before);
        if (z_on && rst_n && !restart && (z_rst || !z_rst2)) assume (z_settings == z_before);
        if (z_on && rst_n) assume (z_rst || !z_rst2);         // H1: a reset lasts two clocks
    end

    reg  [25:0] z_time;                                     // since the start of this bit, at the start of this clock
    reg         z_sampled, z_moved;                         // in this bit
    wire        z_edge   = a_in != a_prev && (resync_both || a_in != idle);
    wire        z_starts = bus_idle && a_in != a_prev && a_in != idle;                      // P21: hard sync
    wire        z_ours   = drv && a_in == tlv;
    wire [25:0] z_error  = z_sampled ? period - z_time : z_time;                            // to the start of a bit
    wire [25:0] z_shift  = z_error < sjw ? z_error : sjw;
    wire        z_moves  = z_edge && !z_starts && !z_moved && !z_ours && z_shift != 0;      // P22
    wire [25:0] z_t      = z_starts ? 26'd0 : !z_moves ? z_time : z_sampled ? z_time + z_shift : z_time - z_shift;
    wire        z_sample = (z_starts || !z_sampled) && z_t + 26'd256 > sampleofs;
    wire        z_ends   = z_t + 26'd256 > period;
    always @(posedge clk)
        if (!rst_n || restart) begin z_time <= 0; z_sampled <= 0; z_moved <= 0; end
        else begin
`ifdef STRICT_OWN_START
            z_time    <= z_ends && o_start ? 26'd256 : z_t + 26'd256 - (z_ends ? period : 24'd0);
`else
            z_time    <= z_t + 26'd256 - (z_ends ? period : 24'd0);                         // our own start too: BUGS #182
`endif
            z_sampled <= !z_ends && (z_sample || (z_sampled && !z_starts));
`ifdef STRICT_FLAG
            z_moved   <= !z_ends && !z_starts && (z_moved || z_moves);
`else
            z_moved   <= !z_ends && (z_moved || z_moves);                                   // also after a hard sync: BUGS #163
`endif
        end

    always @* if (z_on && rst_n && !restart) begin
        assert (bnd == z_ends);
        assert (smp == z_sample);
    end
    // How the two keep the same things. This connects their states for the induction.
    always @* if (z_on && rst_n && !restart) begin
        assert (z_time <= period && tb == period - z_time);
        assert (smp_done == z_sampled && rs_done == z_moved);
        assert (z_sampled || z_time <= sampleofs || z_time <= 26'd256);
    end
