// The frame receiver of the bit-sync engine (CAN, USB, HDLC), written from ARCHITECTURE.md rules P20, P21, P23, P24, P27
// and P29: bus idle, frame start and end, stuff bits, CRC, words, flags and SE0. scripts/formal_bitsync_rx_reference.py
// puts it into trw_pin_bs.v and proves that every token of the receiver, bus idle, "in a frame" and LATE are the same in
// every clock.
//
// Taken from the real engine: the clock of each sample point, whether our own sender drives a bit or starts a frame, and
// whether the frame is ours. The proofs of the bit clock and the sender show that these are right, and this one shows what they
// take from the receiver. Conditions: the settings change only with a restart, a reset lasts two clocks (H1), a sample point lies
// at least one clock after the start of its bit, and a frame has fewer than 2,048 line bits (BUGS #158). Written as the chip does it: line bits
// count from 0 (BUGS #161), words are made from the first edge after an idle line (#162), and a word that finds the
// producer full is lost (#164).
    reg z_on = 1'b0;
    always @(posedge clk) z_on <= 1'b1;
    always @* if (!z_on) assume (!rst_n);
    wire [83:0] z_settings = {idle, order, nrzi, oe_auto, delim, idle_bits, nbits, rx_nbits, stuff_n, stuff_lvl,
                               crc_width, crc_skip, crc_poly, crc_init, crc_res};
    reg  [83:0] z_before;
    reg          z_rst = 1'b1, z_rst2 = 1'b1;               // no reset one and two clocks ago
    reg          z_a_before;
    always @(posedge clk) begin z_before <= z_settings; z_rst <= rst_n; z_rst2 <= z_rst; z_a_before <= a_in; end
    always @* begin
        assume (active);
        assume (sampleofs >= 24'd256 && sampleofs < period && sample_delta == {1'b0, sampleofs} - {1'b0, period});
        if (z_on) assume (a_prev == z_a_before);
`ifdef ONLY_FLAGS                                           // a quick search for mistakes that need a flag or an abort
        assume (delim == 2'd1 && stuff_n == 4'd2 && period == 24'd512 && sampleofs == 24'd256 && sjw == 0 && !nrzi);
`endif
        if (z_on && rst_n && !restart && (z_rst || !z_rst2)) assume (z_settings == z_before);
        if (z_on && rst_n) assume (z_rst || !z_rst2);       // H1: a reset lasts two clocks
    end

    // Tokens for the receiver (P18, P24, P25)
    wire        z_cmd    = tx_take && tx_tag == `TRW_TAG_CTRL;
    wire        z_setn   = z_cmd && tx_data[15:12] == 4'd6 && tx_data[5];
    wire        z_length = z_cmd && tx_data[15:12] == 4'd9;

    // The line
    wire        z_flags  = delim == 2'd1;
    reg         z_line;                                     // at the last sample point
    reg  [4:0]  z_quiet;                                    // recessive samples in a row, 31 = 31 or more
    reg         z_idle, z_frame;
    wire        z_bit    = nrzi ? a_in == z_line : a_in;    // P29
    wire        z_se0    = smp && z_frame && delim == 2'd2 && !a_in && !b_in;
    wire        z_sleep  = smp && a_in == idle && idle_bits != 0 && z_quiet + 6'd1 >= idle_bits && !drv
                           && !(z_frame && delim == 2'd2);  // P20: this sample makes the bus idle
`ifdef STRICT_ABORT
    wire        z_unread = z_sleep && !(z_flags && z_mark); // P20: an abort is still reported
`else
    wire        z_unread = z_sleep;
`endif
    wire        z_opens  = (z_idle && a_prev == idle && a_in != idle) || o_start;           // P21, P-G32
    wire        z_sample = smp && z_frame && !z_se0 && !z_unread;                           // a line bit of the frame

    // Stuff bits, flags and aborts (P23, P27)
    reg         z_stuffing, z_after;                        // until bit n; the one line bit after it (P24)
    reg         z_level;                                    // the run of equal bits so far
    reg  [3:0]  z_run;
    reg         z_mark;                                     // DELIM = flag: STUFF_N + 1 equal bits have come
    wire        z_same   = z_bit == z_level;
    wire        z_due    = stuff_n != 0 && z_run == stuff_n && (!stuff_lvl[1] || z_level == stuff_lvl[0])
                           && (z_stuffing || z_after) && !z_mark;
    wire        z_stuff  = z_sample && z_due && !z_same;
    wire        z_wrong  = z_sample && z_due && z_same && !z_flags;
    wire        z_marks  = z_sample && z_due && z_same && z_flags;
    wire        z_flag   = z_sample && z_mark && !z_same;
    wire        z_abort  = z_sample && z_mark && z_same;

    // Data bits. With DELIM = flag a bit counts only when STUFF_N + 1 newer ones have come.
    reg         z_open;                                     // words are being made
    reg  [15:0] z_held;
    reg  [4:0]  z_holds;
    wire        z_data   = z_sample && !z_due && !z_mark && z_open;
    wire        z_full   = z_holds == stuff_n + 5'd1;
    wire        z_commit = z_data && (!z_flags || z_full);
    wire        z_b      = z_flags ? z_held[stuff_n] : z_bit;

    // The word: its bits in the order in which they came, the first one in z_word[0]
    reg  [15:0] z_word;
    reg  [4:0]  z_count, z_setn_n;                          // z_setn_n = 0: RX_NBITS, or NBITS if that is 0
    wire [4:0]  z_wlen   = z_setn_n != 0 ? z_setn_n : rx_nbits == 0 ? nbits + 5'd1 : rx_nbits > 16 ? 5'd16 : rx_nbits;
    wire [4:0]  z_count1 = z_count + z_commit;
    reg  [15:0] z_word1, z_value;
    integer     z_i;
    always @* begin
        z_word1 = z_word;
        if (z_commit) z_word1[z_count[3:0]] = z_b;
        z_value = 16'd0;
        for (z_i = 0; z_i < 16; z_i = z_i + 1)
            if (z_i < z_count1) z_value[z_i] = z_word1[order ? z_count1 - 5'd1 - z_i[4:0] : z_i[4:0]];
    end

    // CRC (P24): the register is kept at the left edge, so its top bit is always bit 15
    reg  [11:0] z_lines, z_bits;                            // line bits and data bits of this frame
    reg  [15:0] z_crc;
    wire [4:0]  z_pad    = crc_width >= 16 ? 5'd0 : 5'd16 - crc_width;
    wire [15:0] z_crc1   = !z_commit || z_bits < crc_skip ? z_crc :
                           {z_crc[14:0], 1'b0} ^ (z_crc[15] != z_b ? crc_poly << z_pad : 16'd0);
    wire        z_good   = z_crc1 == crc_res << z_pad;

    // The length from FRAME, for this frame and for the next one
    reg         z_n_v, z_next_v;
    reg  [10:0] z_n, z_next;
    wire        z_end    = z_commit && z_n_v && z_bits + 12'd1 == z_n;
`ifdef STRICT_LATE
    wire        z_late   = z_length && !tx_data[11] && (!z_frame || !z_open || z_bits + z_commit >= tx_data[10:0]);
`else
    wire        z_late   = z_length && !tx_data[11] && (!z_frame || !z_open || z_bits >= tx_data[10:0]);
`endif

    // What goes out
    wire        z_verdict = z_end || (z_open && (z_se0 || (z_flag && z_bits != 0)));
    wire        z_error   = z_wrong && (z_open || z_after);
    wire        z_aborts  = z_abort && z_open && z_bits != 0;
    wire        z_full_w  = z_commit && !z_end && z_count1 == z_wlen;
    wire        z_say     = z_verdict || z_error || z_aborts || z_full_w;
    wire [1:0]  z_tag     = z_error || z_aborts || (z_verdict && !z_good) ? `TRW_TAG_ERR :
                            z_verdict ? `TRW_TAG_EVENT : `TRW_TAG_DATA;
    wire [15:0] z_token   = z_error ? {4'd1, z_lines} : z_aborts ? {4'd2, z_lines} :
                            z_verdict ? {1'b0, z_good && own, 2'd0, z_value[11:0]} : z_value;

    always @(posedge clk)
        if (!rst_n || restart) begin
            z_line <= idle; z_quiet <= 0; z_idle <= 0; z_frame <= 0; z_stuffing <= 0; z_after <= 0; z_level <= 0; z_run <= 0;
            z_mark <= 0; z_open <= 0; z_held <= 0; z_holds <= 0; z_word <= 0; z_count <= 0; z_setn_n <= 0; z_lines <= 0;
            z_bits <= 0; z_crc <= 0; z_n_v <= 0; z_next_v <= 0; z_n <= 0; z_next <= 0;
        end else begin
            if (smp) begin z_line <= a_in; z_quiet <= a_in != idle ? 5'd0 : z_quiet == 31 ? 5'd31 : z_quiet + 5'd1; end
            if (z_sample) begin
                if (!z_sleep) z_lines <= z_lines + 12'd1;
                z_after <= z_after && (z_marks || z_abort);       // it is over once this bit is no flag
                if (z_stuffing || z_after) begin
                    z_level <= z_bit;
                    z_run   <= !z_same ? 4'd1 : z_run == 15 ? 4'd15 : z_run + 4'd1;
                end
                z_mark <= z_marks;
            end
            if (z_wrong) begin z_open <= 0; z_stuffing <= 0; end
            if (z_abort) z_open <= 0;
            if (z_data && z_flags) begin z_held <= {z_held[14:0], z_bit}; if (!z_full) z_holds <= z_holds + 5'd1; end
            if (z_commit) begin z_bits <= z_bits + 12'd1; z_crc <= z_crc1; z_word <= z_word1; z_count <= z_count1; end
            if (z_length && !tx_data[11] && !z_late) begin z_n_v <= 1; z_n <= tx_data[10:0]; end
            if (z_full_w || z_setn) z_count <= 0;
            if (z_setn) z_setn_n <= tx_data[4:0] == 0 || tx_data[4:0] > 16 ? 5'd16 : tx_data[4:0];
            if (z_end) begin z_open <= 0; z_stuffing <= 0; z_after <= 1; end
            if (z_se0 || z_sleep) begin z_frame <= 0; z_open <= 0; z_stuffing <= 0; z_after <= 0; z_mark <= 0; end
            if (z_sleep) z_idle <= 1;
            if (z_opens || z_flag) begin                    // a new frame
                z_idle <= 0; z_frame <= 1; z_open <= 1; z_stuffing <= 1; z_after <= 0; z_mark <= 0;
                z_lines <= 0; z_bits <= 0; z_count <= 0; z_holds <= 0;
                z_crc <= crc_init << z_pad;
                z_n_v <= z_next_v; z_n <= z_next; z_next_v <= 0;
            end
            if (z_opens) begin z_level <= !idle; z_run <= 0; end                            // its first bit starts a run
`ifdef STRICT_NEXT
            if (z_length && tx_data[11]) begin z_next_v <= 1; z_next <= tx_data[10:0]; end
`else
            if (z_length && tx_data[11]) begin z_next_v <= !(z_opens || z_flag); z_next <= tx_data[10:0]; end
`endif
        end

    always @* if (z_on && rst_n && !restart) begin
        assume (z_lines < 12'd2047);
        assert (bus_idle == z_idle && in_frame == z_frame);
        assert (late_set == z_late);
        if (z_say && live && !(oe_auto && own)) begin       // P29: with OE_AUTO our own frames are not reported
            assert (rx_load == rx_free && ovr_set >= !rx_free);
            if (rx_load) assert (rx_tag == z_tag && rx_data == z_token);
        end else if (rx_load) assert (rx_tag == `TRW_TAG_EVENT && rx_data[15]);             // the sender's reports (P26)
        // The sender's proof takes these from the real receiver.
        assert (goes_idle == z_sleep && se0_s == z_se0 && s_err == z_wrong && s_bit == z_stuff);
        assert (lcnt == z_lines[10:0]);                                                     // also after the frame (P26)
        assert (fr_want == (z_say && live && !(oe_auto && own)));
    end
    // How the two keep the same things. This connects their states for the induction.
    integer z_k;
    always @* if (z_on && rst_n && !restart) begin
        assert (icnt == z_quiet && rxl == z_line && wlen_o == z_setn_n && z_setn_n <= 16);
        assert (!(z_idle && z_frame) && (z_frame || !(z_open || z_stuffing || z_after || z_mark)));
        assert (words_on == z_open && stuff_on == z_stuffing && post == z_after && f6 == z_mark);
        assert ((!z_open || z_stuffing) && !(z_stuffing && z_after) && (!z_mark || z_flags));
        if (z_stuffing || z_after || z_mark) assert (rl == z_level && rc == z_run);
        if (z_stuffing && !z_open) assert (!fr_v && z_flags);                               // after an abort
        assert (fnx_v == z_next_v && (!z_next_v || fnx_n == z_next));
        assert (!st_v || st_d[15]);
        if (z_open) begin
            assert (dcnt == z_bits[10:0] && z_bits <= z_lines);
            assert (z_crc == crc << z_pad && (crc & ~(16'hffff >> z_pad)) == 0);
            assert (fr_v == z_n_v && (!z_n_v || fr_n == z_n));
            assert (wn == z_count && z_count < z_wlen);
            if (z_flags) assert (hbn == z_holds && z_holds <= stuff_n + 5'd1);
        end
        for (z_k = 0; z_k < 16; z_k = z_k + 1) if (z_open) begin
            if (z_flags && z_k < z_holds) assert (hb[z_k] == z_held[z_k]);
            assert (w[z_k] == (z_k < z_count && z_word[order ? z_count - 5'd1 - z_k[4:0] : z_k[4:0]]));
        end
    end
