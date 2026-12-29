// A second receiver, written from ARCHITECTURE.md 7.2, 7.4 and rules P2, P5, P8, P13, P15, P18, P19, P37-P42, before
// looking at trw_pin_rx.v and trw_pin_io.v. scripts/formal_pin_rx_reference.py puts it into trw_pin_unit.v and proves that both give the same words, events and overrun flags in every clock.
//
// The settings may be anything that the document allows (PERIOD is at least one clock) and stay the same until a restart.
    reg z_started = 1'b0;
    always @(posedge clk) z_started <= 1'b1;
    always @* if (!z_started) assume (!rst_n);
    reg [`TRW_PC_BITS-1:0] z_cfg;
    reg z_new_cfg = 1'b1;                                   // the settings may differ from those one clock ago
    always @(posedge clk) begin z_cfg <= cfg; z_new_cfg <= restart || !rst_n; end
    always @* begin
        assume (period >= 24'd256);
        if (z_started && !z_new_cfg && !restart) assume (z_cfg == cfg);
        assume (bitsync_active == (FULL != 0 && txmode == 3'd4 && rxmode == 2'd3));     // a copy kept with the settings
    end
    wire z_on = z_started;                                  // in bit-sync mode: only the events (P8)

    // The pins (P42, P15). Pad codes from 24 on mean "not attached".
    function z_pad(input [4:0] code, input none); z_pad = code < 5'd24 ? pads[code] : none; endfunction
    wire z_a   = pin_s < 5'd24 ? z_pad(pin_s, idle) : z_pad(pin_a, idle);
    wire z_b   = z_pad(pin_b, 1'b0);
    wire z_c   = z_pad(pin_c, c_active);
    wire z_sel = z_c == c_active;
    reg  z_a_before, z_b_before, z_c_before;                // one clock earlier
    always @(posedge clk) begin z_a_before <= z_a; z_b_before <= z_b; z_c_before <= z_c; end

    // Time for events: ticks of PRESC clocks since the restart (P8). presc holds PRESC - 1.
    reg [14:0] z_ticks;
    reg [8:0]  z_clocks;                                    // of the running tick
    wire       z_tick = z_clocks == {1'b0, presc};
    always @(posedge clk)
        if (!rst_n || restart) begin z_ticks <= 0; z_clocks <= 0; end
        else begin
            z_clocks <= z_tick ? 9'd0 : z_clocks + 9'd1;
            z_ticks  <= z_ticks + {14'd0, z_tick};
        end

    // Events: the new level of pin A or C, on the chosen edges, while pin B is at a level in this clock and the last.
    wire z_new    = ev_pin ? z_c : z_a;
    wire z_old    = ev_pin ? z_c_before : z_a_before;
    wire z_edge   = (z_new && !z_old && ev_edge[0]) || (!z_new && z_old && ev_edge[1]);     // 1 rise, 2 fall, 3 both
    wire z_steady = !ev_qual[1] || (z_b == ev_qual[0] && z_b_before == ev_qual[0]);          // 2: at 0. 3: at 1
    wire z_seen   = z_edge && z_steady;
    wire z_event  = live && z_seen;                         // before the first RUN nothing goes out (H1a)

    // Which clock samples a bit. Shift mode: the first level that is not IDLE is the start, at time 0. Bit i is taken in
    // the clock that contains SAMPLEOFS + i * PERIOD. z_left is the time to the next bit, from the start of this clock.
    localparam Z_IDLE = 2'd0, Z_START = 2'd1, Z_BITS = 2'd2, Z_DONE = 2'd3;     // wait for IDLE, for the start, take bits
    reg  [1:0]  z_wait;
    reg  [24:0] z_left;
    wire        z_shift  = rxmode == 2'd1, z_linked = rxmode == 2'd2;
    wire        z_begin  = z_shift && z_sel && z_wait == Z_START && z_a != idle;
    wire [24:0] z_now    = z_begin ? {1'b0, sampleofs} : z_left;
    wire        z_timed  = z_shift && z_sel && (z_begin || z_wait == Z_BITS) && z_now < 25'd256;
    wire        z_link   = z_linked && z_sel && (rx_edge ? !z_b && z_b_before : z_b && !z_b_before);
    wire        z_main   = z_timed || z_link;
    wire        z_extra  = smp && z_sel;                      // the SAMPLE command
    wire        z_bit    = z_main || z_extra;               // one bit a clock, the mode's own bit first (P38)

    // Framing (P13, P41)
    reg  [15:0] z_word;                                     // the bits so far, the first one in bit 0
    reg  [4:0]  z_count;
    reg         z_second, z_own, z_set;                     // second length next, an own bit is in it, SETN rx is in force
    reg  [4:0]  z_set_n;
    function [4:0] z_length(input [4:0] n); z_length = (n == 0 || n > 16) ? 5'd16 : n; endfunction
    wire [4:0]  z_first  = rx_nbits == 0 ? {1'b0, nbits} + 5'd1 : z_length(rx_nbits);
    wire [4:0]  z_size   = z_set ? z_set_n : z_second && rx_nbits2 != 0 ? z_length(rx_nbits2) : z_first;
    wire        z_clear  = z_seen && ev_reset;              // before the bit of this clock (P38)
    wire [4:0]  z_size_b = z_clear ? (z_set ? z_set_n : z_first) : z_size;
    wire [4:0]  z_have   = z_clear ? 5'd0 : z_count;
    wire [15:0] z_bits   = (z_clear ? 16'd0 : z_word) | ({15'd0, z_a} << z_have);
    wire        z_mine   = (!z_clear && z_own) || echo;     // P40
    wire        z_full   = z_bit && z_have + 5'd1 == z_size_b;
    wire        z_give   = z_full && (rx_echo || !z_mine) && live;
    reg  [15:0] z_turned;
    integer     z_i;
    always @* begin                                         // MSB first: the last bit in bit 0
        z_turned = 16'd0;
        for (z_i = 0; z_i < 16; z_i = z_i + 1)
            if (z_i < z_size_b) z_turned[z_i] = z_bits[z_size_b - 1 - z_i];
    end

    // One load a clock, the event first (P19). What cannot be loaded is lost and sets OVERRUN.
    wire        z_load = rx_free && (z_event || z_give);
    wire [1:0]  z_tag  = z_event ? `TRW_TAG_EVENT : `TRW_TAG_DATA;
    wire [15:0] z_data = z_event ? {z_new, z_ticks} : order ? z_turned : z_bits;
    wire        z_lost = (z_event && !rx_free) || (z_give && (z_event || !rx_free)) || (z_main && z_extra && live);

    always @(posedge clk)
        if (!rst_n || restart) begin
            z_wait <= Z_IDLE; z_left <= 0;
            z_word <= 0; z_count <= 0; z_second <= 0; z_own <= 0; z_set <= 0; z_set_n <= 0;
        end else begin
            if (z_bit && !z_full) begin z_word <= z_bits; z_count <= z_have + 5'd1; z_own <= z_mine; end
            else if (z_bit || z_clear) begin z_word <= 0; z_count <= 0; z_own <= 0; end
            if (z_clear) z_second <= z_full && rx_nbits2 != 0;
            else if (z_full) z_second <= !z_second && rx_nbits2 != 0;
            if (rxset) begin                                // P18, after the bit of this clock
                z_set <= 1; z_set_n <= z_length(rxset_n);
                z_word <= 0; z_count <= 0; z_second <= 0; z_own <= 0;
            end
            if (z_begin) z_wait <= Z_BITS;
            if (z_begin || z_wait == Z_BITS) z_left <= z_now - 25'd256 + (z_timed ? {1'b0, period} : 25'd0);
            if (z_wait == Z_IDLE && z_a == idle) z_wait <= Z_START;
            if (z_timed && z_full) z_wait <= autorearm ? Z_IDLE : Z_DONE;
`ifdef STRICT_P37
            if (rxset && (z_wait == Z_DONE || z_wait == Z_BITS || z_begin)) z_wait <= Z_IDLE;       // P37
`else
            if (rxset && z_wait == Z_DONE) z_wait <= Z_IDLE;    // P37, but in the middle of a word it goes on: BUGS #160
`endif
            if (!z_sel) begin                                 // P15
                z_wait <= Z_IDLE; z_word <= 0; z_count <= 0; z_second <= 0; z_own <= 0;
            end
        end

    // The flag that the host reads (4.5)
    reg z_overrun;
    always @(posedge clk) z_overrun <= rst_n && !restart && (z_lost || (z_overrun && !clr_overrun));

    // In the clock of a restart the settings may be half written, and nothing is said about it.
    always @* if (z_on && rst_n && !restart) begin
        assert (load_h == z_load);
        if (z_load) assert (tag_h == z_tag && data_h == z_data);
        assert (ovr_h == z_lost);
        if (!bitsync_active) begin                          // else the bit-sync engine loads words too, see pin_unit_reference.vh
            assert (!rx_load || rx_free);
            assert (rx_load == z_load && overrun == z_overrun);
            if (z_load) assert (rx_tag == z_tag && rx_data == z_data);
        end
    end
    wire [22:0] r_time; wire [28:0] r_frame; wire [23:0] r_rt; wire [1:0] r_sst;        // from u_rx, in the test copy
    wire [14:0] r_tick = r_time[14:0];  wire [7:0] r_pr = r_time[22:15];
    wire [15:0] r_fw = r_frame[15:0];   wire [4:0] r_fc = r_frame[20:16], r_fo_n = r_frame[25:21];
    wire        r_fph = r_frame[26], r_ftaint = r_frame[27], r_fo_v = r_frame[28];
    // How the two keep the same things. This connects their states for the induction.
    integer z_k;
    always @* if (z_started && rst_n) begin
        assert (a_prev == z_a_before && b_prev == z_b_before && c_prev == z_c_before);
    end
    always @* if (z_started && z_new_cfg)
        assert ({r_time, r_frame, r_sst, z_clocks, z_ticks, z_word, z_count, z_second, z_own, z_set, z_wait} == 0);
    always @* if (z_on && rst_n && !restart) begin
        assert (r_tick == z_ticks && r_pr == z_clocks && z_clocks <= presc);
        if (z_shift) assert (r_sst == z_wait);
        if (z_shift && z_wait == Z_BITS) assert (r_rt == z_left);
        assert (r_fc == z_count && r_ftaint == z_own && r_fo_v == z_set);
        if (z_set) assert (r_fo_n == z_set_n && z_set_n >= 1 && z_set_n <= 16);
        else assert (r_fph == z_second);
        if (rx_nbits2 == 0) assert (!z_second && !r_fph);
        assert (z_count < z_size);
        for (z_k = 0; z_k < 16; z_k = z_k + 1)
            if (z_k < z_count) assert (r_fw[z_k] == (order ? z_word[z_count - 1 - z_k] : z_word[z_k]));
            else assert (!r_fw[z_k] && !z_word[z_k]);
    end
