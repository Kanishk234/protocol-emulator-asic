// The sender of the bit-sync engine (CAN, USB, HDLC), written from ARCHITECTURE.md rules P21, P23, P25, P26, P28 and P29:
// queue, frame start, stuff bits, TX CRC, readback, JAM, listen-only, SE0. scripts/formal_bitsync_tx_reference.py puts it
// into trw_pin_bs.v and proves that the line, every take, every status token and OVERRUN are the same in every clock.
//
// Taken from the real engine: the clocks in which a bit starts (bnd) and is sampled (smp), and from its receiver, which has
// its own proof: bus idle, the end of a frame, stuff errors, removed stuff bits, the line bit number, frame tokens.
// Condition: the settings change only with a restart.
    reg z_on = 1'b0;
    always @(posedge clk) z_on <= 1'b1;
    always @* if (!z_on) assume (!rst_n);
    wire [59:0] z_settings = {idle, order, nrzi, oe_auto, tx_lentok, nbits, stuff_n, stuff_lvl, crc_width, crc_poly, crc_init,
                              crc_xor[7:0]};
    wire [7:0]  z_more = crc_xor[15:8];
    reg  [67:0] z_before;
    reg         z_new = 1'b1, z_idle_next;
    always @(posedge clk) begin z_before <= {z_settings, z_more}; z_new <= restart || !rst_n; z_idle_next <= idle_next; end
    always @* begin
        assume (active);
        if (z_on) assume (idle == z_idle_next);             // what the copy of IDLE for the next clock promised comes true
        if (z_on && !z_new && !restart) assume ({z_settings, z_more} == z_before);
    end

    // Tokens (P25, P28)
    wire        z_ctrl   = tx_tag == `TRW_TAG_CTRL;
    wire [3:0]  z_op     = tx_data[15:12];
    wire        z_jamcmd = z_ctrl && z_op == 4'd11;
    wire        z_rxcmd  = z_jamcmd || (z_ctrl && (z_op == 4'd9 || (z_op == 4'd6 && tx_data[5])));

    // The queue: the bits still to go out, the next one in z_q[0]. Then SE0 bits and the J bit.
    reg  [15:0] z_q;
    reg  [4:0]  z_left, z_zeros;
    reg         z_j, z_feeds;                               // z_feeds: these bits go into the TX CRC
    reg         z_hold;                                     // WAIT [1]
    reg         z_drop, z_silent;                           // discard until SYNC or WAIT [1]; listen-only
    reg         z_first;                                    // SYNC: the next bit starts a frame
    reg  [1:0]  z_check;                                    // LINE: readback and stuffing
    reg         z_stuffs;
    reg  [15:0] z_crc;                                      // at the left edge, the top bit is bit 15
    wire [4:0]  z_pad    = crc_width >= 16 ? 5'd0 : 5'd16 - crc_width;
    wire [4:0]  z_width  = crc_width >= 16 ? 5'd16 : crc_width;
    wire        z_empty  = z_left == 0 && z_zeros == 0 && !z_j;
    wire        z_take   = live && tx_avail && (z_rxcmd || (z_empty && (!z_hold || smp)));
    wire        z_tx     = z_take && !z_rxcmd;
    wire        z_word   = z_tx && tx_tag == `TRW_TAG_DATA && !z_drop;
    wire        z_line   = z_tx && z_ctrl && z_op == 4'd10 && !z_drop;
    wire        z_sync   = z_tx && z_ctrl && z_op == 4'd5;
    wire        z_wait   = z_tx && z_ctrl && z_op == 4'd7 && tx_data[1];
    wire [4:0]  z_len    = (tx_lentok ? tx_data[15:12] : nbits) + 5'd1;
    wire [15:0] z_pay    = tx_lentok ? {4'd0, tx_data[11:0]} : tx_data;
    wire [15:0] z_sum    = (tx_data[6] ? crc_init << z_pad : z_crc) ^ (crc_xor << z_pad);   // [6] acts before [3]
    reg  [15:0] z_bits, z_sums;                             // in the order in which they go out
    integer     z_i;
    always @* for (z_i = 0; z_i < 16; z_i = z_i + 1) begin
        z_bits[z_i] = z_i < z_len && z_pay[order ? z_len - 5'd1 - z_i[4:0] : z_i[4:0]];
        z_sums[z_i] = z_sum[15 - z_i];
    end

    // The bit on the line
    reg         z_drives, z_level, z_se0, z_isjam;          // z_level: line level
    reg  [1:0]  z_mode, z_last;                             // its readback, and that of the last bit before a stuff bit
    reg         z_run_l, z_due;                             // stuffing: the run of equal data bits, a stuff bit is next
    reg  [3:0]  z_run;
    reg         z_own;
    wire        z_now    = z_drives ? z_level : idle;

    // JAM: a response, or the armed one after an error
    reg  [4:0]  z_jn, z_an;                                 // bits left; bits of the armed one
    reg  [2:0]  z_jw;                                       // sample points before the first bit
    reg         z_jl, z_al, z_armed, z_fire;
    wire        z_jambit = bnd && (z_fire || (z_jn != 0 && z_jw == 0));

    // What starts now. A stuff bit goes first (P25), then the queue.
    wire        z_other  = bus_idle && a_prev == idle && a_in != idle;                      // another node starts a frame
    wire        z_b      = z_due ? !z_run_l : z_q[0];                                       // the next data bit
    wire        z_l      = !nrzi ? z_b : z_b ? z_now : !z_now;                              // its line level (P29)
    wire        z_joins  = z_other && z_first && z_left != 0 && !z_due && z_l != idle && !z_jambit;         // P21
    wire        z_free   = bnd && !z_jambit;
    wire        z_goes   = z_free && (z_due ? z_left != 0 || z_zeros != 0 : z_left != 0 && (!z_first || bus_idle));  // P25
    wire        z_bitgo  = z_goes || z_joins;
    wire        z_opens  = z_goes && !z_due && bus_idle && (z_first || z_l != idle);        // P-G32: our frame starts
    wire        z_begins = z_opens || z_joins;
    wire [3:0]  z_run1   = z_begins || z_b != z_run_l ? 4'd1 : z_run == 15 ? 4'd15 : z_run + 4'd1;

    // Readback (P26)
    wire        z_look   = smp && z_drives && !z_isjam;
    wire        z_differ = a_in != z_level;
    wire        z_lost   = z_look && z_mode == 1 && z_differ;
    wire        z_bad    = z_look && ((z_mode == 2 && !z_differ) || (z_mode == 3 && z_differ));
    wire        z_tell   = z_lost || (z_look && z_mode == 2) || (z_look && z_mode == 3 && z_differ);
    wire        z_error  = z_bad || s_err;
    wire        z_stop   = z_lost || z_bad || (s_err && z_own);

    always @(posedge clk)
        if (!rst_n || restart) begin
            z_q <= 0; z_left <= 0; z_zeros <= 0; z_j <= 0; z_feeds <= 0; z_hold <= 0; z_drop <= 0; z_silent <= 0; z_first <= 0;
            z_check <= 0; z_stuffs <= 0; z_crc <= 0; z_drives <= 0; z_level <= 0; z_se0 <= 0; z_isjam <= 0; z_mode <= 0;
            z_last <= 0; z_run_l <= 0; z_due <= 0; z_run <= 0; z_own <= 0; z_jn <= 0; z_an <= 0; z_jw <= 0; z_jl <= 0;
            z_al <= 0; z_armed <= 0; z_fire <= 0;
        end else begin
            if (smp && !s_bit && z_jw != 0) z_jw <= z_jw - 3'd1;                            // a response waits for d + 1 samples
            // the next bit
            if (bnd || z_joins) begin z_drives <= 0; z_se0 <= 0; z_isjam <= 0; end
            if (z_jambit) begin
                z_drives <= 1; z_isjam <= 1; z_level <= z_fire ? z_al : z_jl;
                if (z_fire) begin z_jl <= z_al; z_jn <= z_an - 5'd1; z_jw <= 0; z_armed <= 0; z_fire <= 0; end
                else z_jn <= z_jn - 5'd1;
            end else if (z_bitgo) begin
                z_drives <= 1; z_level <= z_l; z_run_l <= z_b; z_run <= z_run1;
                z_due    <= z_stuffs && stuff_n != 0 && z_run1 == stuff_n && (!stuff_lvl[1] || z_b == stuff_lvl[0]);
                z_mode   <= z_due ? z_last : z_check;
                z_last   <= z_due ? z_last : z_check;
                if (!z_due) begin
                    z_q <= z_q >> 1; z_left <= z_left - 5'd1;
                    if (z_feeds) z_crc <= {z_crc[14:0], 1'b0} ^ (z_crc[15] != z_b ? crc_poly << z_pad : 16'd0);
                end
            end else if (z_free && z_left == 0 && z_zeros != 0) begin
                z_drives <= 1; z_level <= 0; z_se0 <= 1; z_mode <= z_check; z_zeros <= z_zeros - 5'd1;
            end else if (z_free && z_left == 0 && z_j) begin
                z_drives <= 1; z_level <= idle; z_mode <= z_check; z_j <= 0;
            end else if (z_free && z_due) begin z_due <= 0; z_run <= 0; end                 // P25: nothing follows
            if (z_begins) begin z_first <= 0; z_own <= 1; end
            // JAM (P28)
`ifdef STRICT_ONCE
            if (z_error && z_armed && !z_silent && !(z_jambit && z_fire)) z_fire <= 1;
`else
            if (z_error && z_armed && !z_silent) z_fire <= 1;                               // BUGS #188
`endif
            if (z_take && z_jamcmd && !tx_data[1]) begin
                if (tx_data[2]) z_silent <= 0;
                else if (tx_data[4] && tx_data[0]) begin z_armed <= 0; z_fire <= 0; end
                else if (tx_data[4]) begin z_armed <= 1; z_an <= tx_data[11:8] + 5'd1; z_al <= tx_data[5]; end
                else if (!z_own && !z_silent && !tx_data[0]) begin
                    z_jn <= tx_data[11:8] + 5'd1; z_jw <= tx_data[7:6] + 3'd1; z_jl <= tx_data[5];
                end
            end
            // tokens for the queue
            if (smp) z_hold <= 0;
            if (z_wait) begin z_hold <= 1; if (!z_silent) z_drop <= 0; end
            if (z_word) begin z_q <= z_bits; z_left <= z_len; z_feeds <= 1; end
            if (z_sync && !z_silent) begin z_first <= 1; z_crc <= crc_init << z_pad; z_drop <= 0; z_due <= 0; end
            if (z_line) begin
                z_check <= tx_data[1:0]; z_stuffs <= tx_data[2];
                if (tx_data[6]) z_crc <= crc_init << z_pad;
                if (tx_data[3]) begin z_q <= z_sums; z_left <= z_width; z_feeds <= 0; end
                if (tx_data[4]) begin z_zeros <= tx_data[11:8] + 5'd1; z_j <= 1; end
            end
            // the end of a frame, and what clears the queue
            if ((z_other && !z_begins) || ((goes_idle || se0_s) && !z_begins)) z_own <= 0;
            if (z_stop || (z_take && z_jamcmd && tx_data[1])) begin
                z_left <= 0; z_zeros <= 0; z_j <= 0; z_due <= 0; z_first <= 0; z_drop <= 1; z_own <= 0;
            end
            if (z_take && z_jamcmd && tx_data[1]) begin     // listen-only: nothing is driven
                z_silent <= 1; z_drives <= 0; z_se0 <= 0; z_isjam <= 0; z_jn <= 0; z_jw <= 0; z_fire <= 0;
            end
        end

    // What goes to the lanes and the host (P26): the RX producer, and one place to wait. What waits goes first, then the token
    // of the receiver (its own proof), then our reports. If only one can wait, it is the first report, or else the first word.
    reg         z_w_v, z_w_v1, z_out_v, z_over;
    reg  [17:0] z_w, z_w1, z_out;
    reg  [3:0]  z_ev;
    reg  [17:0] z_ev_d;
    always @* begin
        z_ev = {!live ? 3'd0 : {z_sync && z_silent, (z_opens && z_first) || z_joins, z_tell}, fr_want};
        z_w_v1 = z_w_v; z_w1 = z_w; z_out_v = 0; z_out = 0; z_over = 0;
        if (z_w_v && rx_free) begin z_out_v = 1; z_out = z_w; z_w_v1 = 0; end
        for (z_i = 0; z_i < 4; z_i = z_i + 1) if (z_ev[z_i]) begin
            z_ev_d = z_i == 0 ? {fr_tag, fr_data} : z_i == 2 ? {`TRW_TAG_EVENT, 16'h9001} : z_i == 3 ? {`TRW_TAG_EVENT, 16'hC001} :
                     {`TRW_TAG_EVENT, (z_mode == 1 ? 16'h8000 : z_mode == 2 ? 16'hA000 : 16'hB000) | {1'b0, a_in, 14'd0} | {4'd0, lcnt, 1'b0}};
            if (!z_w_v1 && !z_out_v && rx_free) begin z_out_v = 1; z_out = z_ev_d; end
            else if (!z_w_v1) begin z_w_v1 = 1; z_w1 = z_ev_d; end
            else begin
                z_over = 1;
                if (z_i != 0 && !(z_w1[17:16] == `TRW_TAG_EVENT && z_w1[15])) z_w1 = z_ev_d;
            end
        end
    end
    always @(posedge clk) if (!rst_n || restart) begin z_w_v <= 0; z_w <= 0; end else begin z_w_v <= z_w_v1; z_w <= z_w1; end

    reg z_lvl_next, z_se0_next;
    always @(posedge clk) begin z_lvl_next <= tx_lvl_next; z_se0_next <= tx_se0_next; end
    always @* if (z_on && rst_n && !restart) begin
        assert (tx_take == z_take);
        assert (tx_drv == z_drives && tx_se0 == (z_drives && z_se0) && tx_lvl == z_now);
        assert (tx_lvl == z_lvl_next && tx_se0 == z_se0_next);
        assert (own == z_own);
        assert (o_start == z_opens);                        // the proofs of the receiver and the bit clock take it from here
        assert (rx_load == z_out_v && ovr_set == z_over);
        if (rx_load) assert ({rx_tag, rx_data} == z_out);
    end
    // How the two keep the same things. This connects their states for the induction.
    integer z_k;
    always @* if (z_on && rst_n && !restart) begin
        assert (!(bus_idle && in_frame));
        assert (qn == z_left && sq == z_zeros && jq == z_j && z_left <= 16 && z_zeros <= 16 && (!z_zeros || z_j));
        for (z_k = 0; z_k < 16; z_k = z_k + 1) if (z_k < z_left) assert (z_q[z_k] == (q_hi ? q[z_left - 1 - z_k] : q[z_k]));
        if (z_left != 0) assert (z_feeds == !q_crc);
        assert (wt_p == z_hold && dsc == z_drop && txoff == z_silent && sync_p == z_first && (!z_silent || z_drop));
        assert (rbm == z_check && ts_on == z_stuffs && z_crc == tcrc << z_pad && (tcrc & ~(16'hffff >> z_pad)) == 0);
        assert (drv == z_drives && (!drv || (tlv == z_level && jbit == z_isjam && se0_r == z_se0)) && (drv || !se0_r));
        if (z_drives && !z_isjam) assert (tmode == z_mode);
        assert (ts_p == z_due && trl == z_run_l && trc == z_run && (!z_due || rbm_s == z_last));
        assert (av == z_armed && af == z_fire && (!z_armed || (z_an == an + 5'd1 && al == z_al)));
        assert (!(jp && jdv) && (!z_fire || z_an == an + 5'd1 && al == z_al));
        assert (jp == (z_jn != 0 && !(jdv && jb != 0)) || jdv);
        if (jp) assert (z_jn == jb + 5'd1 && z_jw == jc && z_jl == jl && z_jw <= 4);
        else if (jdv) assert (z_jn == jb && z_jw == 0 && (jb == 0 || z_jl == jl));
        else assert (z_jn == 0 && z_jw == 0);
        if (z_silent) assert (!z_drives && z_jn == 0 && !z_fire && z_left == 0 && z_empty && !z_due && !z_first && !z_own);
        assert (st_v == z_w_v && (!z_w_v || {st_t, st_d} == z_w));
        if (z_j && (z_due || z_left != 0)) assert (z_zeros != 0);
    end
