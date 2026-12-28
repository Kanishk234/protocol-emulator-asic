// Stand-ins for scripts/formal_clear.py. `expose -evert-dff` makes a free input NAME.q of each register here, and an output NAME.d that shows
// what the block is told. The host link, the memory and the two stores have their own proofs (formal_host_link.py, formal_proof_conditions.py).
`default_nettype none
`include "trw_defs.vh"
module trw_spi(input wire clk, rst_n, csn, sck, mosi, output reg miso, output reg wr, output reg [15:0] wr_addr, wr_data,
    output reg rd_req, output reg [15:0] rd_addr, input wire [15:0] rd_data, output reg rd_ack, rd_done);
    (* keep *) reg [15:0] told;
    always @(posedge clk) begin
        told <= rd_data; miso <= !miso; wr <= !wr; wr_addr <= ~wr_addr; wr_data <= ~wr_data; rd_req <= !rd_req; rd_addr <= ~rd_addr;
        rd_ack <= !rd_ack; rd_done <= !rd_done;
    end
endmodule
module trw_sram(input wire clk, rst_n, en, we, input wire [8:0] addr, input wire [15:0] wdata, output reg [15:0] rdata);
    (* keep *) reg t_en, t_we; (* keep *) reg [8:0] t_addr; (* keep *) reg [15:0] t_wd;
    always @(posedge clk) begin rdata <= ~rdata; t_en <= en; t_we <= we; t_addr <= addr; t_wd <= wdata; end
endmodule
module trw_slots(input wire clk, rst_n, we, input wire [5:0] waddr, input wire [15:0] wdata, output reg [12*`TRW_SLOT_BITS-1:0] slots, output reg [63:0] k);
    always @(posedge clk) begin slots <= ~slots; k <= ~k; end
endmodule
module trw_pin_cfg #(parameter FULL = 1) (input wire clk, rst_n, we, input wire [4:0] waddr, input wire [15:0] wdata,
    output reg [`TRW_PC_BITS-1:0] cfg, output reg carrier_active, bitsync_active, output reg [24:0] sample_delta, output reg restart);
    always @(posedge clk) begin
        restart <= rst_n && we && (waddr < `TRW_PC_BITS/16);
        cfg <= ~cfg; carrier_active <= !carrier_active; bitsync_active <= !bitsync_active; sample_delta <= ~sample_delta;
    end
endmodule
