// The sender in linked mode (SHIFT with a TX_EDGE, as SPI and I2C targets use it), written from ARCHITECTURE.md rules
// P4, P6, P9, P13-P15, P30, P31, P36, P40 and P44. scripts/formal_pin_linked_tx_reference.py puts it into trw_pin_unit.v and
// proves that pin A and pin N, the output enable and the mark for our own bits are the same in every clock.
//
// Taken from the real sender: the clock in which a LEVEL or OE command acts, and when a token is taken. Both are proven in
// pin_timed_tx_reference.vh. That a word is taken only after all bits of the last one, and at once if nothing else is in the way,
// is checked here.
    reg z_started = 1'b0;
    always @(posedge clk) z_started <= 1'b1;
    always @* if (!z_started) assume (!rst_n);
    reg [`TRW_PC_BITS-1:0] z_cfg;
    reg z_new_cfg = 1'b1;                                   // the settings may differ from those one clock ago
    always @(posedge clk) begin z_cfg <= cfg; z_new_cfg <= restart || !rst_n; end
    always @* begin
        assume (idle_next == idle || restart || !rst_n);    // a copy of IDLE for the next clock
        assume (!bitsync_active && !bitsync_next && carrier_active == (FULL != 0 && carrier >= 24'd512));
        assume (txmode == 3'd1 && (tx_edge == 2'd1 || tx_edge == 2'd2));
        if (z_started && !z_new_cfg && !restart) assume (z_cfg == cfg);
    end
    reg z_idle_next;                                        // what the copy promised must come true
    always @(posedge clk) z_idle_next <= idle_next;
    always @* if (z_started) assume (idle == z_idle_next);

    function z_pad(input [4:0] code, input none); z_pad = code < 5'd24 ? pads[code] : none; endfunction
    wire z_b   = z_pad(pin_b, 1'b0);
    wire z_sel = z_pad(pin_c, c_active) == c_active;
    reg  z_b_before, z_sel_before;
    always @(posedge clk) begin z_b_before <= z_b; z_sel_before <= z_sel; end
    wire z_edge = z_sel && (tx_edge == 2'd1 ? z_b && !z_b_before : !z_b && z_b_before);     // P36
    wire z_drop = !z_sel && z_sel_before;                   // P15: pin C becomes inactive

    // The word (P4, P14). Its bits in the order in which they go out, the next one in bit 0.
    wire        z_word  = tx_take && tx_tag == `TRW_TAG_DATA;
    wire        z_setn  = tx_take && tx_tag == `TRW_TAG_CTRL && tx_data[15:12] == 4'd6 && !tx_data[5];
    reg         z_set;
    reg  [4:0]  z_set_n;
    wire [4:0]  z_len   = tx_lentok ? {1'b0, tx_data[15:12]} + 5'd1 : z_set ? z_set_n : {1'b0, nbits} + 5'd1;
    wire [15:0] z_pay   = tx_lentok ? {4'd0, tx_data[11:0]} : tx_data;
    reg  [15:0] z_new;
    integer     z_i;
    always @* begin
        z_new = 16'd0;
        for (z_i = 0; z_i < 16; z_i = z_i + 1)
            if (z_i < z_len) z_new[z_i] = order ? z_pay[z_len - 1 - z_i] : z_pay[z_i];
    end

    reg  [15:0] z_bits;                                     // still to go out
    reg  [4:0]  z_left;
    reg         z_first;                                    // preload: bit 0 goes out at the end of this clock
    reg         z_last;                                     // the last bit is on the pin until the next TX_EDGE
    reg         z_level, z_own, z_oe;                       // pin A, whether it shows one of our bits, output enable

    wire z_join = z_word && z_last && z_edge;               // P6, P9: the final edge carries bit 0 of the next word
    wire z_go   = !z_drop && (z_join || (z_left != 0 && (z_first || z_edge)));
    wire z_bit  = z_join ? z_new[0] : z_bits[0];
    wire z_end  = z_drop ? (z_left != 0 || z_last) : (z_last && z_edge);                    // back to IDLE

    // P44: a linked bit beats a LEVEL, and a LEVEL beats the return to IDLE
    wire z_level1 = z_go ? z_bit : r_lvl_now ? r_lvl : z_end ? idle : z_level;

    // Carrier (P30): time to the next toggle, in 1/512 clocks
    reg         z_off;
    reg  [25:0] z_toggle;
    wire        z_shown = z_off ? idle : z_level;           // what pin A shows

    always @(posedge clk)
        if (!rst_n || restart) begin
            z_off <= 0; z_toggle <= 0;
            z_set <= 0; z_set_n <= 0; z_bits <= 0; z_left <= 0; z_first <= 0; z_last <= 0;
            z_level <= idle_next; z_own <= 0; z_oe <= 1;
        end else begin
            if (z_setn) begin z_set <= 1; z_set_n <= (tx_data[4:0] == 0 || tx_data[4:0] > 16) ? 5'd16 : tx_data[4:0]; end
            z_level <= z_level1;
            if (FULL == 0 || carrier < 24'd512 || z_level1 == idle) z_off <= 0;
            else if (z_level == idle) begin z_off <= 0; z_toggle <= carrier - 26'd512; end
            else if (z_toggle < 512) begin z_off <= !z_off; z_toggle <= z_toggle + carrier - 26'd512; end
            else z_toggle <= z_toggle - 26'd512;
            z_own   <= z_go || (!r_lvl_now && !z_end && z_own);
            if (r_oe_now) z_oe <= r_oe_v;
            // what is left
            z_first <= 0;
            if (z_go && !z_join) begin z_bits <= z_bits >> 1; z_left <= z_left - 5'd1; z_last <= z_left == 1; end
            else if (z_end) begin z_left <= 0; z_last <= 0; end
            if (z_word) begin
                z_bits  <= z_join && !z_drop ? z_new >> 1 : z_new;
                z_left  <= z_join && !z_drop ? z_len - 5'd1 : z_len;
                z_last  <= z_join && !z_drop ? z_len == 1 : z_last && !z_drop && !z_edge;
`ifdef STRICT_P9
                z_first <= tx_preload && !(z_last && !z_drop);
`else
                z_first <= tx_preload && !z_last;           // also if the deselection just ended the last bit: BUGS #165
`endif
            end
        end

    wire [29:0] r_shift;
    wire [15:0] r_sreg = r_shift[15:0];  wire [3:0] r_bi = r_shift[19:16], r_ntx = r_shift[23:20];
    wire        r_ntx_v = r_shift[24], r_lk_pre = r_shift[25], r_lk_ret = r_shift[26];
    wire [4:0]  r_rem;
    wire [1:0]  r_other;                                    // a timed burst and its start: never in this mode
    wire [25:0] r_carrier;

    // Pins (P31): N is the complement of A before open drain. Open drain never drives high.
    wire z_en = z_oe && (!c_oe || z_sel_before);
    wire r_lvl_now, r_lvl, r_oe_now, r_oe_v, r_busy;        // from u_tx, in the test copy
    always @* if (z_started && rst_n && !restart) begin
        assert (echo_t == z_own);
        assert (n_oe == z_en && n_out == !z_shown);
        assert (a_oe == (z_en && !(od && z_shown)));
        if (a_oe) assert (a_out == z_shown);
        if (z_word) assert (z_left == 0);
        if (live && tx_avail && tx_tag == `TRW_TAG_DATA && z_left == 0 && !r_busy) assert (tx_take);
    end
    // How the two keep the same things. This connects their states for the induction.
    integer z_k;
    always @* if (z_started && rst_n) begin
        assert (b_prev == z_b_before && sel_q == z_sel_before);
        assert (lvl_t == z_shown && oe == z_oe);
    end
    always @* if (z_started && rst_n && !restart) begin
        assert (r_other == 0 && r_carrier[25] == z_off && (!z_off || z_level != idle));
        if (FULL != 0 && carrier >= 24'd512 && z_level != idle) assert (r_carrier[24:0] == z_toggle && z_toggle <= carrier);
        assert (r_rem == z_left && r_lk_pre == z_first && r_lk_ret == z_last && z_left <= 16);
        assert (r_ntx_v == z_set && (!z_set || (z_set_n == {1'b0, r_ntx} + 5'd1)));
        if (z_first) assert (z_left != 0 && !z_last);
        for (z_k = 0; z_k < 16; z_k = z_k + 1)
            if (z_k < z_left) assert (z_bits[z_k] == r_sreg[order ? r_bi - z_k[3:0] : r_bi + z_k[3:0]]);
    end
