// White text on a black HDMI picture, 1280 x 720 at 60 Hz, 20 columns and 5 rows of letters.
//
// The text comes over a UART (115200 baud, 8N1) from TRIPWIRE. Every byte is sent back, so that the sender can check it.
//   0x0C clears the screen and goes to the top left, 0x0A goes to the next row, 0x20-0x5F are characters.
// TRIPWIRE does not make the picture: it is far too slow for that. This circuit does.
`default_nettype none
module text_screen (
    input  wire       clk50,
    input  wire       on,               // 0: no picture, and the text is cleared
    input  wire       rx,
    output wire       tx,
    output wire       tmds_clk_p, tmds_clk_n,
    output wire [2:0] tmds_p, tmds_n    // blue, green, red
);
    // 50 MHz x 14.875 = 743.75 MHz. Pixel clock 74.375 MHz, 0.17 % above the 74.25 MHz of the standard, which allows 0.5 %.
    wire feedback, clk_bit_raw, clk_pixel_raw, clk_bit, clk_pixel, locked;
    MMCME2_BASE #(.CLKIN1_PERIOD(20.0), .CLKFBOUT_MULT_F(14.875), .CLKOUT0_DIVIDE_F(2.0), .CLKOUT1_DIVIDE(10)) u_mmcm (
        .CLKIN1(clk50), .CLKFBIN(feedback), .CLKFBOUT(feedback), .CLKOUT0(clk_bit_raw), .CLKOUT1(clk_pixel_raw),
        .LOCKED(locked), .RST(!on), .PWRDWN(1'b0),
        .CLKFBOUTB(), .CLKOUT0B(), .CLKOUT1B(), .CLKOUT2(), .CLKOUT2B(), .CLKOUT3(), .CLKOUT3B(), .CLKOUT4(),
        .CLKOUT5(), .CLKOUT6());
    BUFG u_bit (.I(clk_bit_raw), .O(clk_bit));
    BUFG u_pixel (.I(clk_pixel_raw), .O(clk_pixel));
    (* ASYNC_REG = "TRUE" *) reg [3:0] reset_sync = 4'hF;
    always @(posedge clk_pixel or negedge locked)
        if (!locked) reset_sync <= 4'hF;
        else reset_sync <= {reset_sync[2:0], 1'b0};
    wire reset = reset_sync[3];

    wire [29:0] symbols;
    text_picture u_picture (.clk50(clk50), .on(on), .rx(rx), .tx(tx),
                            .clk_pixel(clk_pixel), .reset(reset), .symbols(symbols));

    genvar lane;
    generate
        for (lane = 0; lane < 4; lane = lane + 1) begin : g_lane
            wire [9:0] symbol = lane == 3 ? 10'b0000011111 : symbols[(lane % 3) * 10 +: 10];
            wire carry1, carry2, serial;
            OSERDESE2 #(.DATA_RATE_OQ("DDR"), .DATA_RATE_TQ("SDR"), .DATA_WIDTH(10), .TRISTATE_WIDTH(1),
                        .SERDES_MODE("MASTER")) u_first (
                .CLK(clk_bit), .CLKDIV(clk_pixel), .RST(reset), .OCE(1'b1), .TCE(1'b0),
                .D1(symbol[0]), .D2(symbol[1]), .D3(symbol[2]), .D4(symbol[3]),
                .D5(symbol[4]), .D6(symbol[5]), .D7(symbol[6]), .D8(symbol[7]),
                .SHIFTIN1(carry1), .SHIFTIN2(carry2), .OQ(serial),
                .T1(1'b0), .T2(1'b0), .T3(1'b0), .T4(1'b0), .TBYTEIN(1'b0),
                .OFB(), .TQ(), .TFB(), .TBYTEOUT(), .SHIFTOUT1(), .SHIFTOUT2());
            OSERDESE2 #(.DATA_RATE_OQ("DDR"), .DATA_RATE_TQ("SDR"), .DATA_WIDTH(10), .TRISTATE_WIDTH(1),
                        .SERDES_MODE("SLAVE")) u_last (
                .CLK(clk_bit), .CLKDIV(clk_pixel), .RST(reset), .OCE(1'b1), .TCE(1'b0),
                .D1(1'b0), .D2(1'b0), .D3(symbol[8]), .D4(symbol[9]),
                .D5(1'b0), .D6(1'b0), .D7(1'b0), .D8(1'b0),
                .SHIFTIN1(1'b0), .SHIFTIN2(1'b0), .SHIFTOUT1(carry1), .SHIFTOUT2(carry2),
                .T1(1'b0), .T2(1'b0), .T3(1'b0), .T4(1'b0), .TBYTEIN(1'b0),
                .OQ(), .OFB(), .TQ(), .TFB(), .TBYTEOUT());
            if (lane == 3) begin : g_clock
                OBUFDS u_pad (.I(serial), .O(tmds_clk_p), .OB(tmds_clk_n));
            end else begin : g_data
                OBUFDS u_pad (.I(serial), .O(tmds_p[lane]), .OB(tmds_n[lane]));
            end
        end
    endgenerate
endmodule

// Everything but the clocks and the pads: UART, text memory, letters, timing and TMDS symbols.
module text_picture (
    input  wire        clk50,
    input  wire        on,
    input  wire        rx,
    output wire        tx,
    input  wire        clk_pixel,
    input  wire        reset,
    output wire [29:0] symbols
);
    localparam BIT = 434;                                       // 50 MHz / 115200

    // ---------------------------------------------------------------- UART in
    reg [1:0] rx_sync = 2'b00;
    reg [8:0] rx_time = 0;
    reg [3:0] rx_bit = 0;                                       // 0: waiting, 1: start bit, 2-9: data, 10: stop bit
    reg [7:0] rx_byte = 0;
    reg rx_last = 1'b0, got = 1'b0;
    always @(posedge clk50) begin
        rx_sync <= {rx_sync[0], rx};
        rx_last <= rx_sync[1];
        got <= 1'b0;
        if (!on) begin
            rx_bit <= 0;
        end else if (rx_bit == 0) begin
            rx_time <= BIT / 2 - 1;
            if (rx_last && !rx_sync[1]) rx_bit <= 1;
        end else if (rx_time != 0) begin
            rx_time <= rx_time - 1;
        end else begin
            rx_time <= BIT - 1;
            rx_bit <= rx_bit + 1;
            if (rx_bit == 1 && rx_sync[1]) rx_bit <= 0;         // only a spike
            if (rx_bit >= 2 && rx_bit <= 9) rx_byte <= {rx_sync[1], rx_byte[7:1]};
            if (rx_bit == 10) begin
                rx_bit <= 0;
                got <= rx_sync[1];                              // without a stop bit it was no byte
            end
        end
    end

    // ---------------------------------------------------------------- UART out: the same byte
    reg [9:0] tx_shift = 10'h3FF;
    reg [3:0] tx_left = 0;
    reg [8:0] tx_time = 0;
    reg [7:0] held = 0;
    reg holding = 1'b0;
    assign tx = tx_shift[0];
    always @(posedge clk50) begin
        if (tx_left != 0) begin
            tx_time <= tx_time == BIT - 1 ? 0 : tx_time + 1;
            if (tx_time == BIT - 1) begin
                tx_shift <= {1'b1, tx_shift[9:1]};
                tx_left <= tx_left - 1;
            end
        end else if (holding) begin
            tx_shift <= {1'b1, held, 1'b0};
            tx_left <= 10;
            holding <= 1'b0;
        end
        if (got) begin
            held <= rx_byte;
            holding <= 1'b1;
        end
    end

    // ---------------------------------------------------------------- text memory: {row, column}
    (* ram_style = "block" *) reg [5:0] text [0:255];
    reg [7:0] place = 0;
    reg clearing = 1'b1;
    wire letter = got && rx_byte >= 8'h20 && rx_byte < 8'h60;
    wire write = clearing || (letter && place[4:0] < 20 && place[7:5] < 5);
    integer i;
    initial for (i = 0; i < 256; i = i + 1) text[i] = 0;
    always @(posedge clk50) begin
        if (write) text[place] <= clearing ? 6'd0 : rx_byte[5:0] ^ 6'h20;   // 0 is the space
        if (!on) begin
            clearing <= 1'b1;
            place <= 0;
        end else if (clearing) begin
            place <= place + 1;
            clearing <= place != 8'hFF;
        end else if (got && rx_byte == 8'h0C) begin
            clearing <= 1'b1;
            place <= 0;
        end else if (got && rx_byte == 8'h0A) begin
            place <= {place[7:5] + 3'd1, 5'd0};
        end else if (write) begin
            place <= place + 1;
        end
    end

    // ---------------------------------------------------------------- 720p60 timing (CEA-861, format 4)
    reg [10:0] x = 0;
    reg [9:0] y = 0;
    always @(posedge clk_pixel)
        if (reset) begin
            x <= 0;
            y <= 0;
        end else if (x == 1649) begin
            x <= 0;
            y <= y == 749 ? 0 : y + 1;
        end else begin
            x <= x + 1;
        end
    wire [9:0] line = y - 10'd40;                               // 5 rows of 128 lines, with 40 lines above and below
    wire visible = x < 1280 && y >= 40 && y < 680;

    // ---------------------------------------------------------------- letters: 64 of 64 x 128 pixels
    reg [5:0] letter_code, column1, column2;
    reg [6:0] line1;
    wire [63:0] dots;                                           // one clock after letter_code
    text_font u_font (.clk(clk_pixel), .address({letter_code, line1}), .dots(dots));
    reg [1:0] shown;
    reg [2:0] active, hsync, vsync;
    reg white;
    always @(posedge clk_pixel) begin
        letter_code <= text[{line[9:7], x[10:6]}];
        {column1, line1} <= {x[5:0], line[6:0]};
        column2 <= column1;
        white <= dots[~column2] && shown[1];
        shown <= {shown[0], visible};
        active <= {active[1:0], x < 1280 && y < 720};
        hsync <= {hsync[1:0], x >= 1390 && x < 1430};
        vsync <= {vsync[1:0], (y > 725 || (y == 725 && x >= 1390)) && (y < 730 || (y == 730 && x < 1390))};
    end

    text_tmds u_blue  (.clk(clk_pixel), .reset(reset), .active(active[2]), .control({vsync[2], hsync[2]}),
                       .data({8{white}}), .symbol(symbols[9:0]));
    text_tmds u_green (.clk(clk_pixel), .reset(reset), .active(active[2]), .control(2'b00),
                       .data({8{white}}), .symbol(symbols[19:10]));
    text_tmds u_red   (.clk(clk_pixel), .reset(reset), .active(active[2]), .control(2'b00),
                       .data({8{white}}), .symbol(symbols[29:20]));
endmodule

// The letters, from scripts/make_text_font.py. A module of its own, because Vivado 2024.1 crashes if this is in text_picture.
module text_font (
    input  wire        clk,
    input  wire [12:0] address,
    output reg  [63:0] dots
);
    (* rom_style = "block" *) reg [63:0] font [0:8191];
    initial $readmemh("text_font.mem", font);
    always @(posedge clk) dots <= font[address];
endmodule

// TMDS encoder (DVI 1.0, section 3.2.2): 8 bits to 10, with few changes and as many ones as zeros. Bit 0 goes first.
module text_tmds (
    input  wire       clk,
    input  wire       reset,
    input  wire       active,
    input  wire [1:0] control,
    input  wire [7:0] data,
    output reg  [9:0] symbol
);
    function [3:0] ones(input [7:0] value);
        integer k;
        begin
            ones = 0;
            for (k = 0; k < 8; k = k + 1) ones = ones + value[k];
        end
    endfunction
    wire use_xnor = ones(data) > 4 || (ones(data) == 4 && !data[0]);
    wire [8:0] q;
    assign q[0] = data[0];
    genvar n;
    generate
        for (n = 1; n < 8; n = n + 1) begin : g_chain
            assign q[n] = q[n - 1] ^ data[n] ^ use_xnor;
        end
    endgenerate
    assign q[8] = !use_xnor;

    reg [8:0] q1 = 0;
    reg active1 = 1'b0;
    reg [1:0] control1 = 0;
    reg signed [5:0] balance = 0;                               // ones minus zeros so far
    wire signed [5:0] extra = $signed({1'b0, ones(q1[7:0]), 1'b0}) - 6'sd8;
    wire invert = balance == 0 || extra == 0 ? !q1[8] : (balance > 0) == (extra > 0);
    always @(posedge clk) begin
        q1 <= q;
        active1 <= active;
        control1 <= control;
        if (!active1 || reset) begin
            balance <= 0;
            case (control1)
                2'b00: symbol <= 10'b1101010100;
                2'b01: symbol <= 10'b0010101011;
                2'b10: symbol <= 10'b0101010100;
                default: symbol <= 10'b1010101011;
            endcase
        end else begin
            symbol <= {invert, q1[8], invert ? ~q1[7:0] : q1[7:0]};
            if (balance == 0 || extra == 0)
                balance <= q1[8] ? balance + extra : balance - extra;
            else if (invert)
                balance <= balance + (q1[8] ? 6'sd2 : 6'sd0) - extra;
            else
                balance <= balance - (q1[8] ? 6'sd0 : 6'sd2) + extra;
        end
    end
endmodule
`default_nettype wire
