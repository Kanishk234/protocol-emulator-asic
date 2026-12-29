// Stand-ins for scripts/formal_proof_conditions.py. The host's SPI, the lanes, the memory macro and the pin units do anything
// that they could do towards the rest of the chip. What the proofs of the lanes and pin units take for granted is checked here and
// in proof_conditions.vh, on the real settings store, slot store and channels.
`default_nettype none
`include "trw_defs.vh"

module z_top(input wire none);                              // a real clock with two halves: the chip has latches
    (* gclk *) reg z_gclk;
    reg clk = 1'b0;
    always @(posedge z_gclk) clk <= !clk;
    (* anyseq *) reg [16:0] z_any;
    reg [16:0] z_in;
    always @(posedge clk) z_in <= z_any;                    // everything from outside changes only at a clock edge
    tt_um_tripwire dut(.clk(clk), .rst_n(z_in[16]), .ui_in(z_in[7:0]), .uio_in(z_in[15:8]), .ena(1'b1), .uo_out(), .uio_out(), .uio_oe());
endmodule

// The host writes any words, in any order. As in trw_spi.v, two writes never come in two clocks in a row, and address and data
// stay until the next write. formal_host_link.py proves both for the real one.
module trw_spi(
    input wire clk, rst_n, csn, sck, mosi, output wire miso, output reg wr, output reg [15:0] wr_addr, wr_data,
    output wire rd_req, output wire [15:0] rd_addr, input wire [15:0] rd_data, output wire rd_ack, rd_done,
    output wire [32:0] z_bus,                               // what the host writes
    output wire [19:0] z_hears                              // its pins, and the word to read
);
    assign z_hears = {csn, sck, mosi, miso, rd_data};
    assign z_bus = {wr, wr_addr, wr_data};
    (* anyseq *) reg [52:0] z_any;
    reg [19:0] z_q;
    always @(posedge clk) begin
        z_q <= z_any[52:33];
        if (!rst_n) begin wr <= 0; wr_addr <= 0; wr_data <= 0; end
        else begin
            wr <= z_any[32] && !wr;
            if (z_any[32] && !wr) {wr_addr, wr_data} <= z_any[31:0];
        end
    end
    assign {miso, rd_req, rd_addr, rd_ack, rd_done} = z_q;
endmodule

// The memory macro, as bought. Everything else in trw_sram.v is real.
module RM_IHPSG13_1P_512x16_c2_bm_bist(
    input wire A_CLK, A_MEN, A_WEN, A_REN, A_DLY, input wire [8:0] A_ADDR, input wire [15:0] A_DIN, A_BM, output reg [15:0] A_DOUT,
    input wire A_BIST_CLK, A_BIST_EN, A_BIST_MEN, A_BIST_WEN, A_BIST_REN, input wire [8:0] A_BIST_ADDR, input wire [15:0] A_BIST_DIN, A_BIST_BM,
    output wire [30:0] z_told, output wire [15:0] z_says
);
    assign z_says = A_DOUT;
    assign z_told = {A_DLY, A_BM == 16'hffff, A_BIST_EN, A_MEN, A_WEN, A_REN, A_ADDR, A_DIN};
    (* anyseq *) reg [15:0] z_any;
    always @(posedge A_CLK) A_DOUT <= z_any;
endmodule

// The two output registers follow F3, F4 and F6, as formal_lane_reference.py proves. The rest is free.
module trw_lane #(parameter AW = 9) (
    input wire clk, rst_n, run, step, input wire [12*`TRW_SLOT_BITS-1:0] slots, input wire [63:0] k, input wire [15:0] time_now,
    input wire [1:0] in_avail, input wire [35:0] in_head, output wire [1:0] in_take,
    input wire [1:0] out_all_taken, output reg [1:0] out_valid, out_seq, output reg [35:0] out_tok, output wire [1:0] out_load,
    input wire my_slot, input wire [15:0] mem_rdata, output wire mem_en, mem_we, output wire [AW-1:0] mem_addr,
    output wire [15:0] mem_wdata, input wire host_we, input wire [2:0] host_sel, input wire [15:0] host_wdata,
    output wire [63:0] dbg_regs, output wire [3:0] dbg_state, dbg_flags, output wire [2:0] dbg_pend,
    output wire [AW-1:0] dbg_rpc, output wire dbg_rir_valid, output wire [15:0] dbg_rir, output wire dbg_rz,
    output wire [101:0] z_shows,                            // for the host to read
    output wire [794:0] z_told,                             // everything that this lane is told
    output wire [70:0] z_says                               // everything that it says to the chip
);
    assign z_says = {in_take, out_valid, out_seq, out_tok, out_load, mem_en, mem_we, mem_addr, mem_wdata};
    assign z_told = {run, step, out_all_taken, mem_rdata, host_we, host_sel, host_wdata, time_now, my_slot, slots, k, in_avail, in_head};
    (* anyseq *) reg [66:0] z_any;
    reg [66:0] z_q;
    always @(posedge clk) z_q <= z_any;
    wire [1:0] z_want;
    assign {z_want, in_take, mem_en, mem_we, mem_addr, mem_wdata} = z_q;
    assign out_load = z_want & (~out_valid | out_all_taken);
    integer i;
    always @(posedge clk)
        if (!rst_n) begin out_valid <= 0; out_seq <= 0; end
        else for (i = 0; i < 2; i = i + 1) if (out_load[i]) begin
            out_valid[i] <= 1; out_seq[i] <= !out_seq[i]; out_tok[18*i +: 18] <= z_q[31+18*i +: 18];
        end
    (* anyseq *) reg [101:0] z_debug;
    reg [101:0] z_dbg;
    always @(posedge clk) z_dbg <= z_debug;
    assign {dbg_rz, dbg_rir, dbg_rir_valid, dbg_rpc, dbg_pend, dbg_flags, dbg_state, dbg_regs} = z_dbg;
    assign z_shows = z_dbg;
endmodule

module trw_pin_unit #(parameter FULL = 0, USE_LEVEL_CACHE = 0, USE_MERGED_LEVEL = 0, USE_SAMPLE_DELTA = 0, USE_BITSYNC_ACTIVE = 0,
                      RX_EVENT_TX_FENCE = 0, FRAC = 8) (
    input wire clk, rst_n, restart, live, idle_next, input wire [`TRW_PC_BITS-1:0] cfg, input wire [24:0] sample_delta,
    input wire carrier_active, bitsync_active, bitsync_next, input wire [23:0] pads,
    input wire tx_avail, input wire [1:0] tx_tag, input wire [15:0] tx_data, output wire tx_take,
    input wire rx_free, output wire rx_load, output wire [1:0] rx_tag, output wire [15:0] rx_data,
    output wire a_out, a_oe, n_out, n_oe, late, overrun, input wire clr_late, clr_overrun,
    output wire [428:0] z_told,                             // everything that this unit is told
    output wire [31:0] z_says                               // everything that it says, and how it is built
);
    assign z_says = {FULL != 0, USE_LEVEL_CACHE != 0, USE_MERGED_LEVEL != 0, USE_SAMPLE_DELTA != 0, USE_BITSYNC_ACTIVE != 0, RX_EVENT_TX_FENCE != 0,
                     tx_take, rx_load, rx_tag, rx_data, a_out, a_oe, n_out, n_oe, late, overrun};
    assign z_told = {restart, live, idle_next, sample_delta, carrier_active, bitsync_active, bitsync_next, rx_free, clr_late, clr_overrun,
                     cfg, pads, tx_avail, tx_tag, tx_data};
    (* anyseq *) reg [25:0] z_any;
    reg [25:0] z_q;
    always @(posedge clk) z_q <= z_any;
    wire z_want;
    assign {rx_load, rx_tag, rx_data, z_want, a_out, a_oe, n_out, n_oe, late, overrun} = z_q;
    assign tx_take = z_want && tx_avail;

    // The settings change only in a clock with a restart, or after a reset. The two copies made one clock early come true.
    reg z_on = 1'b0, z_new = 1'b1, z_idle, z_bitsync, z_rst = 1'b1, z_rst2 = 1'b1;
    reg [`TRW_PC_BITS+26:0] z_before;
    wire [`TRW_PC_BITS+26:0] z_now = {cfg, sample_delta, carrier_active, bitsync_active};
    always @(posedge clk) begin
        z_rst <= rst_n; z_rst2 <= z_rst; z_on <= 1; z_new <= restart || !rst_n; z_before <= z_now; z_idle <= idle_next; z_bitsync <= bitsync_next;
        if (z_on) begin
            if (rst_n && !restart && (z_rst || !z_rst2)) assert (z_now == z_before);
            assert (cfg[7] == z_idle);                      // IDLE is bit 7 of word 0
            assert (bitsync_active == z_bitsync);
        end
    end
endmodule
