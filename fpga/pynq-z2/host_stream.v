// Hardware host for HOST_IN and HOST_OUT, with FIFOs the ARM reads over AXI-Lite. It uses the chip's real
// host SPI port, so Linux pauses no longer lose tokens. Software enables it after loading firmware with the
// HOST_OUT interrupt on. It reads status + data only while IRQ is high (see docs/BUGS.md, HOST_OUT poll).
//   0x0 CTRL    W [0] enable, [1] clear both FIFOs (only while idle)
//   0x4 STATUS  R [0] active, [1] TX full, [2] TX empty and nothing in flight, [31:16] RX count
//   0x8 TX      W {tag[17:16], data[15:0]}; ignored when full. R how many words wait
//   0xC RX      R {valid[31], tag[17:16], data[15:0]}; the read takes the entry
// SCK is clk/8, the chip's limit. A receive takes about 10.8 us at 50 MHz, and a receive plus a push about 17.7 us.
// With clk/10, three protocols at once could fill HOST_OUT, and the chip then lost an SPI byte.
`default_nettype none
module host_stream #(
    parameter RX_BITS = 12,
    parameter TX_BITS = 10
) (
    input  wire        s_axi_aclk,
    input  wire        s_axi_aresetn,
    input  wire [15:0] s_axi_awaddr,
    input  wire [2:0]  s_axi_awprot,
    input  wire        s_axi_awvalid,
    output wire        s_axi_awready,
    input  wire [31:0] s_axi_wdata,
    input  wire [3:0]  s_axi_wstrb,
    input  wire        s_axi_wvalid,
    output wire        s_axi_wready,
    output wire [1:0]  s_axi_bresp,
    output reg         s_axi_bvalid,
    input  wire        s_axi_bready,
    input  wire [15:0] s_axi_araddr,
    input  wire [2:0]  s_axi_arprot,
    input  wire        s_axi_arvalid,
    output wire        s_axi_arready,
    output reg  [31:0] s_axi_rdata,
    output wire [1:0]  s_axi_rresp,
    output reg         s_axi_rvalid,
    input  wire        s_axi_rready,
    output reg         active,
    output reg         cs_n,
    output reg         sck,
    output wire        mosi,
    input  wire        miso,
    input  wire        irq
);
    localparam HALF = 4, CS_GAP = 20;
    localparam IDLE = 2'd0, SHIFT = 2'd1, GAP = 2'd2;
    localparam RECEIVE = 2'd0, STATUS = 2'd1, PUSH = 2'd2;
    wire clk = s_axi_aclk, rst_n = s_axi_aresetn;

    // ---------------------------------------------------------------- FIFOs
    reg [17:0] rx_mem [0:(1<<RX_BITS)-1], tx_mem [0:(1<<TX_BITS)-1];
    reg [17:0] rx_q, tx_q;
    reg [RX_BITS:0] rx_wr, rx_rd;
    reg [TX_BITS:0] tx_wr, tx_rd;
    wire [RX_BITS:0] rx_count = rx_wr - rx_rd;
    wire [TX_BITS:0] tx_count = tx_wr - tx_rd;
    wire rx_full = rx_count[RX_BITS], tx_full = tx_count[TX_BITS], tx_empty = (tx_count == 0);
    reg enable, rx_push, tx_pop, tx_ready;          // tx_ready: tx_q holds the oldest word
    reg [17:0] rx_in;

    // ---------------------------------------------------------------- AXI-Lite
    wire write = s_axi_awvalid && s_axi_wvalid && !s_axi_bvalid;
    assign s_axi_awready = write;
    assign s_axi_wready = write;
    assign s_axi_bresp = 2'b00;
    assign s_axi_rresp = 2'b00;
    reg [1:0] read_step, read_addr;
    reg read_valid;
    assign s_axi_arready = (read_step == 0) && !s_axi_rvalid;
    wire clear = write && s_axi_awaddr[3:2] == 2'd0 && s_axi_wdata[1] && !active;
    wire tx_push = write && s_axi_awaddr[3:2] == 2'd2 && !tx_full;
    wire rx_pop = (read_step == 2) && read_addr == 2'd3 && read_valid;
    reg [1:0] state, kind;

    always @(posedge clk) begin
        if (rx_push) rx_mem[rx_wr[RX_BITS-1:0]] <= rx_in;
        rx_q <= rx_mem[rx_rd[RX_BITS-1:0]];
        if (tx_push) tx_mem[tx_wr[TX_BITS-1:0]] <= s_axi_wdata[17:0];
        tx_q <= tx_mem[tx_rd[TX_BITS-1:0]];
        tx_ready <= !tx_empty;                      // tx_q follows a write one clock late
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            s_axi_bvalid <= 1'b0; s_axi_rvalid <= 1'b0; s_axi_rdata <= 32'd0;
            enable <= 1'b0; read_step <= 2'd0; read_addr <= 2'd0; read_valid <= 1'b0;
            rx_wr <= 0; rx_rd <= 0; tx_wr <= 0; tx_rd <= 0;
        end else begin
            if (write) s_axi_bvalid <= 1'b1;
            else if (s_axi_bready) s_axi_bvalid <= 1'b0;
            if (write && s_axi_awaddr[3:2] == 2'd0) enable <= s_axi_wdata[0];

            // Occupancy is captured with the address, one clock before rx_q is refreshed from the memory.
            if (s_axi_arvalid && s_axi_arready) begin
                read_step <= 2'd1; read_addr <= s_axi_araddr[3:2]; read_valid <= (rx_count != 0);
            end else if (read_step == 1) begin
                read_step <= 2'd2;
            end else if (read_step == 2) begin
                read_step <= 2'd0;
                s_axi_rvalid <= 1'b1;
                case (read_addr)
                    2'd1: s_axi_rdata <= {{(15-RX_BITS){1'b0}}, rx_count, 13'd0,
                                          tx_empty && !(state != IDLE && kind == PUSH), tx_full, active};
                    2'd2: s_axi_rdata <= {{(31-TX_BITS){1'b0}}, tx_count};
                    2'd3: s_axi_rdata <= {read_valid, 13'd0, read_valid ? rx_q : 18'd0};
                    default: s_axi_rdata <= 32'd0;
                endcase
            end else if (s_axi_rvalid && s_axi_rready) begin
                s_axi_rvalid <= 1'b0;
            end

            if (clear) begin
                rx_wr <= 0; rx_rd <= 0; tx_wr <= 0; tx_rd <= 0;
            end else begin
                if (rx_push) rx_wr <= rx_wr + 1'b1;
                if (rx_pop) rx_rd <= rx_rd + 1'b1;
                if (tx_push) tx_wr <= tx_wr + 1'b1;
                if (tx_pop) tx_rd <= tx_rd + 1'b1;
            end
        end
    end

    // ---------------------------------------------------------------- SPI master
    reg [63:0] out;
    reg [31:0] in;
    reg [6:0]  bits;
    reg [4:0]  wait_count;
    reg irq_meta, irq_q;
    assign mosi = out[63];
    // The status word: bit 15 HOST_OUT has a token, bit 14 HOST_IN is free, [1:0] tag.
    wire [15:0] word = (kind == RECEIVE) ? in[31:16] : in[15:0];

    always @(posedge clk) begin
        irq_meta <= irq;
        irq_q <= irq_meta;
        rx_push <= 1'b0;
        tx_pop <= 1'b0;
        if (!rst_n) begin
            state <= IDLE; kind <= STATUS; active <= 1'b0; cs_n <= 1'b1; sck <= 1'b0;
            out <= 64'd0; in <= 32'd0; bits <= 7'd0; wait_count <= 5'd0; rx_in <= 18'd0;
        end else case (state)
            IDLE: begin
                active <= enable;
                if (enable && active && irq_q && !rx_full) begin
                    kind <= RECEIVE; bits <= 7'd64; out <= {8'h00, 16'h6004, 40'd0};
                    cs_n <= 1'b0; wait_count <= HALF - 1; state <= SHIFT;
                end else if (enable && active && !tx_empty) begin
                    kind <= STATUS; bits <= 7'd48; out <= {8'h00, 16'h6004, 40'd0};
                    cs_n <= 1'b0; wait_count <= HALF - 1; state <= SHIFT;
                end
            end
            SHIFT: if (wait_count != 0) begin
                wait_count <= wait_count - 5'd1;
            end else begin
                wait_count <= HALF - 1;
                sck <= !sck;
                if (!sck) begin
                    in <= {in[30:0], miso};
                end else begin
                    out <= {out[62:0], 1'b0};
                    bits <= bits - 7'd1;
                    if (bits == 7'd1) begin
                        state <= GAP; wait_count <= CS_GAP + HALF;
                        if (kind == RECEIVE && word[15]) begin
                            rx_push <= 1'b1; rx_in <= {word[1:0], in[15:0]};
                        end
                    end
                end
            end
            default: begin                                  // GAP: hold, then CS high while IRQ settles
                wait_count <= wait_count - 5'd1;
                if (wait_count == CS_GAP) cs_n <= 1'b1;
                if (wait_count == 0) begin
                    state <= IDLE;
                    if (kind != PUSH && word[14] && !tx_empty && tx_ready) begin
                        kind <= PUSH; bits <= 7'd40; tx_pop <= 1'b1;
                        out <= {8'h80, 14'h1800, tx_q[17:16], tx_q[15:0], 24'd0};
                        cs_n <= 1'b0; wait_count <= HALF - 1; state <= SHIFT;
                    end
                end
            end
        endcase
    end
    wire _unused = &{1'b0, s_axi_awprot, s_axi_arprot, s_axi_wstrb, s_axi_awaddr[15:4], s_axi_awaddr[1:0],
                     s_axi_araddr[15:4], s_axi_araddr[1:0]};
endmodule
`default_nettype wire
