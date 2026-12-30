// PYNQ-Z2 adapter around the unchanged TRIPWIRE top. The Zynq PS reaches the host SPI port either directly
// or through host_stream. Test partners connect inside the FPGA or through the Arduino header.
//
// control: [0] core reset_n, [1] connect the partner inside the FPGA, [4:2] partner (0 none, 1 UART,
//          2 SPI controller, 3 SPI device, 4 I2C, 5 UART, I2C and SPI controller, 6 HDMI input as a monitor,
//          or with [6] set the control wire of the HDMI output, for a TV, 7 USB plug), or the board's audio chip
//          if [1] is set and the partner is 0,
//          [5] hold the UART line low, or with 6: tell the PC that a monitor is there, or with the audio chip: stop its
//          clock, [6] I2C clock stretching, or with the audio chip: drive its sound wires,
//          [7] I2C memory on the bus, or with a TV: a text screen on the HDMI output, which gets its text from uo0,
//          or with the audio chip: SPI instead of I2C, and the audio chip makes the sound clocks.
//          [7] and [6] with the audio chip: I2C to the audio chip, and the UART and SPI controller partners as well
//          [7] with 6 but without [6]: the monitor, and with it SPI to the audio chip and the UART partner
`default_nettype none
module tripwire_pynq_core #(
    parameter CEC_FILTER = 500           // clocks for which the TV's wire must hold a new level: 10 us
) (
    input  wire        clk50,
    input  wire        clk_peer,
    input  wire [7:0]  control,
    input  wire        reset_button,
    input  wire        spi_cs_n,         // host SPI from the PS
    input  wire        spi_sck,
    input  wire        spi_mosi,
    output wire        spi_miso,
    input  wire        stream_active,    // host SPI from host_stream
    input  wire        stream_cs_n,
    input  wire        stream_sck,
    input  wire        stream_mosi,
    input  wire        replay_active,    // the test player in replay.v takes over every chip input
    input  wire        replay_rst_n,
    input  wire [7:0]  replay_ui,
    input  wire [7:0]  replay_uio,
    output wire [23:0] chip_pins,
    output wire        irq,
    output wire        core_running,
    input  wire        uart_txd,         // partner UART
    output wire        uart_rxd,
    input  wire        peer_sck,         // partner SPI controller
    input  wire        peer_mosi,
    input  wire        peer_cs_n,
    output wire        peer_miso,
    input  wire        iic_sda_low,      // partner I2C controller
    input  wire        iic_scl_low,
    output wire        iic_sda,
    output wire        iic_scl,
    inout  wire [7:0]  pmodb,
    inout  wire [11:0] ar,
    inout  wire [1:0]  ddc,              // HDMI input: {SCL, SDA}, open drain
    output wire        hdmi_hpd,
    inout  wire        cec,              // HDMI output: the CEC wire to a TV, open drain
    output wire        screen_on,        // text_screen.v listens on uo0 and answers on ui0
    input  wire        screen_tx,
    inout  wire [1:0]  usb,              // {D+, D-}
    output wire [7:0]  pmoda,
    output wire [3:0]  led,
    inout  wire        codec_sda,        // the board's ADAU1761 audio chip
    inout  wire        codec_scl,
    output reg         codec_mclk,
    output wire [1:0]  codec_addr,
    inout  wire [2:0]  codec_dac,        // {left/right clock, data, bit clock}, driven only on request
    input  wire        codec_adc
);
    // 6 and 7 use board pins of their own, so Pmod B stays quiet as with a partner inside. So does the audio chip.
    wire use_hdmi = control[4:2] == 3'd6, use_ddc = use_hdmi && !control[6], use_cec = use_hdmi && control[6];
    wire use_usb = control[4:2] == 3'd7;
    wire use_name = use_ddc && control[7];                  // I2C on uio0-1 to a PC, SPI on uo0-2 to the audio chip, UART in on ui0
    wire use_codec = control[1] && control[4:2] == 3'd0;
    wire internal = use_hdmi || use_usb || control[1];
    // 5 connects the UART and the I2C bus together, and the SPI controller on ui1-ui3 and uio2. They share no pin.
    // The SPI part works only inside the FPGA.
    wire use_both = control[4:2] == 3'd5;
    wire use_volume = use_codec && control[7:6] == 2'b11;   // UART in on ui0, SPI on ui1, ui2 and uio2, audio chip on uio0-1
    wire use_uart = control[4:2] == 3'd1 || use_both, use_controller = control[4:2] == 3'd2;
    wire use_device = control[4:2] == 3'd3, use_i2c = control[4:2] == 3'd4 || use_both;

    wire reset_request = reset_button || !control[0];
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
    wire [7:0] pad_oe  = {1'b1, uio_oe[1] && !internal, 1'b0, uio_oe[0] && !internal, 1'b1, 1'b0, 1'b1, 1'b0};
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

    // SDA and D- are uio0, SCL and D+ are uio1. The firmware sets open drain for I2C.
    wire [1:0] ddc_in, usb_in;
    generate
        for (bit_index = 0; bit_index < 2; bit_index = bit_index + 1) begin : g_plug
            IOBUF u_ddc (
                .I(uio_out[bit_index]), .T(!(use_ddc && uio_oe[bit_index]) || release_pads),
                .O(ddc_in[bit_index]), .IO(ddc[bit_index])
            );
            IOBUF u_usb (
                .I(uio_out[bit_index]), .T(!(use_usb && uio_oe[bit_index]) || release_pads),
                .O(usb_in[bit_index]), .IO(usb[bit_index])
            );
        end
    endgenerate
    assign hdmi_hpd = use_ddc && control[5] && !release_pads;

    assign screen_on = use_cec && control[7];
    wire uio0_level = !uio_oe[0] || uio_out[0];
    // CEC is uio0. The wire rises slowly (up to 250 us), so noise could look like extra edges: they are filtered out.
    wire cec_pin;
    IOBUF u_cec (.I(1'b0), .T(!(use_cec && !uio0_level) || release_pads), .O(cec_pin), .IO(cec));
    (* ASYNC_REG = "TRUE" *) reg [1:0] cec_sync = 2'b11;
    reg [8:0] cec_count = 9'd0;
    reg cec_in = 1'b1;
    always @(posedge clk50) begin
        cec_sync <= {cec_sync[0], cec_pin};
        cec_count <= cec_sync[1] == cec_in ? 9'd0 : cec_count + 9'd1;
        if (cec_sync[1] != cec_in && cec_count == CEC_FILTER - 1) begin
            cec_in <= cec_sync[1];
            cec_count <= 9'd0;
        end
    end

    // ---------------------------------------------------------------- test partners
    wire device_miso, memory_scl_low, memory_sda_low;
    wire uart_line = uart_txd && !(control[5] && !use_name);          // with a monitor [5] is the hot plug wire
    // The I2C bus is open drain. Inside the FPGA it is the AND of everyone who may pull it low.
    wire peer_sda_low = use_i2c && (iic_sda_low || memory_sda_low);
    wire peer_scl_low = use_i2c && (iic_scl_low || memory_scl_low);
    wire uio1_level = !uio_oe[1] || uio_out[1];
    wire uio2_level = !uio_oe[2] || uio_out[2];
    wire sda_bus = uio0_level && !peer_sda_low;
    wire scl_bus = uio1_level && !peer_scl_low;

    // Arduino header, used only with outside wiring. Each output is driven only for the selected partner.
    //   0 UART in (from uo0)      1 UART out (to ui0)
    //   2 controller SCK (ui1)    3 controller MOSI (ui0)   4 controller CS_n (ui2)   5 controller MISO (uio0)
    //   6 device SCK (uo0)        7 device MOSI (uo1)       8 device CS_n (uo2)       9 device MISO (ui0)
    //   10 SDA (uio0)             11 SCL (uio1)
    wire [11:0] ar_in;
    wire outside = !internal;
    wire [11:0] ar_out = {2'b00, device_miso, 4'b0000, peer_cs_n, peer_mosi, peer_sck, uart_line, 1'b0};
    wire [11:0] ar_oe = {outside && peer_scl_low, outside && peer_sda_low, outside && use_device, 4'b0000,
                         {3{outside && use_controller}}, outside && use_uart, 1'b0};
    generate
        for (bit_index = 0; bit_index < 12; bit_index = bit_index + 1) begin : g_ar
            IOBUF u_pad (.I(ar_out[bit_index]), .T(!ar_oe[bit_index]), .O(ar_in[bit_index]), .IO(ar[bit_index]));
        end
    endgenerate

    // The audio chip. Its I2C wires have pull-ups, and the only level this design can drive on them is 0.
    // With SPI its four control wires become clock (uo0), data in (uo1), select (uo2) and data out (ui0). The audio chip
    // switches to SPI after three pulses on select, and only a power cycle brings I2C back. The sound data is uo5, and
    // the audio chip drives the bit clock (ui1) and the left/right clock (ui2). This design then never drives those two.
    wire codec_sda_in, codec_scl_in;
    wire codec_on = (use_codec || use_name) && !release_pads;
    wire codec_music = use_codec && control[7:6] == 2'b10;
    wire codec_spi = codec_music || use_name;                           // with use_name nothing drives the sound wires
    wire [2:0] codec_dac_in;
    IOBUF u_codec_sda (.I(1'b0), .T(!(codec_on && !codec_spi && !uio0_level)), .O(codec_sda_in), .IO(codec_sda));
    IOBUF u_codec_scl (.I(codec_spi && uo_out[0]), .T(!(codec_on && (codec_spi || !uio1_level))), .O(codec_scl_in), .IO(codec_scl));
    assign codec_addr = codec_spi ? {uo_out[1], uo_out[2] || !core_rst_n} : 2'b11;       // 11: I2C address 0x3B
    reg [1:0] codec_divider = 2'd0;
    initial codec_mclk = 1'b0;
    always @(posedge clk50) begin                                       // 50 MHz / 4 = 12.5 MHz
        codec_divider <= use_name || use_codec && !control[5] ? codec_divider + 2'd1 : 2'd0;
        codec_mclk <= codec_divider[1];
    end
    // I2S: uo0 bit clock, uo1 data, uo2 left/right clock. The audio chip can drive two of these itself, so software
    // must first read back that it does not. Only then does it set control[6] without [7].
    generate
        for (bit_index = 0; bit_index < 3; bit_index = bit_index + 1) begin : g_dac
            IOBUF u_dac (
                .I(bit_index == 1 && codec_music ? uo_out[5] : uo_out[bit_index]),
                .T(!(use_codec && codec_on && (codec_music ? bit_index == 1 : control[7:6] == 2'b01))),
                .O(codec_dac_in[bit_index]), .IO(codec_dac[bit_index]));
        end
    endgenerate

    peer_sync #(4) u_peer_in (
        .clk(clk_peer),
        .d({!use_uart || (internal ? uo_out[0] : ar_in[0]), use_both || use_volume ? uio2_level : internal ? uio0_level : ar_in[5],
            !use_i2c || (internal ? sda_bus : ar_in[10]), !use_i2c || (internal ? scl_bus : ar_in[11])}),
        .q({uart_rxd, peer_miso, iic_sda, iic_scl})
    );
    peer_i2c_memory u_memory (
        .clk(clk_peer), .enable(use_i2c && control[7]), .stretch(control[6]),
        .scl_pin(internal ? scl_bus : ar_in[11]), .sda_pin(internal ? sda_bus : ar_in[10]),
        .scl_low(memory_scl_low), .sda_low(memory_sda_low)
    );
    peer_spi_device u_device (
        .clk(clk_peer), .cs_n_pin(!use_device || (internal ? uo_out[2] || !core_rst_n : ar_in[8])),
        .sck_pin(internal ? uo_out[0] : ar_in[6]), .mosi_pin(internal ? uo_out[1] : ar_in[7]), .miso(device_miso)
    );

    // ---------------------------------------------------------------- the chip
    wire host_cs_n = stream_active ? stream_cs_n : spi_cs_n;
    wire host_sck  = stream_active ? stream_sck : spi_sck;
    wire host_mosi = stream_active ? stream_mosi : spi_mosi;
    reg ui0, ui1, ui2, ui3, uio0, uio1;
    always @* begin
        {ui2, ui1, ui0} = internal ? 3'b101 : {pad_in[5], pad_in[2], pad_in[0]};
        {uio1, uio0} = {pad_in[6], pad_in[4]};
        ui3 = 1'b0;
        if (internal) begin
            {uio1, uio0} = {uio1_level, uio0_level};
            if (use_uart) ui0 = uart_line;
            if (use_controller) {ui2, ui1, ui0} = {peer_cs_n, peer_sck, peer_mosi};
            if (use_both) {ui2, ui1, ui3} = {peer_cs_n, peer_sck, peer_mosi};
            if (use_device) ui0 = device_miso;
            if (use_i2c) {uio1, uio0} = {scl_bus, sda_bus};
            if (use_ddc) {uio1, uio0} = ddc_in;
            if (use_cec) {uio0, ui0} = {cec_in, !control[7] || screen_tx};
            if (use_usb) {uio1, uio0} = usb_in;
            if (codec_music) {ui2, ui1, ui0} = {codec_dac_in[2], codec_dac_in[0], codec_sda_in};
            else if (use_codec) {uio1, uio0, ui0} = {codec_scl_in, codec_sda_in, codec_adc};
            if (use_volume) {ui2, ui1, ui0} = {peer_cs_n, peer_sck, uart_line};
            if (use_name) ui0 = uart_line;
        end
    end
    // ui3 and ui7 have no header pin. ui7 reads 0, and so does ui3 unless the partner above drives it.
    // uio2-7 read back their own drive, else 1.
    wire [7:0] ui_in  = {1'b0, host_mosi, host_sck, host_cs_n, ui3, ui2, ui1, ui0};
    wire [7:0] uio_in = {uio_out[7:2] | ~uio_oe[7:2], uio1, uio0};

    tt_um_tripwire u_tripwire (
        .ui_in(replay_active ? replay_ui : ui_in), .uo_out(uo_out), .uio_in(replay_active ? replay_uio : uio_in),
        .uio_out(uio_out), .uio_oe(uio_oe),
        .ena(1'b1), .clk(clk50), .rst_n(replay_active ? replay_rst_n : core_rst_n)
    );
    assign chip_pins = {uio_oe, uio_out, uo_out};
    assign spi_miso = uo_out[3];
    assign irq = uo_out[6];
    assign core_running = core_rst_n;

    // Analyzer mirror: 0 CS_n, 1 SCK, 2 MOSI, 3 MISO, 4 IRQ, 5 core reset_n, 6 uio1, 7 uio0.
    assign pmoda = {uio0, uio1, core_rst_n, irq, spi_miso, host_mosi, host_sck, host_cs_n};

    reg [24:0] heartbeat = 25'd0;
    always @(posedge clk50)
        heartbeat <= heartbeat + 25'd1;
    assign led = {!host_cs_n, irq, core_rst_n, heartbeat[24]};
endmodule
`default_nettype wire
