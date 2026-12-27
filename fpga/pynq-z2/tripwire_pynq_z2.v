// PYNQ-Z2 top: the Zynq block design (host SPI, control, clocks, test partners) plus the TRIPWIRE adapter.
`default_nettype none
module tripwire_pynq_z2 (
    input  wire        btn0,
    inout  wire [7:0]  pmodb,
    inout  wire [11:0] ar,
    inout  wire [1:0]  ddc,
    output wire        hdmi_hpd,
    inout  wire        cec,
    output wire        tmds_clk_p, tmds_clk_n,
    output wire [2:0]  tmds_p, tmds_n,
    inout  wire [1:0]  usb,
    output wire [7:0]  pmoda,
    output wire [3:0]  led,
    inout  wire        codec_sda, codec_scl,
    output wire        codec_mclk,
    output wire [1:0]  codec_addr,
    inout  wire [2:0]  codec_dac,
    input  wire        codec_adc,
    inout  wire [14:0] DDR_addr,
    inout  wire [2:0]  DDR_ba,
    inout  wire        DDR_cas_n, DDR_ck_n, DDR_ck_p, DDR_cke, DDR_cs_n,
    inout  wire [3:0]  DDR_dm,
    inout  wire [31:0] DDR_dq,
    inout  wire [3:0]  DDR_dqs_n, DDR_dqs_p,
    inout  wire        DDR_odt, DDR_ras_n, DDR_reset_n, DDR_we_n,
    inout  wire        FIXED_IO_ddr_vrn, FIXED_IO_ddr_vrp,
    inout  wire [53:0] FIXED_IO_mio,
    inout  wire        FIXED_IO_ps_clk, FIXED_IO_ps_porb, FIXED_IO_ps_srstb
);
    wire clk50, clk_peer, spi_cs_n, spi_sck, spi_mosi, spi_miso, irq, core_running;
    wire stream_active, stream_cs_n, stream_sck, stream_mosi;
    wire replay_active, replay_rst_n;
    wire [7:0] replay_ui, replay_uio;
    wire [23:0] chip_pins;
    wire uart_txd, uart_rxd, peer_sck, peer_mosi, peer_cs_n, peer_miso;
    wire iic_sda, iic_scl, iic_sda_o, iic_sda_t, iic_scl_o, iic_scl_t;
    wire [7:0] control;
    wire screen_on, screen_tx;

    system u_system (
        .clk50(clk50), .clk_peer(clk_peer), .control_out(control), .irq(irq),
        .replay_active(replay_active), .replay_rst_n(replay_rst_n), .replay_ui(replay_ui), .replay_uio(replay_uio),
        .chip_pins(chip_pins),
        .stream_active(stream_active), .stream_cs_n(stream_cs_n), .stream_sck(stream_sck), .stream_mosi(stream_mosi),
        .uart_txd(uart_txd), .uart_rxd(uart_rxd),
        .peer_sck(peer_sck), .peer_mosi(peer_mosi), .peer_cs_n(peer_cs_n), .peer_miso(peer_miso),
        .iic_sda(iic_sda), .iic_scl(iic_scl),
        .iic_sda_o(iic_sda_o), .iic_sda_t(iic_sda_t), .iic_scl_o(iic_scl_o), .iic_scl_t(iic_scl_t),
        .spi_cs_n(spi_cs_n), .spi_sck(spi_sck), .spi_mosi(spi_mosi), .spi_miso(spi_miso),
        .status({core_running, irq}),
        .DDR_addr(DDR_addr), .DDR_ba(DDR_ba), .DDR_cas_n(DDR_cas_n), .DDR_ck_n(DDR_ck_n),
        .DDR_ck_p(DDR_ck_p), .DDR_cke(DDR_cke), .DDR_cs_n(DDR_cs_n), .DDR_dm(DDR_dm),
        .DDR_dq(DDR_dq), .DDR_dqs_n(DDR_dqs_n), .DDR_dqs_p(DDR_dqs_p), .DDR_odt(DDR_odt),
        .DDR_ras_n(DDR_ras_n), .DDR_reset_n(DDR_reset_n), .DDR_we_n(DDR_we_n),
        .FIXED_IO_ddr_vrn(FIXED_IO_ddr_vrn), .FIXED_IO_ddr_vrp(FIXED_IO_ddr_vrp),
        .FIXED_IO_mio(FIXED_IO_mio), .FIXED_IO_ps_clk(FIXED_IO_ps_clk),
        .FIXED_IO_ps_porb(FIXED_IO_ps_porb), .FIXED_IO_ps_srstb(FIXED_IO_ps_srstb)
    );

    tripwire_pynq_core u_core (
        .clk50(clk50), .clk_peer(clk_peer), .control(control), .reset_button(btn0),
        .replay_active(replay_active), .replay_rst_n(replay_rst_n), .replay_ui(replay_ui), .replay_uio(replay_uio),
        .chip_pins(chip_pins),
        .stream_active(stream_active), .stream_cs_n(stream_cs_n), .stream_sck(stream_sck), .stream_mosi(stream_mosi),
        .uart_txd(uart_txd), .uart_rxd(uart_rxd),
        .peer_sck(peer_sck), .peer_mosi(peer_mosi), .peer_cs_n(peer_cs_n), .peer_miso(peer_miso),
        .iic_sda_low(!iic_sda_t && !iic_sda_o), .iic_scl_low(!iic_scl_t && !iic_scl_o),
        .iic_sda(iic_sda), .iic_scl(iic_scl), .ar(ar),
        .spi_cs_n(spi_cs_n), .spi_sck(spi_sck), .spi_mosi(spi_mosi), .spi_miso(spi_miso),
        .irq(irq), .core_running(core_running), .pmodb(pmodb), .pmoda(pmoda), .led(led),
        .ddc(ddc), .hdmi_hpd(hdmi_hpd), .cec(cec), .screen_on(screen_on), .screen_tx(screen_tx), .usb(usb),
        .codec_sda(codec_sda), .codec_scl(codec_scl), .codec_mclk(codec_mclk), .codec_addr(codec_addr),
        .codec_dac(codec_dac), .codec_adc(codec_adc)
    );

    text_screen u_screen (
        .clk50(clk50), .on(screen_on), .rx(chip_pins[0]), .tx(screen_tx),
        .tmds_clk_p(tmds_clk_p), .tmds_clk_n(tmds_clk_n), .tmds_p(tmds_p), .tmds_n(tmds_n)
    );
endmodule
`default_nettype wire
