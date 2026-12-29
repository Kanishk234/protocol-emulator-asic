// What the proofs of the parts take for granted, checked on trw_chip.v with the real settings store (trw_pin_cfg.v), slot store
// (trw_slots.v), host decoder and channels. Written from ARCHITECTURE.md sections 4, 5, 7.2 and 9. scripts/formal_proof_conditions.py puts the
// pieces into copies of trw_chip.v and trw_chan_port.v; chip_stand_ins.v takes the place of the other parts.
    // ---- for the whole chip ----
    (* anyconst *) reg [4:0] z_w;                           // any word of a unit's settings
    (* anyconst *) reg [5:0] z_s;                           // any word of a lane's slots and constants
    reg         z_on = 1'b0;
    reg  [15:0] z_time;                                     // clocks since the reset
    // The last token of each sender, where it is made: U0-U3, then O0 and O1 of lane 0, O0 and O1 of lane 1, then HOST_IN
    wire [18*9-1:0] z_tok;
    reg  [17:0] z_hin;
    assign z_tok[18*8 +: 18] = z_hin;
    // The senders that a receiver can choose, in the order of the table in 4.6. Receivers: I0 and I1 of lane 0, I0 and I1 of
    // lane 1, U0-U3, HOST_OUT.
    function [3:0] z_from(input integer to, input [3:0] sel);
        if (to < 4) z_from = sel < 4 ? sel : sel == 4 ? 4'd8                                 // units, HOST_IN,
                           : to == 0 ? 4'd7 : to == 2 ? 4'd5                                 // I0: O1 of the lane before
                           : to == 1 ? (sel == 5 ? 4'd6 : 4'd7) : (sel == 5 ? 4'd4 : 4'd5);  // I1: O0 of the next, O1 of the one before
        else z_from = sel == 0 ? 4'd4 : sel == 1 ? 4'd6 : sel == 2 ? 4'd5 : sel == 3 ? 4'd7  // O0 of all lanes, then O1
                    : to < 8 ? 4'd8 : sel == 4 ? 4'd0 : 4'd1;                                // HOST_IN; at HOST_OUT U0 and U1
    endfunction
    // What the host writes, and the table of section 9: which part of the chip does it reach?
    wire [32:0] z_bus;
    wire        z_wr = z_bus[32];
    wire [15:0] z_wa = z_bus[31:16], z_wd = z_bus[15:0];
    reg  [1:0]  z_run, z_step;
    reg         z_live;
    always @(posedge clk)
        if (!rst_n) begin z_run <= 0; z_step <= 0; z_live <= 0; end
        else begin
            if (z_wr && z_wa == 0) z_run <= z_wd[1:0];
            z_step <= z_wr && z_wa == 1 ? z_wd[1:0] & ~z_run : 2'd0;
            if (z_wr && (z_wa == 0 ? z_wd[1:0] != 0 : z_wa == 1 && (z_wd[1:0] & ~z_run) != 0)) z_live <= 1;
            else if (z_wr && z_wa == 0 && z_wd[15]) z_live <= 0;                                // H2a
        end
    wire [8:0]  z_connects = z_wr && z_wa[15:4] == 12'h200 ? 16'd1 << z_wa[3:0] : 16'd0;
    wire [8:0]  z_clears = z_wr && z_wa[15:4] == 12'h204 ? 16'd1 << z_wa[3:0] : 16'd0;
    wire [9:0]  z_setting = {z_wd[9:2], z_wd[1] && !z_connects[8], z_wd[0]};        // F8: HOST_OUT is never a tap
    (* anyconst *) reg [3:0] z_c;                           // any connection: like the last write, or none since the reset
    reg  [9:0]  z_connection;
    always @(posedge clk) if (!rst_n) z_connection <= 0; else if (z_wr && z_wa == 16'h2000 + z_c) z_connection <= z_setting;
    // The pads. Inputs come two clocks late, our own outputs at once (P1, P7).
    reg  [15:0] z_in1, z_in2;
    always @(posedge clk) begin z_in1 <= {uio_in, ui_in}; z_in2 <= z_in1; end
    wire [23:0] z_pads = {z_in2[15:8], uo_out, z_in2[7:0]};
    reg         z_on2 = 1'b0;
    always @(posedge clk) z_on2 <= z_on;

    always @(posedge clk) begin z_on <= 1; z_time <= rst_n ? z_time + 1 : 0; if (!z_on) assume (!rst_n); end
    // the bits of each word that exist (table in 7.2), word 0 last: in every unit, and in U0
    localparam [351:0] Z_ALL  = 144'h03ff_0fff_ffff_ffff_ffff_07ff_0fff_1fff_1fff;
    localparam [351:0] Z_FULL = 352'hffff_ffff_ffff_ffff_ffff_ffff_ffff_00ff_ffff_0fff_1fff_0fff_1fff_03ff_0fff_ffff_ffff_ffff_07ff_0fff_1fff_7fff;

    // ---- for the whole chip, at its end ----
    wire z_sends = z_wr && z_wa >= 16'h6000 && z_wa <= 16'h6003 && hin_free;
    always @(posedge clk) if (z_sends) z_hin <= {z_wa[1:0], z_wd};
    always @(posedge clk) if (z_on && z_c < 9) assert (port_state[10*z_c +: 10] == z_connection);
    always @(posedge clk) if (z_on && avail[8]) assert (head[18*8 +: 18] == z_tok[18*z_from(8, port_state[82 +: 4]) +: 18]);

    // The channels are told what the senders do: which one loads a token now
    wire [8:0]  z_loads;
    wire [225:0] z_fab;
    assign z_loads[8] = z_sends;
    always @(posedge clk) if (z_on) assert (z_fab == {p_valid, p_seq, z_loads, p_tok, take, z_connects, z_setting, z_clears});

    // The turns at the memory (R1): lane 0, lane 1, nobody, the host. Each access goes there unchanged.
    wire [30:0] z_mem;                                      // at the pins of the memory macro
    always @(posedge clk) if (z_on) begin
        assert (z_mem[30:28] == 3'b110);                    // whole words, no self-test
        if (z_time[1:0] == 0) assert (z_mem[27:0] == {rst_n && l_en[0], l_we[0], !l_we[0], l_addr[8:0], l_wd[15:0]});
        if (z_time[1:0] == 1) assert (z_mem[27:0] == {rst_n && l_en[1], l_we[1], !l_we[1], l_addr[17:9], l_wd[31:16]});
        if (z_time[1:0] == 2) assert (!z_mem[27]);
        if (z_time[1:0] == 3) assert (z_mem[27:0] == {rst_n && h_en, h_we, !h_we, h_addr, h_wd});
    end

    wire [15:0] z_memsays;
    always @(posedge clk) assert (s_rdata == z_memsays && hin_free == (!p_valid[8] || all_taken[8]));
    // What the host reads comes from the right places: the clock counter, flags, connections, owners, channels, the memory and ...
    wire [589:0] z_reads;
    wire [203:0] z_shows;                                   // ... the lanes. Their bits are numbered as in host_map.vh
    generate for (k = 0; k < 2; k = k + 1) begin : g_shows
        wire [179:0] z_lane = z_reads[180*k +: 180];
        always @(posedge clk) if (z_on) begin
            assert (z_lane[101:0] == z_shows[102*k +: 102]);
            assert (z_lane[105:102] == {p_seq[4+2*k +: 2], p_valid[4+2*k +: 2]} && z_lane[141:106] == z_tok[18*(4+2*k) +: 36]);
            assert (z_lane[143:142] == avail[2*k +: 2] && z_lane[179:144] == head[36*k +: 36]);
        end
    end endgenerate
    always @(posedge clk) if (z_on2)
        assert (z_reads[589:360] == {z_time, z_time[1:0] == 2'd3, z_pads[6:4], late, overrun, own_q, hin_free, avail[8], head[18*8 +: 18],
                                     s_rdata, port_state, dropped, rst_n});

    // An output pad shows pin A or else pin N of its owner, if that pin is set to this pad (7.1). MISO and IRQ belong to the host.
    (* anyconst *) reg [3:0] z_p;                           // uo_out 0-7, uio 0-7
    reg  [2:0]  z_owner;
    always @(posedge clk) if (!rst_n) z_owner <= 7; else if (z_wr && z_wa == 16'h30c0 + z_p && z_p != 3 && z_p != 6) z_owner <= z_wd[2:0];
    wire [47:0] z_owners;                                   // the real ones, to connect the two for the induction
    always @(posedge clk) if (z_on) assert (z_owners[3*z_p +: 3] == z_owner && (own_raddr != z_p || own_q == z_owner));
    always @(posedge clk) if (z_on && p_valid[8]) assert (p_tok[18*8 +: 18] == z_hin);
    wire [4:0]  z_number = {1'b0, z_p} + 5'd8;
    wire [1:0]  z_o = z_owner[1:0];
    wire        z_by_a = z_owner < 4 && pin_a[5*z_o +: 5] == z_number, z_by_n = z_owner < 4 && !z_by_a && pin_n[5*z_o +: 5] == z_number;
    wire [15:0] z_out = {uio_out, uo_out};
    always @(posedge clk) if (z_on) begin
        if (z_p == 3) assert (z_out[z_p] == miso);
        else if (z_p == 6) assert (z_out[z_p] == irq);
        else assert (z_out[z_p] == (z_by_a ? a_out[z_o] : z_by_n ? n_out[z_o] : 1'b0));
        if (z_p >= 8) assert (uio_oe[z_p[2:0]] == (z_by_a ? a_oe[z_o] : z_by_n ? n_oe[z_o] : 1'b0));
    end

            // ---- for each pin unit u ----
            reg          z_known = 1'b0, z_carrier = 1'b0, z_times = 1'b0, z_mode = 1'b0;   // written since power-up
            reg  [15:0]  z_word;
            reg          z_took, z_normal, z_moved;
            wire [351:0] z_mask = u == 0 ? Z_FULL : Z_ALL;
            wire         z_to = z_wr && z_run == 0 && z_wa[15:5] == 11'h180 + u && z_wa[4:0] < 22;
            wire [4:0]   z_word_no = z_wa[4:0];
            reg          z_new;                             // P31: a write is a restart, and nothing else is
            reg  [17:0]  z_rx;
            assign z_tok[18*u +: 18] = z_rx;
            assign z_loads[u] = rx_load && rx_free;
            wire [351:0] z_cfg = z_told[394:43];
            always @(posedge clk) if (rx_load && rx_free) z_rx <= {rx_tag, rx_data};
            always @(posedge clk) begin
                z_new <= z_to && rst_n;
                if (z_on) assert (restart == z_new);
                // What the host wrote last is what the unit sees one clock later. A write during a reset may be lost.
                if (z_to && z_word_no == z_w) begin z_known <= rst_n; z_word <= z_wd; end
                if (z_known && z_w < 22) assert (z_cfg[16*z_w +: 16] == (z_word & z_mask[16*z_w +: 16]));
                // what is worked out from the settings in advance
                if (z_to && (z_word_no == 13 || z_word_no == 14)) z_carrier <= rst_n;
                if (z_to && z_word_no >= 4 && z_word_no <= 7) z_times <= rst_n;
                if (z_to && z_word_no == 0) z_mode <= rst_n;
                if (z_carrier || u != 0) assert (carrier_active == (cfg[231:208] >= 24'd512));                      // P30: 2 clocks
                if (z_times || u != 0) assert (sample_delta == {1'b0, cfg[119:96]} - {1'b0, cfg[87:64]});
                if (z_mode || u != 0) assert (bitsync_active == (u == 0 && cfg[4:0] == {2'd3, 3'd4}));
                if (z_on) assert (z_told[427] == z_live && z_told[396:395] == (z_wr && z_wa == 16'h0010 + u ? {z_wd[1], z_wd[0]} : 2'd0));
                assert (z_told[428:397] == {restart, live, idle_next, sample_delta, carrier_active, bitsync_active, bitsync_next, rx_free});
                assert (z_says == {u == 0, 4'b1111, u == 1, take[C_U+u], rx_load, rx_tag, rx_data, a_out[u], a_oe[u], n_out[u], n_oe[u], late[u], overrun[u]});
                assert (rx_free == (!p_valid[u] || all_taken[u]));
                // the pads, the pins that the pad owners look at, and the token of the chosen sender
                if (z_on2) assert (z_told[42:19] == z_pads);
                if (z_on && p_valid[u]) assert (p_tok[18*u +: 18] == z_rx);
                assert (pin_a[5*u +: 5] == cfg[20:16] && pin_n[5*u +: 5] == cfg[52:48]);
                if (z_on && z_told[18]) assert (z_told[17:0] == z_tok[18*z_from(4 + u, port_state[10*(4+u) + 2 +: 4]) +: 18]);
                // Over a normal connection no two tokens come in two clocks. Only a tap, or moving the connection, can do that.
                z_took <= rst_n && take[C_U+u] && avail[C_U+u];
                z_normal <= !port_state[10*(C_U+u) + 1]; z_moved <= port_we[C_U+u];
                if (z_on && z_took && z_normal && !z_moved) assert (!avail[C_U+u]);
            end

            // ---- for each lane k ----
            reg         z_known = 1'b0;
            reg  [15:0] z_word;
            wire [3:0]  z_slot = z_s[5:2];
            assign z_tok[18*(4+2*k) +: 36] = ot;
            assign z_loads[5+2*k -: 2] = p_load[5+2*k -: 2];     // from the lane itself
            wire [52:0] z_bits = z_told[102 +: 636] >> 53*z_slot;
            wire [63:0] z_seen = z_slot == 12 ? z_told[38 +: 64] : {11'd0, z_bits};
            always @(posedge clk) begin
                if (z_wr && !z_run[k] && z_wa == 16'h1000 + 256*k + {z_s[5:2], 2'd0, z_s[1:0]}) begin z_known <= rst_n; z_word <= z_wd; end
                if (z_known && z_slot <= 12)
                    assert (z_seen[16*z_s[1:0] +: 16] == (z_slot < 12 && z_s[1:0] == 3 ? z_word & 16'h001f : z_word));
                assert (z_says == {take[2*k +: 2], p_valid[4+2*k +: 2], p_seq[4+2*k +: 2], p_tok[18*(4+2*k) +: 36], p_load[4+2*k +: 2], l_en[k], l_we[k], l_addr[9*k +: 9], l_wd[16*k +: 16]});
                // the tokens of the chosen senders at I0 and I1
                if (z_on && z_told[36]) assert (z_told[17:0] == z_tok[18*z_from(2*k, port_state[10*(2*k) + 2 +: 4]) +: 18]);
                if (z_on && z_told[37]) assert (z_told[35:18] == z_tok[18*z_from(2*k + 1, port_state[10*(2*k+1) + 2 +: 4]) +: 18]);
                // the clock counter and the turn at the SRAM that each lane sees
                if (z_on) assert (z_told[738] == (z_time[1:0] == k) && z_told[754:739] == z_time);
                if (z_on) assert (z_told[794:755] == {z_run[k], z_step[k], all_taken[5+2*k -: 2], s_rdata, z_wr && z_wa >= 16'h5000 + 32*k && z_wa <= 16'h5005 + 32*k,
                                                      lane_hsel, z_wd});
                if (z_told[774]) assert (z_told[773:771] == z_wa[2:0]);
            end

    // ---- for each channel port ----
    reg z_on = 1'b0;                                        // for the induction: its two forms of the chosen source agree
    wire [N-1:0] z_chosen = 16'd1 << sel;
    always @(posedge clk) begin z_on <= 1; if (z_on) assert (select_mask == z_chosen); end
