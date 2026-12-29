
    // ======== the host map: the table of ARCHITECTURE.md section 9, for every address ========
    // Numbers are those of the table. A read shows the named value, an address that is not listed reads 0.
    integer z_i;
    reg [15:0] z_read;
    wire [7:0] z_lane_word = {3'd0, ra[4:0]};
    wire [179:0] z_lane = ra[5] ? lane_dbg[359:180] : lane_dbg[179:0];
    always @* begin
        z_read = 0;
        if (ra == 16'h0000) z_read = {live, 13'd0, run};
        if (ra == 16'h0002) z_read = time_now;
        if (ra == 16'h0003) z_read = {5'd0, irq_en};
        if (ra == 16'h0004) begin
            for (z_i = 0; z_i < 4; z_i = z_i + 1) z_read[z_i] = overrun[z_i] || late[z_i];
            z_read[8] = hout_avail;
            z_read[9] = hin_free;
            for (z_i = 0; z_i < 72; z_i = z_i + 1) if (dropped[z_i]) z_read[10] = 1;
        end
        for (z_i = 0; z_i < 4; z_i = z_i + 1) if (ra == 16'h0010 + z_i) z_read = {14'd0, late[z_i], overrun[z_i]};
        if (ra == 16'h00fe) z_read = `TRW_SPEC_VERSION;
        if (ra == 16'h00ff) z_read = 16'h7157;
        for (z_i = 0; z_i < 9; z_i = z_i + 1) begin
            if (ra == 16'h2000 + z_i) z_read = {6'd0, port_state[10*z_i +: 10]};
            if (ra == 16'h2040 + z_i) z_read = {8'd0, dropped[8*z_i +: 8]};
        end
        if (ra >= 16'h30c0 && ra <= 16'h30cf) z_read = {13'd0, own_q};
        if (ra >= 16'h5000 && ra <= 16'h503f) case (z_lane_word)
            0, 1, 2, 3: z_read = z_lane[16*z_lane_word[1:0] +: 16];                          // r0-r3
            4: z_read = {12'd0, z_lane[67:64]};                                              // state
            5: z_read = {9'd0, z_lane[74:72], z_lane[71:68]};                                // PEND, flags
            6: z_read = {7'd0, z_lane[83:75]};                                               // rpc
            7: begin z_read[15] = z_lane[84]; z_read[14] = z_lane[101]; end                  // RIR valid, RZ
            8: z_read = z_lane[100:85];
            9: z_read = {10'd0, z_lane[103], z_lane[105], z_lane[102], z_lane[104], z_lane[143:142]};
            10, 12, 14, 16: z_read = {14'd0, z_token[17:16]};
            11, 13, 15, 17: z_read = z_token[15:0];
            default: ;
        endcase
        if (ra == 16'h6004) z_read = {hout_avail, hin_free, 12'd0, hout_head[17:16]};
        if (ra == 16'h6005) z_read = hout_head[15:0];
        if (ra >= 16'h8000 && ra <= 16'h81ff) z_read = h_rq;
    end
    wire [1:0]  z_which = z_lane_word[2:1] - 2'd1;                                           // i0, i1, o0, o1
    wire [17:0] z_token = z_which == 0 ? z_lane[161:144] : z_which == 1 ? z_lane[179:162]
                        : z_which == 2 ? z_lane[123:106] : z_lane[141:124];

    // A write reaches the one block that the table names, and nothing else.
    reg z_started = 0;
    always @(posedge clk) z_started <= 1;
    always @* if (!z_started) assume(!rst_n);
    always @* if (z_started) begin
        assert(rd_data == z_read);
        for (z_i = 0; z_i < 2; z_i = z_i + 1) begin
            assert(slot_we[z_i] == (wr && wa >= 16'h1000 + 256*z_i && wa <= 16'h10ff + 256*z_i && wa[3:2] == 0 && !run[z_i]));
            assert(lane_hwe[z_i] == (wr && wa >= 16'h5000 + 32*z_i && wa <= 16'h5005 + 32*z_i));
        end
        if (|slot_we) assert(slot_waddr == {wa[7:4], wa[1:0]});
        if (|lane_hwe) assert(lane_hsel == wa[2:0]);
        for (z_i = 0; z_i < 9; z_i = z_i + 1) begin
            assert(port_we[z_i] == (wr && wa == 16'h2000 + z_i));
            assert(clr_dropped[z_i] == (wr && wa == 16'h2040 + z_i));
        end
        for (z_i = 0; z_i < 4; z_i = z_i + 1) begin
            assert(pcfg_we[z_i] == (wr && wa >= 16'h3000 + 32*z_i && wa <= 16'h301f + 32*z_i && run == 0));
            assert(clr_overrun[z_i] == (wr && wa == 16'h0010 + z_i && wd[0]));
            assert(clr_late[z_i] == (wr && wa == 16'h0010 + z_i && wd[1]));
        end
        if (|pcfg_we) assert(pcfg_waddr == wa[4:0]);
        assert(own_we == (wr && wa >= 16'h30c0 && wa <= 16'h30cf));
        if (own_we) assert(own_waddr == wa[3:0]);
        if (ra >= 16'h30c0 && ra <= 16'h30cf) assert(own_raddr == ra[3:0]);
        assert(hin_load_req == (wr && wa >= 16'h6000 && wa <= 16'h6003));
        if (hin_load_req) assert(hin_tok == {wa[1:0], wd});
        assert(wdata == wd);
        if (mem_en) assert(host_slot);
    end
    // the registers of this block, one clock later
    reg        z_was = 0;
    reg [15:0] z_wa, z_wd;
    reg        z_wr, z_live, z_irq;
    reg [1:0]  z_run;
    reg [10:0] z_irq_en, z_status;
    always @(posedge clk) begin
        z_was <= rst_n && z_started;
        {z_wr, z_wa, z_wd, z_run, z_live, z_irq_en, z_irq} <= {wr, wa, wd, run, live, irq_en, irq};
        z_status <= irq_st;
    end
    always @* if (z_was) begin
        assert(run == (z_wr && z_wa == 0 ? z_wd[1:0] : z_run));
        assert(step == (z_wr && z_wa == 1 ? z_wd[1:0] & ~z_run : 2'd0));
        // H1a, H2a: a RUN or STEP makes the pin units live, RUN with [15] and no lane bit ends that
        assert(live == ((z_live && !(z_wr && z_wa == 0 && z_wd[15])) || (z_wr && z_wa == 0 && z_wd[1:0] != 0) || (z_wr && z_wa == 1 && (z_wd[1:0] & ~z_run) != 0)));
        assert(irq_en == (z_wr && z_wa == 3 ? z_wd[10:0] : z_irq_en));
        assert(irq == ((z_status & z_irq_en) != 0));
        if (z_wr && z_wa >= 16'h8000 && z_wa <= 16'h81ff && z_run == 0)
            assert(hp_v && hp_we && hp_addr == z_wa[8:0] && hp_wd == z_wd);
    end

    // The memory, 0x8000-0x81ff (R1, D-193). One access waits for the turn of the host. A write needs all lanes halted, both when
    // it comes and at its turn, or it is dropped. The word that was read is there one clock after the turn.
    reg         z_wait, z_store, z_reading;
    reg  [8:0]  z_at;
    reg  [15:0] z_value, z_got;
    wire        z_mem_wr = wr && wa >= 16'h8000 && wa <= 16'h81ff && run == 0;
    wire        z_mem_rd = rd_req && ra >= 16'h8000 && ra <= 16'h81ff;
    always @* assume (!(wr && rd_req));                     // a transfer writes or reads, see host_spi_reference.vh
    wire        z_turn = host_slot && z_wait && (!z_store || run == 0);
    always @(posedge clk)
        if (!rst_n) begin z_wait <= 0; z_reading <= 0; z_got <= 0; end
        else begin
            z_reading <= z_turn && !z_store;
            if (z_reading) z_got <= mem_rdata;
            if (z_mem_wr || z_mem_rd) begin z_wait <= 1; z_store <= z_mem_wr; z_at <= z_mem_wr ? wa[8:0] : ra[8:0]; z_value <= wd; end
            else if (z_turn || (z_store && run != 0)) z_wait <= 0;
        end
    // HOST_OUT, 0x6005. The read takes the token when its last bit is out, if there was a token when the word was loaded. If the
    // word before it in the same transfer was HOST_STATUS, that one must have shown a token too (BUGS #48).
    reg         z_there, z_takes, z_after, z_showed;
    always @(posedge clk) begin
        z_there <= rst_n && hout_avail;                     // the word was loaded one clock before rd_ack
        if (!rst_n || csn) begin z_takes <= 0; z_after <= 0; z_showed <= 0; end
        else if (rd_ack) begin
            z_takes <= ra == 16'h6005 && z_there && (z_showed || !z_after);
            z_after <= ra == 16'h6004; z_showed <= z_there;
        end
    end
    always @* if (z_was && rst_n) begin
        assert (mem_en == z_turn);
        if (mem_en) assert (mem_we == z_store && mem_addr == z_at);
        if (mem_en && mem_we) assert (mem_wdata == z_value);
        assert (h_rq == z_got);
        assert (hout_take == (rd_done && z_takes));
        // to connect the two for the induction
        assert (hp_v == z_wait && h_await == z_reading && out_pend == z_takes && st_seen == z_after && hout_avail_q == z_there);
        if (z_wait) assert (hp_we == z_store && hp_addr == z_at && hp_wd == z_value);
        if (z_after) assert (st_av == z_showed);
    end
