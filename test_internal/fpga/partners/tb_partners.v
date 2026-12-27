// The PYNQ-Z2 logic without the vendor blocks: host_stream, the adapter, the chip and the test partners.
`timescale 1ns/1ps
`default_nettype none
module IOBUF (input wire I, input wire T, output wire O, inout wire IO);
    assign IO = T ? 1'bz : I;
    assign O = IO;
endmodule

module tb_partners (
    input wire clk50, clk_peer, axi_rst_n,
    input wire [7:0] control,
    input wire spi_cs_n, spi_sck, spi_mosi,
    output wire spi_miso, irq, active,
    input wire uart_txd, peer_sck, peer_mosi, peer_cs_n, iic_sda_low, iic_scl_low,
    output wire uart_rxd, peer_miso, iic_sda, iic_scl,
    input wire [15:0] awaddr, araddr,
    input wire awvalid, wvalid, arvalid,
    input wire [31:0] wdata,
    output wire awready, arready, bvalid, rvalid,
    output wire [31:0] rdata
);
    wire cs_n, sck, mosi;
    wire [7:0] pmodb;
    wire [11:0] ar;
    // The PC at the HDMI input (open drain, pull-ups) or at the USB plug (pull-up on D-, pull-downs in the PC).
    wire [1:0] ddc, usb;
    wire hdmi_hpd, cec;                 // cec: the TV at the HDMI output
    reg tv_cec_low = 0;
    assign (weak1, weak0) cec = 1'b1;
    assign cec = tv_cec_low ? 1'b0 : 1'bz;
    reg [1:0] pc_ddc_low = 0, pc_usb = 0;
    reg pc_usb_drive = 0;
    assign (weak1, weak0) ddc = 2'b11;
    assign (weak1, weak0) usb = 2'b01;
    assign ddc[0] = pc_ddc_low[0] ? 1'b0 : 1'bz;
    assign ddc[1] = pc_ddc_low[1] ? 1'b0 : 1'bz;
    assign usb = pc_usb_drive ? pc_usb : 2'bzz;
    // Outside wiring, as jumper wires would make it. The bus lines have pull-ups.
    reg wired = 0;
    tranif1 w0 (pmodb[3], ar[0], wired && (control[4:2] == 1 || control[4:2] == 5));
    tranif1 w1 (pmodb[0], ar[1], wired && (control[4:2] == 1 || control[4:2] == 5));
    tranif1 w2 (pmodb[2], ar[2], wired && control[4:2] == 2);
    tranif1 w3 (pmodb[0], ar[3], wired && control[4:2] == 2);
    tranif1 w4 (pmodb[5], ar[4], wired && control[4:2] == 2);
    tranif1 w5 (pmodb[4], ar[5], wired && control[4:2] == 2);
    tranif1 w6 (pmodb[3], ar[6], wired && control[4:2] == 3);
    tranif1 w7 (pmodb[1], ar[7], wired && control[4:2] == 3);
    tranif1 w8 (pmodb[7], ar[8], wired && control[4:2] == 3);
    tranif1 w9 (pmodb[0], ar[9], wired && control[4:2] == 3);
    tranif1 w10 (pmodb[4], ar[10], wired && (control[4:2] == 4 || control[4:2] == 5));
    tranif1 w11 (pmodb[6], ar[11], wired && (control[4:2] == 4 || control[4:2] == 5));
    genvar b;
    generate for (b = 0; b < 8; b = b + 1) if (b != 2) assign (weak1, weak0) pmodb[b] = 1'b1; endgenerate
    assign (weak1, weak0) pmodb[2] = 1'b0;

    wire codec_sda, codec_scl, codec_mclk;
    wire [1:0] codec_addr;
    wire [2:0] codec_dac;
    wire codec_adc;
    assign (weak1, weak0) codec_sda = 1'b1;
    assign (weak1, weak0) codec_scl = 1'b1;

    host_stream stream (
        .s_axi_aclk(clk50), .s_axi_aresetn(axi_rst_n),
        .s_axi_awaddr(awaddr), .s_axi_awprot(3'd0), .s_axi_awvalid(awvalid), .s_axi_awready(awready),
        .s_axi_wdata(wdata), .s_axi_wstrb(4'hF), .s_axi_wvalid(wvalid), .s_axi_wready(),
        .s_axi_bresp(), .s_axi_bvalid(bvalid), .s_axi_bready(1'b1),
        .s_axi_araddr(araddr), .s_axi_arprot(3'd0), .s_axi_arvalid(arvalid), .s_axi_arready(arready),
        .s_axi_rdata(rdata), .s_axi_rresp(), .s_axi_rvalid(rvalid), .s_axi_rready(1'b1),
        .active(active), .cs_n(cs_n), .sck(sck), .mosi(mosi), .miso(spi_miso), .irq(irq)
    );
    // The text screen without its picture.
    wire screen_on, screen_tx;
    text_picture screen (.clk50(clk50), .on(screen_on), .rx(core.uo_out[0]), .tx(screen_tx),
                         .clk_pixel(1'b0), .reset(1'b1), .symbols());
    tripwire_pynq_core #(.CEC_FILTER(10)) core (     // 10 us at the 1 clock per microsecond of the TV test
        .clk50(clk50), .clk_peer(clk_peer), .control(control), .reset_button(1'b0),
        .spi_cs_n(spi_cs_n), .spi_sck(spi_sck), .spi_mosi(spi_mosi), .spi_miso(spi_miso),
        .replay_active(1'b0), .replay_rst_n(1'b0), .replay_ui(8'h10), .replay_uio(8'hFF), .chip_pins(),
        .stream_active(active), .stream_cs_n(cs_n), .stream_sck(sck), .stream_mosi(mosi),
        .irq(irq), .core_running(), .uart_txd(uart_txd), .uart_rxd(uart_rxd),
        .peer_sck(peer_sck), .peer_mosi(peer_mosi), .peer_cs_n(peer_cs_n), .peer_miso(peer_miso),
        .iic_sda_low(iic_sda_low), .iic_scl_low(iic_scl_low), .iic_sda(iic_sda), .iic_scl(iic_scl),
        .pmodb(pmodb), .ar(ar), .pmoda(), .led(), .ddc(ddc), .hdmi_hpd(hdmi_hpd), .cec(cec), .screen_on(screen_on), .screen_tx(screen_tx), .usb(usb),
        .codec_sda(codec_sda), .codec_scl(codec_scl), .codec_mclk(codec_mclk), .codec_addr(codec_addr),
        .codec_dac(codec_dac), .codec_adc(codec_adc)
    );
    codec_model codec (.sda(codec_sda), .scl(codec_scl), .mclk(codec_mclk), .addr(codec_addr),
                       .dac(codec_dac), .adc(codec_adc));
endmodule
`default_nettype wire
