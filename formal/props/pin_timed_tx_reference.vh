// The sender of a pin unit with timed commands, written from ARCHITECTURE.md rules P3, P4, P11, P12, P14, P16 to P19, P30, P32
// to P35, P39, P40, P43 and P45: levels, output enable, timed shifts, clock bursts, pulses, carrier, WAIT, LATE.
// scripts/formal_pin_timed_tx_reference.py puts it into trw_pin_tx.v and proves that pin A, the output enable, the mark for our
// own bits, the commands for the receiver, LATE and every take are the same in every clock.
//
// Conditions: the settings change only with a restart. PERIOD is at least one clock, and two for clock bursts. Tokens can come
// in every clock.
// Linked mode (SHIFT with a TX_EDGE): here are the commands, LATE and every take. The bits on pin A and their mark have their own
// proof (pin_linked_tx_reference.vh). It also proves what is taken from the real sender here: when all bits of a word are out.
    reg z_on = 1'b0;
    always @(posedge clk) z_on <= 1'b1;
    always @* if (!z_on) assume (!rst_n);
    wire [119:0] z_settings = {txmode, order, idle, tx_lentok, stretch, tx_edge, period, presc, nbits, sym0_t1, sym0_first,
                               sym0_t2, sym1_t1, sym1_first, sym1_t2, carrier, carrier_active};
    reg  [119:0] z_before;
    reg          z_new = 1'b1, z_idle_next, z_took;
    always @(posedge clk) begin
        z_before <= z_settings; z_new <= restart || !rst_n; z_idle_next <= idle_next; z_took <= tx_take;
    end
    wire z_link  = txmode == 3'd1 && (tx_edge == 2'd1 || tx_edge == 2'd2);
    wire z_shift = txmode == 3'd1 && !z_link;
    wire z_out   = rem == 0 && !lk_pre;                     // linked: nothing left to send
    wire z_clock = txmode == 3'd2;
    wire z_pulse = FULL != 0 && txmode == 3'd3;             // a basic unit has no pulses: P43 (D-040)
    wire z_plain = !z_shift && !z_clock && !z_pulse && !z_link;
    always @* begin
        assume (period >= (z_clock ? 24'd512 : 24'd256));
        assume (carrier_active == (carrier >= 24'd512));    // P30
        if (z_on) assume (idle == z_idle_next);
        if (z_on && !z_new && !restart) assume (z_settings == z_before);
    end

    // The cursor (P4, P32) lies z_ago ticks and z_sub clocks before this clock, plus z_frac/256 of a clock. A tick is
    // PRESC clocks. The earliest edge for a new token is that of the next clock: -1 clock ago. 32,768 means that or longer.
    reg  signed [17:0] z_ago;
    reg  [7:0]  z_sub, z_frac;

    // One action can wait for its time, which is the cursor (P3). z_act: these happen at the end of this clock. A second one
    // of the same kind for the same clock replaces the first.
    localparam Z_LEVEL = 3'd1, Z_OE = 3'd2, Z_RXLEN = 3'd3, Z_SAMPLE = 3'd4, Z_START = 3'd5;
    reg  [2:0]  z_wait;                                     // 0: none
    reg  [4:0]  z_wait_a;
    reg  [5:1]  z_act;
    reg         z_act_l, z_act_oe, z_act_two;               // z_act_two: two SAMPLEs for the same clock (P38)
    reg  [4:0]  z_act_n;

    // A burst: a word of bits, clock periods or pulses. z_b: from the start of this clock to its next edge, in 1/512 clocks.
    reg         z_run, z_known;                             // z_known: the cursor is already past the end of this burst
    reg  [25:0] z_b;
    reg  [15:0] z_bits;                                     // the next bit in z_bits[0]
    reg  [4:0]  z_left;
    reg  [10:0] z_edges;                                    // clock bursts: level changes left. Odd: the next one is to IDLE
    reg         z_line;                                     // STRETCH: waiting until the line reads IDLE
    reg         z_second;                                   // pulses: the next edge is the one inside the bit
    reg  [11:0] z_ticks;                                    // pulses: whole ticks and clocks before the next edge
    reg  [7:0]  z_clocks;
    wire        z_edge   = z_run && !z_line && (z_pulse ? z_ticks == 0 && z_clocks == 0 : z_b < 512);
    wire [25:0] z_step   = z_clock ? period : {period, 1'b0};
    wire [11:0] z_t      = z_second ? (z_bits[0] ? sym1_t2 : sym0_t2) : (z_bits[0] ? sym1_t1 : sym0_t1);
    wire        z_read   = z_run && z_line && a_in == idle;          // P11: the IDLE half starts now

    // The last edge of the burst: at the end of this clock, or of the next one
    wire        z_lastbit = z_edge && (z_pulse ? z_left == 1 && z_second : z_clock ? z_edges == 2 && !stretch : z_left == 1);
    wire        z_tail   = z_run && !z_line && (z_clock ? z_edges == 1 && !stretch : z_left == 0 && !z_second);
    wire [25:0] z_b2     = z_b + z_step;
    wire        z_end    = (z_tail && z_edge) || (z_read && z_edges == 0);
    wire        z_end1   = z_pulse ? (z_lastbit && (z_t == 0 || (z_t == 1 && presc == 0)))
                                     || (z_tail && z_ticks == 0 && z_clocks == 1)
                                     || (z_tail && z_ticks == 1 && z_clocks == 0 && presc == 0)                     // BUGS #159
                                   : (z_lastbit && z_b2 < 1024) || (z_tail && z_b >= 512 && z_b < 1024);
    wire [7:0]  z_endf   = z_pulse || z_line ? 8'd0 : z_lastbit ? z_b2[8:1] : z_b[8:1];

    // The cursor for a token in this clock. After a burst it is the burst's end, after a WAIT the earliest edge.
    reg         z_waits, z_rise;                            // WAIT (P16, P35)
    wire        z_seen   = z_waits && (z_rise ? b_rise : b_fall);
    wire        z_at_end = z_end && !z_known;
    // A LEVEL, OE, GAP, SAMPLE or SETN rx first moves a very old cursor up to 32,767 ticks ago (P32).
    wire        z_moves  = tx_tag == `TRW_TAG_CTRL && (tx_data[15:12] == 4'd1 || tx_data[15:12] == 4'd2 || tx_data[15:12] == 4'd4
                           || tx_data[15:12] == 4'd8 || (tx_data[15:12] == 4'd6 && tx_data[5]));
    wire        z_new_c  = z_seen || z_end1 || z_at_end;
    wire        z_old    = !z_new_c && z_moves && (z_ago > 18'sd32767 || (z_ago == 18'sd32767 && z_sub != 0));
    wire signed [17:0] z_c = z_seen || z_end1 ? -18'sd1 : z_at_end ? 18'sd0 : z_old ? 18'sd32767 : z_ago;
    wire [7:0]  z_cs     = z_seen || z_end1 ? presc : z_at_end || z_old ? 8'd0 : z_sub;
    wire [7:0]  z_cf     = z_seen || z_old ? 8'd0 : z_end1 || z_at_end ? z_endf : z_frac;

    // The token
    wire        z_ctrl   = tx_tag == `TRW_TAG_CTRL;
    wire        z_data   = tx_tag == `TRW_TAG_DATA;
    wire [3:0]  z_op     = tx_data[15:12];
    wire        z_t_level = (z_ctrl && z_op == 4'd1) || (z_plain && (z_data || tx_tag == `TRW_TAG_EVENT));          // P12, P45
    wire        z_t_oe   = z_ctrl && z_op == 4'd2;
    wire        z_t_clk  = z_ctrl && z_op == 4'd3 && z_clock && tx_data[7:0] != 0;                                  // P34
    wire        z_t_gap  = z_ctrl && z_op == 4'd4;
    wire        z_t_sync = z_ctrl && z_op == 4'd5;
    wire        z_t_rxn  = z_ctrl && z_op == 4'd6 && tx_data[5];
    wire        z_t_smp  = z_ctrl && z_op == 4'd8;
    wire        z_t_word = z_data && (z_shift || z_pulse);
    wire [11:0] z_delay  = z_ctrl && (z_op == 1 || z_op == 2) ? tx_data[10:0] : z_t_gap || z_t_smp ? tx_data[11:0] : 12'd0;
    reg         z_between;                                  // another token was taken since the burst began
    wire        z_more   = z_t_clk && z_run && !z_between;  // it makes the running burst longer (P34)
    wire        z_starts = z_t_word || (z_t_clk && !z_more);
    wire        z_timed  = z_t_level || z_t_oe || z_t_rxn || z_t_smp || z_starts;
    wire signed [17:0] z_when = z_c - $signed({6'd0, z_delay});
    wire        z_past   = z_when >= 0;                     // before the earliest edge
    wire        z_next   = z_past || (z_when == -18'sd1 && z_cs == presc);                  // at the earliest edge
    wire        z_due    = z_wait != 0 && z_ago == -18'sd1 && z_sub == presc;
    wire        z_can    = z_more ? z_edges[10:1] + tx_data[7:0] < 11'd512
                         : (z_wait == 0 || (z_due && z_wait != Z_START)) && (!z_run || z_end || z_end1)             // P3
                           && (!z_waits || z_seen) && (!z_link || z_out) && !((z_timed || z_t_gap) && z_when < -18'sd32768);              // P32
    wire        z_take   = live && tx_avail && z_can;
    wire        z_plan   = z_take && z_timed && !z_more;
    wire [2:0]  z_kind   = z_t_level ? Z_LEVEL : z_t_oe ? Z_OE : z_t_rxn ? Z_RXLEN : z_t_smp ? Z_SAMPLE : Z_START;
    wire [4:0]  z_arg    = z_t_level || z_t_oe ? {4'd0, z_ctrl ? tx_data[11] : tx_data[0]} : tx_data[4:0];
    wire        z_go     = (z_plan && z_next && z_kind == Z_START) || (z_due && z_wait == Z_START);

    // The word (P4, P14), its bits in the order in which they go out
    reg         z_set;
    reg  [4:0]  z_set_n;
    wire [4:0]  z_len    = tx_lentok ? {1'b0, tx_data[15:12]} + 5'd1 : z_set ? z_set_n : {1'b0, nbits} + 5'd1;
    wire [15:0] z_pay    = tx_lentok ? {4'd0, tx_data[11:0]} : tx_data;
    reg  [15:0] z_word;
    integer     z_i;
    always @* for (z_i = 0; z_i < 16; z_i = z_i + 1)
        z_word[z_i] = z_i < z_len && z_pay[order ? z_len - 5'd1 - z_i[4:0] : z_i[4:0]];

    // Pin A
    reg         z_level, z_own, z_oe;
    wire        z_to_idle = z_edge && (z_clock ? z_edges == 1 || (z_edges[0] && !z_begin) : z_left == 0);
    reg         z_begin;                                    // the first edge of a clock burst, to IDLE
    wire        z_drives = z_edge && !z_to_idle;
    wire        z_new_l  = z_clock ? (z_edges[0] ? idle : !idle) :
                           z_pulse ? (z_bits[0] ? sym1_first : sym0_first) ^ z_second : z_bits[0];
    wire        z_level1 = z_drives ? z_new_l : z_act[Z_LEVEL] ? z_act_l : z_to_idle ? idle : z_level;

    // Carrier (P30): time to the next toggle, in 1/512 clocks
    reg         z_off;
    reg  [25:0] z_toggle;
    wire        z_carries = FULL != 0 && carrier >= 24'd512;

    always @(posedge clk)
        if (!rst_n || restart) begin
            z_ago <= 0; z_sub <= 0; z_frac <= 0; z_wait <= 0; z_act <= 0; z_wait_a <= 0; z_act_l <= 0; z_act_oe <= 0; z_act_two <= 0; z_between <= 0; z_act_n <= 0; z_run <= 0; z_known <= 0;
            z_b <= 0; z_bits <= 0; z_left <= 0; z_edges <= 0; z_line <= 0; z_second <= 0; z_ticks <= 0; z_clocks <= 0;
            z_waits <= 0; z_rise <= 0; z_set <= 0; z_set_n <= 0; z_level <= idle_next; z_own <= 0; z_oe <= 1; z_begin <= 0;
            z_off <= 0; z_toggle <= 0;
        end else begin
            // the cursor, one clock later
            begin : z_cursor
                reg signed [17:0] ago; reg [7:0] sub, frac;
                ago = z_c; sub = z_cs; frac = z_cf;
                if (z_take && !z_more) begin
                    if (z_t_sync || (z_plan && z_past)) begin ago = -18'sd1; sub = presc; frac = 0; end
                    else if (z_t_gap || z_plan) ago = z_when;
                end
                if (sub == presc) begin sub = 0; if (ago != 18'sd32768) ago = ago + 18'sd1; end else sub = sub + 8'd1;
                z_ago <= ago; z_sub <= sub; z_frac <= frac;
            end
            // actions
            z_act <= 0;
            z_act_two <= z_due && z_wait == Z_SAMPLE && z_plan && z_next && z_kind == Z_SAMPLE;
            if (z_due) begin : z_waited
                z_act[z_wait] <= 1; z_wait <= 0;
                if (z_wait == Z_LEVEL) z_act_l <= z_wait_a[0];
                if (z_wait == Z_OE) z_act_oe <= z_wait_a[0];
                if (z_wait == Z_RXLEN) z_act_n <= z_wait_a;
            end
            if (z_plan && z_next) begin
                z_act[z_kind] <= 1;
                if (z_kind == Z_LEVEL) z_act_l <= z_arg[0];
                if (z_kind == Z_OE) z_act_oe <= z_arg[0];
                if (z_kind == Z_RXLEN) z_act_n <= z_arg;
            end
            if (z_plan && !z_next) begin z_wait <= z_kind; z_wait_a <= z_arg; end
            if (z_take && z_ctrl && z_op == 4'd7) begin z_waits <= 1; z_rise <= tx_data[0]; end
            else if (z_seen) z_waits <= 0;
            if (z_take && z_ctrl && z_op == 4'd6 && !tx_data[5]) begin
                z_set <= 1; z_set_n <= tx_data[4:0] == 0 || tx_data[4:0] > 16 ? 5'd16 : tx_data[4:0];
            end
            // the burst
            z_between <= !z_go && (z_between || (z_take && !z_more));
            z_known <= (z_known || z_end1 || (z_run && z_take)) && !z_more;
            if (z_run && !z_pulse) z_b <= (z_read ? z_step : z_edge ? z_b2 : z_b) - 26'd512;
            if (z_edge) begin
                z_begin <= 0;
                if (z_clock) begin z_edges <= z_edges - 11'd1; z_line <= z_edges[0] && !z_begin && stretch; end
                if (!z_clock && z_left != 0 && (!z_pulse || z_second)) begin z_bits <= z_bits >> 1; z_left <= z_left - 5'd1; end
                if (z_pulse) begin
                    z_second <= !z_second && z_left != 0;
                    z_ticks  <= z_left == 0 || z_t == 0 ? 12'd0 : z_t - 12'd1;             // at least one clock (P17)
                    z_clocks <= z_left == 0 || z_t == 0 ? 8'd0 : presc;
                end
            end else if (z_run && z_pulse) begin
                z_clocks <= z_clocks == 0 ? presc : z_clocks - 8'd1;
                if (z_clocks == 0) z_ticks <= z_ticks - 12'd1;
            end
            if (z_read) z_line <= 0;
            if (z_end) z_run <= 0;
            if (z_take && z_more) begin
                z_run <= 1; z_edges <= z_edges - z_edge + {tx_data[7:0], 1'b0};
            end
            if (z_take && z_t_word) begin z_bits <= z_word; z_left <= z_len; end
            if (z_take && z_t_clk && !z_more) z_edges <= {tx_data[7:0], 1'b1};
            if (z_go) begin
                z_run <= 1; z_known <= 0; z_line <= 0; z_second <= 0; z_ticks <= 0; z_clocks <= 0; z_begin <= 1;
                z_b <= {z_plan && z_past ? 8'd0 : z_cf, 1'b0};
            end
            // the pin
            z_level <= z_level1;
            if (z_drives) z_own <= !z_clock; else if (z_act[Z_LEVEL] || z_to_idle) z_own <= 0;                    // P40
            if (z_act[Z_OE]) z_oe <= z_act_oe;
            if (!z_carries || z_level1 == idle) z_off <= 0;
            else if (z_level == idle) begin z_off <= 0; z_toggle <= carrier - 26'd512; end
            else if (z_toggle < 512) begin z_off <= !z_off; z_toggle <= z_toggle + carrier - 26'd512; end
            else z_toggle <= z_toggle - 26'd512;
        end

    reg z_lvl_next;
    always @(posedge clk) z_lvl_next <= lvl_next;
    always @* if (z_on && rst_n && !restart) begin
        assert (tx_take == z_take);
        assert (lvl == z_lvl_next && oe == z_oe);
        if (!z_link) assert (lvl == (z_off ? idle : z_level) && echo == z_own);
        assert (rxset == z_act[Z_RXLEN] && smp == z_act[Z_SAMPLE] && smp_two == z_act_two);
        if (rxset) assert (rxset_n == z_act_n);
        assert (late_set == (z_take && (z_t_level || z_t_oe) && z_delay != 0 && z_past));
    end
    // How the two keep the same things. This connects their states for the induction.
    integer z_k;
    always @* if (z_on && z_new) begin
        assert ({z_ago, z_sub, z_frac, z_wait, z_act, z_run, z_known, z_line, z_second, z_left, z_edges, z_waits, z_set, z_own} == 0);
        assert ({eq, er, cf, e_own, pend_v, due_lvl_v, due_oe_v, rxset, smp, smp_two, p_act, p_sw, rem, cn, lk_ret, lk_pre, w_v, ntx_v,
                 lvx, echo, cph, pl_ph} == 0 && oe && z_oe);
    end
    always @* if (z_on && rst_n && !restart) begin
        assert (z_sub <= presc && z_ago >= -18'sd32768 && z_ago <= 18'sd32768 && er <= presc);
        // The chip keeps every cursor that is older than 32,767 ticks as this value, so nothing needs to move later (P32).
        if (!z_run || z_known)
            if (z_ago > 18'sd32767 || (z_ago == 18'sd32767 && z_sub != 0)) assert (eq == 16'h7fff && er == 0 && cf == 0);
            else assert ({{2{eq[15]}}, eq} == z_ago && er == z_sub && cf == z_frac);
        assert (e_own == z_between);
        assert (p_act == z_run && (!e_own || !z_run || z_known));
        assert (p_sw == z_line && (!z_line || (z_run && z_clock && stretch)));
        assert (pend_v == (z_wait != 0) && z_wait <= 5);
        if (pend_v) assert (pend_k == z_wait - 3'd1 && (pend_k == K_START || pend_a == z_wait_a) && (!z_run || z_known));
        if (z_pulse) assert (cf == 0 && z_frac == 0); else assert (!z_second);
        if (z_waits) assert ((!z_run || z_known) && z_wait == 0);
        if (z_known && z_run) assert (z_end && (z_took || (z_wait == 0 && !z_waits)));
        assert (due_lvl_v == z_act[Z_LEVEL] && due_oe_v == z_act[Z_OE]);
        if (due_lvl_v) assert (due_lvl == z_act_l);
        if (due_oe_v) assert (due_oe == z_act_oe);
        assert (w_v == z_waits && (!w_v || w_rise == z_rise));
        assert (ntx_v == z_set && (!z_set || z_set_n == {1'b0, ntx} + 5'd1));
        if (z_link) assert (!z_run && z_wait != Z_START);
        else assert (lvx == z_level ^ idle && cph == z_off && (!z_off || z_level != idle) && !lk_ret && !lk_pre);
        if (!z_link && z_carries && z_level != idle) assert (ct == z_toggle && z_toggle <= carrier);
        if (z_run || z_wait == Z_START) begin
            if (z_clock) assert (z_edges != 0 || z_line);
            else begin
                assert (rem == z_left && z_left <= 16);
                for (z_k = 0; z_k < 16; z_k = z_k + 1)
                    if (z_k < z_left) assert (z_bits[z_k] == sreg[order ? bi - z_k[3:0] : bi + z_k[3:0]]);
            end
        end
        if (z_wait == Z_START) assert (!z_plain && (z_clock ? z_edges == {cn, 1'b1} && cn != 0 : z_left != 0));
        if (z_run) begin
            assert (!z_plain && (!z_clock || z_begin == p_first) && (!z_begin || (z_clock ? cn != 0 : z_left != 0)));
            if (z_begin) assert (!z_known && !z_second);
            if (z_clock) assert (z_edges == {cn, !p_first && (ph || p_sw) ? 1'b0 : 1'b1} && p_first + ph + p_sw <= 2'd1);
            if (!z_pulse && !z_line) assert (bt == z_b[24:0] && z_b < 26'h2000000 && (z_b < 512 || z_b < z_step));
            if (z_pulse) assert (pt == z_ticks && ps == z_clocks && pl_ph == z_second && z_clocks <= presc && (!z_second || z_left != 0));
            if (z_tail && !z_known) assert (z_pulse || cf == z_b[8:1]);
        end
    end
