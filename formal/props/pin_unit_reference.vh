// What a pin unit does around its three engines (timed or linked sender, receiver, bit-sync engine), written from ARCHITECTURE.md
// sections 4.5, 7.1 and 7.2 and rules P7, P15, P19, P29, P31 and P46. scripts/formal_pin_unit_reference.py puts it into trw_pin_unit.v.
// The engines are the real ones, and other proofs cover what they do. Here: every engine gets the right settings and pins, and
// what comes out of them reaches the pads, the channels and the flags as the document says.
    reg z_on = 1'b0, z_new = 1'b1, z_idle_next, z_bs_next;
    reg [`TRW_PC_BITS-1:0] z_before;
    always @(posedge clk) begin
        z_on <= 1; z_new <= restart || !rst_n; z_before <= cfg; z_idle_next <= idle_next; z_bs_next <= bitsync_next;
    end
    // Proven for the chip by formal_proof_conditions.py
    wire z_bs = FULL != 0 && cfg[2:0] == 3'd4 && cfg[4:3] == 2'd3;
    always @* begin
        if (!z_on) assume (!rst_n);
        assume (bitsync_active == z_bs);
        if (z_on) assume (bitsync_active == z_bs_next && cfg[7] == z_idle_next);
        if (z_on && !z_new && !restart) assume (cfg == z_before);
        if (FULL == 0) assume (cfg[351:144] == 0 && cfg[14:13] == 0);      // a basic unit does not have these settings
    end

    // The settings, by word and bit as in the table of 7.2
    wire [15:0] z_w0 = cfg[15:0], z_w1 = cfg[31:16], z_w2 = cfg[47:32], z_w3 = cfg[63:48], z_w5 = cfg[95:80], z_w7 = cfg[127:112],
                z_w8 = cfg[143:128], z_w16 = cfg[271:256], z_w17 = cfg[287:272];
    wire [23:0] z_period = {z_w5[7:0], cfg[79:64]}, z_sample = {z_w7[7:0], cfg[111:96]};
    wire        z_od = z_w0[6], z_idle = z_w0[7];

    // The pins (7.1, P7, P15). A pad number of 24 or more is no pad.
    function z_pad(input [4:0] pad, input none); z_pad = pad < 5'd24 ? pads[pad] : none; endfunction
    wire z_a   = z_w2[11:7] < 5'd24 ? pads[z_w2[11:7]] : z_pad(z_w1[4:0], z_idle);          // pin S if there is one, else A
    wire z_b   = z_pad(z_w1[9:5], 1'b0);
    wire z_c   = z_pad(z_w2[4:0], z_w2[5]);
    wire z_sel = z_c == z_w2[5];
    reg  z_a1, z_b1, z_c1, z_sel1;
    always @(posedge clk) begin z_a1 <= z_a; z_b1 <= z_b; z_c1 <= z_c; z_sel1 <= z_sel; end

    // The answer fence (P46): an event closes it at once. The event's token and then a DATA word open it again
    wire z_fences = RX_EVENT_TX_FENCE != 0 && z_w0[4:3] == 2'd2 && z_w0[2:0] == 3'd1 && (z_w1[12:11] == 2'd1 || z_w1[12:11] == 2'd2)
                    && z_w3[10] && z_w3[9];
    wire z_src    = z_w3[5] ? z_c : z_a;
    wire z_src1   = z_w3[5] ? z_c1 : z_a1;
    wire z_event  = z_src != z_src1 && (z_src ? z_w3[6] : z_w3[7]) && z_b == z_w3[8] && z_b1 == z_w3[8];
    reg  z_closed, z_told;                                    // closed before this clock; the event's token is out
    wire z_fence  = live && z_fences && (z_event || z_closed);
    always @(posedge clk)
        if (!rst_n || restart || !live || !z_fences) begin z_closed <= 0; z_told <= 0; end
        else if (z_event) begin z_closed <= 1; z_told <= load_h; end
        else if (z_closed && z_told && load_h && tag_h == `TRW_TAG_DATA) begin z_closed <= 0; z_told <= 0; end

    // What the engines are told, and that what they answer arrives
    wire [399:0] z_tx;
    wire [399:0] z_rx;
    wire [399:0] z_bsi;
    wire [399:0] z_tx_ref = {rst_n, restart, live, z_w0[2:0], z_w0[5], z_idle, idle_next, z_w0[10], z_w0[11], z_w0[12], z_w1[12:11],
        z_period, z_w5[15:8], z_w7[11:8], cfg[155:144], cfg[156], cfg[171:160], cfg[187:176], cfg[188], cfg[203:192], cfg[231:208],
        carrier_active, z_a, z_b && !z_b1, !z_b && z_b1, z_sel, (z_sel1 && !z_sel) || z_fence, tx_avail && !z_bs && !z_fence, tx_tag, tx_data,
        take_t, lvl_t, lvl_t_next, oe, echo_t, rxset, rxset_n, smp, smp_two, late_t};
    wire [399:0] z_rx_ref = {rst_n, restart, live, z_w0[4:3], z_w0[5], z_idle, z_w0[8], z_w0[9], z_w1[10], z_w3[5], z_w3[7:6],
        z_w3[9:8], z_w3[10], z_period, z_sample, z_w5[15:8], z_w7[11:8], z_w8[4:0], z_w8[9:5], z_a, z_a1, z_b, z_b && !z_b1,
        !z_b && z_b1, z_c, z_c1, z_sel, !z_bs && echo_t, rxset, rxset_n, smp, smp_two, rx_free,
        load_h, tag_h, data_h, ovr_h};
    wire [399:0] z_bs_ref = {rst_n, restart, live, z_bs, idle_next, z_idle, z_w0[5], z_w0[10], z_w0[13], z_w0[14], z_w16[15:14],
        z_period, sample_delta, z_sample, z_w16[7:0], cfg[255:240], z_w16[12:8], z_w16[13], z_w7[11:8], z_w8[4:0], z_w17[3:0], z_w17[5:4],
        z_w17[10:6], z_w17[15:11], cfg[303:288], cfg[319:304], cfg[335:320], cfg[351:336], z_a, z_a1, z_b, tx_avail && z_bs, tx_tag,
        tx_data, rx_free && !load_h,                          // P19: an EVENT goes first
        take_b, late_b, load_b, tag_b, data_b, ovr_b, lvl_b, lvl_b_next, se0_b, se0_b_next, drv_b};

    // The pads (7.1, P15, P29, P31)
    wire z_level = z_bs ? lvl_b : lvl_t;
    wire z_drive = (z_bs && z_w0[14] ? drv_b : oe) && (!z_w2[6] || z_sel1);

    // The flags (4.5, P4): set wins over clear
    reg z_late, z_over;
    always @(posedge clk)
        if (!rst_n || restart) begin z_late <= 0; z_over <= 0; end
        else begin
            z_late <= late_t || late_b || (z_late && !clr_late);
            z_over <= ovr_h || ovr_b || (z_over && !clr_overrun);
        end

    always @* if (z_on) begin
        assert (z_tx == z_tx_ref);
        assert (z_rx == z_rx_ref);
        if (FULL != 0) assert (z_bsi == z_bs_ref);
        assert (tx_take == (z_bs ? take_b : take_t || (z_fence && tx_avail)));
        assert (rx_load == (load_h || load_b));
        if (rx_load) assert ({rx_tag, rx_data} == (load_h ? {tag_h, data_h} : {tag_b, data_b}));
    end
    always @* if (z_on && rst_n && !z_new) begin
        assert (n_oe == z_drive && n_out == (!z_level && !(z_bs && se0_b)));
        assert (a_oe == (z_od ? z_drive && !z_level : z_drive));
        if (a_oe) assert (a_out == (!z_od && z_level));     // open drain never drives high
        assert (late == z_late && overrun == z_over);
    end
    // P31: after a reset and after a settings write the pins show IDLE, and the flags are clear
    always @* if (z_on && rst_n && z_new && !restart) begin
        assert (n_out == !z_idle && n_oe == (!(z_bs && z_w0[14]) && (!z_w2[6] || z_sel1)));
        assert (a_oe == (z_od ? n_oe && !z_idle : n_oe));
        if (a_oe) assert (a_out == (!z_od && z_idle));
        assert (!late && !overrun);
    end
    // The proofs of the bit-sync engine are about the time while it is on. In any other mode it stays out of it.
    always @* if (z_on && rst_n && !z_new && !restart && !z_bs) assert ({take_b, late_b, load_b, ovr_b, se0_b, drv_b} == 0);
    // How the two keep the same things. This connects their states for the induction.
    always @* if (z_on) begin
        assert (a_prev == z_a1 && b_prev == z_b1 && c_prev == z_c1 && sel_q == z_sel1);
        if (!z_new) assert (late == z_late && overrun == z_over);
    end
    generate if (RX_EVENT_TX_FENCE != 0) begin : z_inside
        always @* if (z_on && !z_new) assert (g_linked_event_fence.fenced == z_closed && g_linked_event_fence.delivered == z_told);
    end endgenerate
