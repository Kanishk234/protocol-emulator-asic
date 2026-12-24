// Test devices for the chip to control. They run on their own clock and oversample the bus.
`default_nettype none
module peer_sync #(parameter WIDTH = 1) (
    input  wire clk,
    input  wire [WIDTH-1:0] d,
    output reg  [WIDTH-1:0] q
);
    (* ASYNC_REG = "TRUE" *) reg [WIDTH-1:0] meta;
    always @(posedge clk) begin meta <= d; q <= meta; end
endmodule

// 256-byte I2C memory at 0x50: 8-byte page wrap on writes, sequential reads, optional clock stretching.
// Writes take effect at once, so there is no busy time. Contents survive a core reset and start at 0.
module peer_i2c_memory #(parameter STRETCH = 1000) (
    input  wire clk,
    input  wire enable,
    input  wire stretch,
    input  wire scl_pin,
    input  wire sda_pin,
    output reg  scl_low,
    output reg  sda_low
);
    localparam IDLE = 3'd0, ADDRESS = 3'd1, POINTER = 3'd2, WRITE = 3'd3, READ = 3'd4;
    wire scl_s, sda_s;
    peer_sync #(2) u_sync (.clk(clk), .d({scl_pin, sda_pin}), .q({scl_s, sda_s}));
    // A level counts after four equal samples, which rejects short glitches.
    reg [2:0] scl_h, sda_h;
    reg scl, sda, scl_q, sda_q;
    reg [7:0] memory [0:255];
    reg [7:0] pointer, shift, data;
    reg [3:0] count;
    reg [2:0] state;
    reg nack;
    reg [15:0] hold;
    wire [7:0] next = pointer + 8'd1;
    integer i;
    initial begin
        for (i = 0; i < 256; i = i + 1) memory[i] = 8'd0;
        scl = 1; sda = 1; scl_q = 1; sda_q = 1; scl_h = 7; sda_h = 7;
        state = IDLE; count = 0; pointer = 0; shift = 0; data = 0; nack = 0; hold = 0; scl_low = 0; sda_low = 0;
    end
    always @(posedge clk) begin
        scl_h <= {scl_h[1:0], scl_s};
        sda_h <= {sda_h[1:0], sda_s};
        if ({scl_h, scl_s} == 4'hF) scl <= 1'b1; else if ({scl_h, scl_s} == 4'h0) scl <= 1'b0;
        if ({sda_h, sda_s} == 4'hF) sda <= 1'b1; else if ({sda_h, sda_s} == 4'h0) sda <= 1'b0;
        scl_q <= scl;
        sda_q <= sda;
        if (hold != 0) hold <= hold - 16'd1; else scl_low <= 1'b0;

        if (!enable) begin
            state <= IDLE; sda_low <= 1'b0; scl_low <= 1'b0; hold <= 16'd0;
        end else if (scl && scl_q && sda_q && !sda) begin           // START
            state <= ADDRESS; count <= 4'd0; sda_low <= 1'b0;
        end else if (scl && scl_q && !sda_q && sda) begin           // STOP
            state <= IDLE; sda_low <= 1'b0;
        end else if (state != IDLE && scl && !scl_q) begin
            count <= count + 4'd1;
            if (count < 8) shift <= {shift[6:0], sda}; else nack <= sda;
        end else if (state != IDLE && !scl && scl_q) begin
            if (count == 8) begin                                   // the ACK bit starts
                if (state == ADDRESS && shift[7:1] != 7'h50) state <= IDLE;
                else sda_low <= (state != READ);
            end else if (count == 9) begin                          // the ACK bit is over
                count <= 4'd0;
                sda_low <= 1'b0;
                if (stretch) begin scl_low <= 1'b1; hold <= STRETCH; end
                case (state)
                    ADDRESS: if (shift[0]) begin
                        state <= READ; data <= memory[pointer]; sda_low <= !memory[pointer][7];
                    end else state <= POINTER;
                    POINTER: begin pointer <= shift; state <= WRITE; end
                    WRITE: begin memory[pointer] <= shift; pointer <= {pointer[7:3], pointer[2:0] + 3'd1}; end
                    default: begin
                        pointer <= next;
                        if (nack) state <= IDLE;
                        else begin data <= memory[next]; sda_low <= !memory[next][7]; end
                    end
                endcase
            end else if (state == READ) begin
                sda_low <= !data[3'd7 - count[2:0]];
            end
        end
    end
endmodule

// SPI mode 0 device. Command 9f returns the W25Q64 JEDEC ID (ef 40 17). Any other first byte selects echo:
// each reply repeats the byte before it, and the first reply is a5.
module peer_spi_device (
    input  wire clk,
    input  wire cs_n_pin,
    input  wire sck_pin,
    input  wire mosi_pin,
    output wire miso
);
    wire cs_n, sck, mosi;
    peer_sync #(3) u_sync (.clk(clk), .d({cs_n_pin, sck_pin, mosi_pin}), .q({cs_n, sck, mosi}));
    reg sck_q = 0, identify = 0;
    reg [7:0] in = 0, out = 8'hA5, reply = 0;
    reg [2:0] count = 0;
    reg [1:0] index = 0;
    wire [7:0] byte_in = {in[6:0], mosi};
    assign miso = out[7];
    always @(posedge clk) begin
        sck_q <= sck;
        if (cs_n) begin
            count <= 3'd0; index <= 2'd0; out <= 8'hA5; identify <= 1'b0;
        end else if (sck && !sck_q) begin
            in <= byte_in;
            count <= count + 3'd1;
            if (count == 3'd7) begin
                if (index != 2'd3) index <= index + 2'd1;
                reply <= byte_in;
                if (index == 2'd0) begin
                    identify <= (byte_in == 8'h9F);
                    if (byte_in == 8'h9F) reply <= 8'hEF;
                end else if (identify) reply <= (index == 2'd1) ? 8'h40 : (index == 2'd2) ? 8'h17 : 8'hFF;
            end
        end else if (!sck && sck_q) begin
            out <= (count == 3'd0) ? reply : {out[6:0], 1'b0};
        end
    end
endmodule
`default_nettype wire
