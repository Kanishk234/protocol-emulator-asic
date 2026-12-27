// Stands in for trw_spi: the test sets these registers directly, so that a host word arrives in the clock in which the
// model gets it. The SPI pins themselves are tested in test/, test_internal/chip and test_internal/l2.
`default_nettype none
module trw_spi (
    input  wire        clk, rst_n, csn, sck, mosi,
    output wire        miso,
    output reg         wr,
    output reg  [15:0] wr_addr, wr_data,
    output wire        rd_req,
    output wire [15:0] rd_addr,
    input  wire [15:0] rd_data,
    output wire        rd_ack,
    output reg         rd_done
);
    assign miso = 1'b0, rd_req = 1'b0, rd_addr = 16'd0, rd_ack = 1'b0;
    wire _unused = &{clk, rst_n, csn, sck, mosi, rd_data};
endmodule
`default_nettype wire
