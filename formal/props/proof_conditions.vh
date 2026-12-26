// What the proofs of the parts take for granted, checked on trw_chip.v with the real settings store (trw_pin_cfg.v), slot store
// (trw_slots.v), host decoder and channels. Written from ARCHITECTURE.md sections 4, 5, 7.2 and 9. scripts/formal_proof_conditions.py puts the
// pieces into copies of trw_chip.v and trw_chan_port.v; chip_stand_ins.v takes the place of the other parts.
    // ---- for the whole chip ----
    (* anyconst *) reg [4:0] z_w;                           // any word of a unit's settings
    (* anyconst *) reg [5:0] z_s;                           // any word of a lane's slots and constants
    reg         z_on = 1'b0;
    reg  [15:0] z_time;                                     // clocks since the reset
    always @(posedge clk) begin z_on <= 1; z_time <= rst_n ? z_time + 1 : 0; if (!z_on) assume (!rst_n); end
    // the bits of each word that exist (table in 7.2), word 0 last: in every unit, and in U0
    localparam [351:0] Z_ALL  = 144'h03ff_0fff_ffff_ffff_ffff_07ff_0fff_1fff_1fff;
    localparam [351:0] Z_FULL = 352'hffff_ffff_ffff_ffff_ffff_ffff_ffff_00ff_ffff_0fff_1fff_0fff_1fff_03ff_0fff_ffff_ffff_ffff_07ff_0fff_1fff_7fff;

            // ---- for each pin unit u ----
            reg          z_known = 1'b0, z_carrier = 1'b0, z_times = 1'b0, z_mode = 1'b0;   // written since power-up
            reg  [15:0]  z_word;
            reg          z_took, z_normal, z_moved;
            wire [351:0] z_mask = u == 0 ? Z_FULL : Z_ALL;
            wire         z_to = pcfg_we[u] && pcfg_waddr < 22;
            always @(posedge clk) begin
                // What the host wrote last is what the unit sees one clock later. A write during a reset may be lost.
                if (z_to && pcfg_waddr == z_w) begin z_known <= rst_n; z_word <= hwd; end
                if (z_known && z_w < 22) assert (cfg[16*z_w +: 16] == (z_word & z_mask[16*z_w +: 16]));
                // what is worked out from the settings in advance
                if (z_to && (pcfg_waddr == 13 || pcfg_waddr == 14)) z_carrier <= rst_n;
                if (z_to && pcfg_waddr >= 4 && pcfg_waddr <= 7) z_times <= rst_n;
                if (z_to && pcfg_waddr == 0) z_mode <= rst_n;
                if (z_carrier || u != 0) assert (carrier_active == (cfg[231:208] >= 24'd512));                      // P30: 2 clocks
                if (z_times || u != 0) assert (sample_delta == {1'b0, cfg[119:96]} - {1'b0, cfg[87:64]});
                if (z_mode || u != 0) assert (bitsync_active == (u == 0 && cfg[4:0] == {2'd3, 3'd4}));
                // Over a normal connection no two tokens come in two clocks. Only a tap, or moving the connection, can do that.
                z_took <= rst_n && take[C_U+u] && avail[C_U+u];
                z_normal <= !port_state[10*(C_U+u) + 1]; z_moved <= port_we[C_U+u];
                if (z_on && z_took && z_normal && !z_moved) assert (!avail[C_U+u]);
            end

            // ---- for each lane k ----
            reg         z_known = 1'b0;
            reg  [15:0] z_word;
            wire [3:0]  z_slot = z_s[5:2];
            wire [52:0] z_bits = slots >> 53*z_slot;
            wire [63:0] z_seen = z_slot == 12 ? kk : {11'd0, z_bits};
            always @(posedge clk) begin
                if (slot_we[k] && slot_waddr == z_s) begin z_known <= rst_n; z_word <= hwd; end
                if (z_known && z_slot <= 12)
                    assert (z_seen[16*z_s[1:0] +: 16] == (z_slot < 12 && z_s[1:0] == 3 ? z_word & 16'h001f : z_word));
                // the clock counter and the turn at the SRAM that each lane sees
                if (z_on) assert (regs[15:0] == z_time && regs[16] == (z_time[1:0] == k));
            end

    // ---- for each channel port ----
    reg z_on = 1'b0;                                        // for the induction: its two forms of the chosen source agree
    wire [N-1:0] z_chosen = 16'd1 << sel;
    always @(posedge clk) begin z_on <= 1; if (z_on) assert (select_mask == z_chosen); end
