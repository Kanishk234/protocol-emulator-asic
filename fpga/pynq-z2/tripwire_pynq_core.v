// PYNQ-Z2 adapter around the unchanged TRIPWIRE top. The Zynq PS drives the host SPI port.
// pmodb is the protocol header. pmoda only mirrors internal signals for a logic analyzer.
`default_nettype none
module tripwire_pynq_core (
    input  wire       clk50,
    input  wire       host_rst_n,    // from the PS: low holds the core in reset
    input  wire       reset_button,
    input  wire       spi_cs_n,
    input  wire       spi_sck,
    input  wire       spi_mosi,
    output wire       spi_miso,
    output wire       irq,
    output wire       core_running,
    inout  wire [7:0] pmodb,
    output wire [7:0] pmoda,
    output wire [3:0] led
);
    wire reset_request = reset_button || !host_rst_n;
    (* ASYNC_REG = "TRUE" *) reg [1:0] reset_sync = 2'b00;
    always @(posedge clk50 or posedge reset_request) begin
        if (reset_request)
            reset_sync <= 2'b00;
        else
            reset_sync <= {reset_sync[0], 1'b1};
    end
    // Keep the core reset, including the BRAM enable gate, synchronous.
    reg core_rst_n = 1'b0;
    always @(posedge clk50)
        core_rst_n <= reset_sync[1];

    // Pmod B by array index. SDA, SCL and the chip selects sit on different routed pairs.
    //   0 ui0   1 uo1   2 ui1   3 uo0   4 uio0   5 ui2   6 uio1   7 uo2
    // Outputs are released during reset. Otherwise uo2 would select an attached flash.
    wire [7:0] pad_in, uo_out, uio_out, uio_oe;
    wire [7:0] pad_out = {uo_out[2], uio_out[1], 1'b0, uio_out[0], uo_out[0], 1'b0, uo_out[1], 1'b0};
    wire [7:0] pad_oe  = {1'b1, uio_oe[1], 1'b0, uio_oe[0], 1'b1, 1'b0, 1'b1, 1'b0};
    wire release_pads = !core_rst_n || reset_request;
    genvar bit_index;
    generate
        for (bit_index = 0; bit_index < 8; bit_index = bit_index + 1) begin : g_pad
            IOBUF u_pad (
                .I(pad_out[bit_index]), .T(!pad_oe[bit_index] || release_pads),
                .O(pad_in[bit_index]), .IO(pmodb[bit_index])
            );
        end
    endgenerate

    // ui3 and ui7 have no header pin and read 0. uio2-7 read back their own drive, else 1.
    wire [7:0] ui_in  = {1'b0, spi_mosi, spi_sck, spi_cs_n, 1'b0, pad_in[5], pad_in[2], pad_in[0]};
    wire [7:0] uio_in = {uio_out[7:2] | ~uio_oe[7:2], pad_in[6], pad_in[4]};

    tt_um_tripwire u_tripwire (
        .ui_in(ui_in), .uo_out(uo_out), .uio_in(uio_in),
        .uio_out(uio_out), .uio_oe(uio_oe),
        .ena(1'b1), .clk(clk50), .rst_n(core_rst_n)
    );
    assign spi_miso = uo_out[3];
    assign irq = uo_out[6];
    assign core_running = core_rst_n;

    // Analyzer mirror: 0 CS_n, 1 SCK, 2 MOSI, 3 MISO, 4 IRQ, 5 core reset_n, 6 uo4, 7 uo7.
    assign pmoda = {uo_out[7], uo_out[4], core_rst_n, irq, spi_miso, spi_mosi, spi_sck, spi_cs_n};

    reg [24:0] heartbeat = 25'd0;
    always @(posedge clk50)
        heartbeat <= heartbeat + 25'd1;
    assign led = {!spi_cs_n, irq, core_rst_n, heartbeat[24]};
endmodule
`default_nettype wire
