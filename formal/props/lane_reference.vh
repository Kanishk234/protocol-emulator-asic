
    // ======== a second lane, written from ISA.md and ARCHITECTURE.md (section 14) only ========
    // It runs next to the real one with the same inputs. The two must agree after every clock. The slots, the constants,
    // the memory data, the input tokens and all host writes are free in every clock. Bit positions are the numbers in the
    // tables of ISA.md. A rule's name is next to the line that implements it.
    reg [15:0] z_r0, z_r1, z_r2, z_r3;
    reg [3:0]  z_state;
    reg [2:0]  z_f, z_pend;
    reg        z_rb, z_rz;
    reg [1:0]  z_reserved, z_valid, z_seq;
    reg [17:0] z_o0, z_o1;
    reg [8:0]  z_pc;
    // Where the one step of a routine is. At most one of these is set.
    reg        z_ask;       reg [1:0] z_ask_what;  reg [8:0] z_ask_addr;  reg [15:0] z_ask_data;     // waits for the memory
    reg [1:0]  z_come;                                               // the memory answers now: 1 step, 2 address, 3 LD data
    reg        z_wait;      reg z_wait_ld;         reg [15:0] z_wait_word;                           // waits for EXEC
    reg        z_ex_step;   reg z_ex_ld;           reg [15:0] z_ex_word, z_ex_time;                  // in EXEC
    reg [1:0]  z_ld_rd;
    // The slot in EXEC, as the host wrote it, and what was latched with it (L3).
    reg        z_ex;        reg [52:0] z_ex_slot;  reg [17:0] z_ex_head;

    function [15:0] z_reg(input [1:0] i);
        z_reg = i == 0 ? z_r0 : i == 1 ? z_r1 : i == 2 ? z_r2 : z_r3;
    endfunction
    function [15:0] z_k(input [1:0] i);
        z_k = i == 0 ? k[15:0] : i == 1 ? k[31:16] : i == 2 ? k[47:32] : k[63:48];
    endfunction
    // ISA section 3: {R, d}
    function [16:0] z_table(input [3:0] op, input [15:0] a, input [15:0] b, input [7:0] f8);
        reg [15:0] d;
        reg        special, result;
        integer    n;
        begin
            d = a;
            special = 0;
            result = 0;
            case (op)
                1: d = a + b;
                2: d = a - b;
                3: d = a & b;
                4: d = a | b;
                5: d = a ^ b;
                6: d = a << b[3:0];
                7: d = a >> b[3:0];
                8: d = (a << f8[3:0]) | z_reg(f8[5:4]);
                9: for (n = 0; n < 16; n = n + 1)
                       d[n] = n <= f8[7:4] && n + f8[3:0] < 16 && ((a >> f8[3:0]) >> n) & 1'b1;
                10: begin
                    special = 1;
                    result = f8[4] ? (a & z_k(f8[1:0])) == z_k(f8[3:2]) : (a & z_reg(f8[1:0])) == z_reg(f8[3:2]);
                end
                11: begin special = 1; result = a < b; end
                12: begin
                    special = 1;
                    for (n = 0; n < 16; n = n + 1) result = result ^ a[n];
                end
                13: d = {f8[7:4], a[11:0]};
                15: d = b;
                default: ;
            endcase
            z_table = {special ? result : d == 16'd0, d};
        end
    endfunction

    // ---- EVAL (ISA 4.2, 4.3)
    wire [1:0] z_free = ~z_reserved & (~z_valid | out_all_taken);                                    // L7, F3
    wire       z_have = z_wait || z_come == 1 || z_come == 3;                                        // R1
    wire       z_have_ld = z_wait ? z_wait_ld : z_come == 3;
    wire [15:0] z_have_word = z_wait ? z_wait_word : mem_rdata;
    wire       z_have_out = !z_have_ld && z_have_word[15:12] == 4'b1110;
    wire       z_candidate = (run || step) && z_have && !(z_have_out && !z_free[z_have_word[11]]);   // R5
    wire [3:0] z_flags = {z_rb, z_f}, z_pending = {1'b0, z_pend};
    reg        z_fire;
    reg [52:0] z_pick, z_s;
    reg [17:0] z_head;
    reg        z_ready;
    integer    z_i, z_pass;
    always @* begin
        z_fire = 0;
        z_pick = 0;
        z_s = 0;
        z_head = 0;
        z_ready = 0;
        for (z_i = 11; z_i >= 0; z_i = z_i - 1) begin                                                // the lowest one wins
            z_s = slots[z_i*53 +: 53];
            z_head = z_s[27] ? in_head[35:18] : in_head[17:0];
            z_ready = z_s[0];
            if (z_s[2] && z_state != z_s[6:3]) z_ready = 0;
            for (z_pass = 0; z_pass < 4; z_pass = z_pass + 1)
                if (z_s[7 + z_pass]) begin
                    if (z_flags[z_pass] != z_s[11 + z_pass]) z_ready = 0;
                    if (z_pending[z_pass]) z_ready = 0;                                  // pending rule
                end
            if (z_s[29:27] == 4 || z_s[29:27] == 5) begin
                if (!in_avail[z_s[27]]) z_ready = 0;
                if (z_s[15] && z_head[17:16] != z_s[17:16]) z_ready = 0;
                if (z_s[18] && (z_s[52] ? z_head[0] : z_head[15]) != z_s[19]) z_ready = 0;
            end
            if (z_s[23:20] == 14) begin
                if (z_rb) z_ready = 0;
            end else if ((z_s[26:24] == 4 || z_s[26:24] == 5) && !z_free[z_s[24]]) z_ready = 0;
            if (z_ready && (z_s[1] || !z_candidate)) begin
                z_fire = run || step;
                z_pick = z_s;
            end
        end
    end
    wire z_step = z_candidate && !z_fire;                          // then only non-urgent slots are ready, and they wait
    wire z_pick_in = z_pick[29:27] == 4 || z_pick[29:27] == 5;

    // ---- the memory, in this lane's turn (R2, R3)
    wire z_turn = my_slot && (run || step);
    wire z_ask_now = z_turn && z_ask;
    wire z_fetch = z_turn && !z_ask && z_rb && !z_have && !z_ex_step;

    // ---- EXEC
    reg         z_we, z_out, z_out_port, z_res;
    reg  [1:0]  z_wr;
    reg  [15:0] z_wd;
    reg  [17:0] z_out_tok;
    reg  [15:0] z_a, z_b, z_d;
    reg  [7:0]  z_fo;
    reg  [16:0] z_t;
    always @* begin
        z_we = 0; z_wr = 0; z_wd = 0; z_out = 0; z_out_port = 0; z_out_tok = 0; z_res = 0;
        z_a = 0; z_b = 0; z_d = 0; z_fo = 0; z_t = 0;
        if (z_ex && z_ex_slot[23:20] != 14) begin                                                    // L10
            z_a = z_ex_slot[29:27] < 4 ? z_reg(z_ex_slot[28:27]) : z_ex_slot[29:27] == 6 ? 16'd0 : z_ex_head[15:0];
            z_fo = z_ex_slot[40:33];
            z_b = z_ex_slot[32:31] == 0 ? z_reg(z_fo[1:0]) : z_ex_slot[32:31] == 2 ? z_k(z_fo[1:0]) : {8'd0, z_fo};  // L8, L12
            z_t = z_table(z_ex_slot[23:20], z_a, z_b, z_fo);
            z_res = z_t[16]; z_d = z_t[15:0];
            z_we = z_ex_slot[26:24] < 4;
            z_wr = z_ex_slot[25:24];
            z_wd = z_d;
            z_out = z_ex_slot[26:24] == 4 || z_ex_slot[26:24] == 5;
            z_out_port = z_ex_slot[24];
            z_out_tok[15:0] = z_d;
            z_out_tok[17:16] = z_ex_slot[23:20] == 13 ? 2'd1
                             : z_ex_slot[51] && (z_ex_slot[29:27] == 4 || z_ex_slot[29:27] == 5) ? z_ex_head[17:16]
                             : z_ex_slot[50:49];                                                     // L8
        end else if (z_ex_step && z_ex_ld) begin
            z_we = 1; z_wr = z_ld_rd; z_wd = z_ex_word;
        end else if (z_ex_step && !z_ex_word[15]) begin
            z_a = z_reg(z_ex_word[8:7]);
            z_b = z_ex_word[6] ? {10'd0, z_ex_word[5:0]} : z_reg(z_ex_word[1:0]);
            z_fo = z_b[7:0];
            z_t = z_table(z_ex_word[14:11], z_a, z_b, z_fo);
            z_res = z_t[16]; z_d = z_t[15:0];
            z_we = z_ex_word[14:11] != 14;                                                           // L12
            z_wr = z_ex_word[10:9]; z_wd = z_d;
        end else if (z_ex_step) begin
            z_wr = z_ex_word[11:10];
            z_a = z_reg(z_ex_word[11:10]);
            case (z_ex_word[14:12])
                0: begin z_we = 1; z_wd = {6'd0, z_ex_word[9:0]}; end                                // LDI
                1: begin z_we = 1; z_wd = {z_ex_word[5:0], z_a[9:0]}; end                            // LDIH
                3: begin z_we = 1; z_wd = z_a - 16'd1; end                                           // DJNZ
                6: begin z_out = 1; z_out_port = z_ex_word[11]; z_out_tok = {z_ex_word[10:9], z_reg(z_ex_word[8:7])}; end
                7: begin
                    z_wr = z_ex_word[1:0];
                    z_we = z_ex_word[11:8] == 7 || z_ex_word[11:8] == 8;                             // GETT, GETK
                    z_wd = z_ex_word[11:8] == 7 ? z_ex_time : z_k(z_ex_word[3:2]);
                end
                default: ;
            endcase
        end
    end
    wire       z_ctl = z_ex_step && !z_ex_ld && z_ex_word[15];
    wire       z_sys = z_ctl && z_ex_word[14:12] == 7;
    wire       z_jump = z_ctl && ((z_ex_word[14:12] == 2 && (z_ex_word[11:9] == 0 || (z_ex_word[11:9] == 1 && z_rz)
                                                             || (z_ex_word[11:9] == 2 && !z_rz)))
                               || (z_ex_word[14:12] == 3 && z_wd != 0));
    wire       z_mem = z_ctl && (z_ex_word[14:12] == 4 || z_ex_word[14:12] == 5);

    always @(posedge clk) begin
        if (!rst_n) begin                                                                            // H1
            {z_r0, z_r1, z_r2, z_r3, z_state, z_rb, z_rz, z_o0, z_o1} <= 0;
            z_f <= 0; z_pend <= 0; z_reserved <= 0; z_valid <= 0; z_seq <= 0;
            {z_pc, z_ask, z_come, z_wait, z_ex, z_ex_step, z_ex_ld} <= 0;
        end else begin
            // EXEC writes (L5)
            if (z_we) case (z_wr)
                0: z_r0 <= z_wd;
                1: z_r1 <= z_wd;
                2: z_r2 <= z_wd;
                3: z_r3 <= z_wd;
            endcase
            if (z_out) begin
                if (z_out_port) z_o1 <= z_out_tok; else z_o0 <= z_out_tok;
                z_valid[z_out_port] <= 1;
                z_seq[z_out_port] <= !z_seq[z_out_port];
                z_reserved[z_out_port] <= 0;
            end
            if (z_ex && z_ex_slot[23:20] != 14 && z_ex_slot[46] && z_ex_slot[48:47] != 3) begin
                z_f[z_ex_slot[48:47]] <= z_res;
                z_pend[z_ex_slot[48:47]] <= 0;
            end
            if (z_ex_step && !z_ex_ld && !z_ex_word[15] && z_ex_word[14:11] != 14) z_rz <= z_res;    // R6
            if (z_jump) z_pc <= z_pc + z_ex_word[8:0];                                               // modulo 512
            if (z_mem) begin
                z_ask <= 1;
                z_ask_what <= z_ex_word[12] ? 2'd2 : 2'd1;
                z_ask_addr <= z_reg(z_ex_word[9:8]) + z_ex_word[7:0];
                z_ask_data <= z_a;
                if (!z_ex_word[12]) z_ld_rd <= z_ex_word[11:10];
            end
            if (z_sys) case (z_ex_word[11:8])
                1: z_rb <= 0;
                2: z_state <= z_ex_word[3:0];
                3: if (z_ex_word[1:0] != 3) z_f[z_ex_word[1:0]] <= 1;
                4: if (z_ex_word[1:0] != 3) z_f[z_ex_word[1:0]] <= 0;
                5: z_rz <= z_ex_word[1:0] == 3 ? z_rb : z_f[z_ex_word[1:0]];
                6: if (z_ex_word[1:0] != 3) z_f[z_ex_word[1:0]] <= z_rz;
                default: ;
            endcase
            // the memory
            z_come <= z_fetch ? 2'd1 : !z_ask_now ? 2'd0 : z_ask_what == 0 ? 2'd2 : z_ask_what == 1 ? 2'd3 : 2'd0;
            if (z_ask_now) z_ask <= 0;
            if (z_fetch) z_pc <= z_pc + 1;
            if (z_come == 2) z_pc <= mem_rdata[8:0];
            z_wait <= z_have && !z_step;
            if (!z_wait) begin z_wait_ld <= z_have_ld; z_wait_word <= mem_rdata; end
            // EVAL (L4, L6, L9, R4)
            z_ex <= z_fire;
            z_ex_step <= z_step;
            z_ex_ld <= z_step && z_have_ld;
            if (z_step) begin z_ex_word <= z_have_word; z_ex_time <= time_now; end
            if (z_step && z_have_out) z_reserved[z_have_word[11]] <= 1;
            if (z_fire) begin
                z_ex_slot <= z_pick;
                z_ex_head <= z_pick[29:27] == 7 ? {2'd0, time_now} : z_pick[27] ? in_head[35:18] : in_head[17:0];
                if (z_pick[41]) z_state <= z_pick[45:42];
                if (z_pick[23:20] == 14) begin
                    z_rb <= 1; z_ask <= 1; z_ask_what <= 0; z_ask_addr <= z_pick[37:33];
                end else begin
                    if (z_pick[26:24] == 4 || z_pick[26:24] == 5) z_reserved[z_pick[24]] <= 1;
                    if (z_pick[46] && z_pick[48:47] != 3) z_pend[z_pick[48:47]] <= 1;
                end
            end
            // the host, only while halted (E2)
            if (host_we && !run) case (host_sel)
                0: z_r0 <= host_wdata;
                1: z_r1 <= host_wdata;
                2: z_r2 <= host_wdata;
                3: z_r3 <= host_wdata;
                5: begin                                    // H2a: everything as after a reset, but O0 and O1 stay
                    {z_r0, z_r1, z_r2, z_r3, z_state, z_rb, z_rz} <= 0;
                    z_f <= 0; z_pend <= 0; z_reserved <= 0;
                    {z_pc, z_ask, z_come, z_wait, z_ex, z_ex_step, z_ex_ld} <= 0;
                end
                default: z_state <= host_wdata[3:0];
            endcase
        end
    end

    // ---- the comparison
    reg z_started = 0;
    always @(posedge clk) z_started <= 1;
    always @* if (!z_started) assume(!rst_n);
    // The clock of the chip gives the turns (R1): every fourth clock belongs to this lane.
    (* anyconst *) reg z_lane;
    reg [15:0] z_time;
    always @(posedge clk) z_time <= !rst_n ? 16'd0 : z_time + 16'd1;
    always @* if (z_started) begin
        assume(time_now == z_time);
        assume(my_slot == (z_time[1:0] == {1'b0, z_lane}));
    end
`ifdef LANE_SEARCH
    // For the planted mistakes only: two rules are enough to reach any instruction. Only clock LANE_SEARCH is
    // compared, so that the solver looks for one example and does not have to prove each clock before it.
    reg [4:0] z_age = 0;
    reg       z_ok;
    always @(posedge clk) z_age <= z_age + (z_age != 31);
    always @* begin
        assume(slots[635:106] == 0 && run && !host_we && !z_lane);
        assume(rst_n == z_started);
        if (z_age == 11) assume(`LANE_STEP);                // what is in EXEC in the clock before
        assert(z_age != `LANE_SEARCH || z_ok);
    end
`endif
    wire z_loading = (z_ask && z_ask_what == 1) || z_come == 3 || (z_wait && z_wait_ld) || (z_ex_step && z_ex_ld);
    always @* if (z_started) begin : comparison
        // what a program or the outside can see
        assert(regs == {z_r3, z_r2, z_r1, z_r0});
        assert(state == z_state);
        assert(f == z_f && rb == z_rb && pend == z_pend && rz == z_rz && resv == z_reserved);
        assert(out_valid == z_valid && out_seq == z_seq && out_tok == {z_o1, z_o0});
        assert(rpc == z_pc);
        // the same, as the host reads it (section 9)
        assert(dbg_regs == {z_r3, z_r2, z_r1, z_r0} && dbg_state == z_state && dbg_flags == {z_rb, z_f} && dbg_pend == z_pend && dbg_rpc == z_pc && dbg_rz == z_rz);
        assert(dbg_rir_valid == z_wait);
        if (z_wait) assert(dbg_rir == z_wait_word);
        if (rst_n) begin
            assert(in_take == (z_fire && z_pick[30] && z_pick_in ? (z_pick[27] ? 2'b10 : 2'b01) : 2'b00));
            assert(out_load == (z_out ? (z_out_port ? 2'b10 : 2'b01) : 2'b00));
            assert(mem_en == (z_ask_now || z_fetch) && mem_we == (z_ask_now && z_ask_what == 2));
            if (mem_en) assert(mem_addr == (z_ask_now ? z_ask_addr : z_pc));
            if (mem_we) assert(mem_wdata == z_ask_data);
        end
        // what is on its way
        assert(ex_slot == z_ex && ex_rt == z_ex_step && ex_ld == z_ex_ld);
        if (z_ex) begin
            assert({ex_ot, ex_df, ex_dfe, ex_imm, ex_bsel, ex_asrc, ex_dst, ex_op}
                   == {z_ex_slot[50:46], z_ex_slot[40:31], z_ex_slot[29:20]});
            assert(ex_kt == z_ex_slot[51] && a_lat == z_ex_head[15:0]);
            if (z_ex_slot[29:28] == 2'b10) assert(a_tag == z_ex_head[17:16]);
        end
        if (z_ex_step) assert(a_lat == z_ex_word && (z_ex_ld || t_lat == z_ex_time));
        assert(acc_v == z_ask && ret == z_come && rir_v == z_wait);
        if (z_ask) assert(acc_kind == z_ask_what && acc_addr == z_ask_addr && (z_ask_what != 2 || acc_wd == z_ask_data));
        if (z_wait) assert(rir_ld == z_wait_ld && rir == z_wait_word);
        if (z_loading) assert(ld_rd == z_ld_rd);
        // a routine is in one place at a time
        assert(z_ask + (z_come != 0) + z_wait + z_ex_step <= 1);
        assert(!(z_ask || z_come != 0 || z_wait || z_ex_step) || z_rb);
        assert(!(z_ex && z_ex_step) && !(z_ex_ld && !z_ex_step) && !(z_ask && z_ask_what == 3));
    end
