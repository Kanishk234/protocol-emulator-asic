// The I2C and SPI ports of an ADAU1761, as far as tools/host/audio_codec.py and audio_spi.py use them. Written from the
// register map in the Linux driver and the I2C limits in table 7 of the data sheet, not from our firmware.
`timescale 1ns/1ps
`default_nettype none
module codec_model #(parameter real LOCK_NS = 1.4e6) (
    inout wire sda, inout wire scl, input wire mclk, input wire [1:0] addr,
    inout wire [2:0] dac,                   // {left/right clock, data, bit clock}
    output reg adc
);
    reg low = 0;
    assign sda = low ? 1'b0 : cout_on ? cout : 1'bz;

    // SPI, from the timing table in the data sheet and the Linux driver: the chip changes to SPI after three pulses on
    // the select wire, until it loses power. Mode 0. First byte: 7 zeros and read (1), then a 16-bit register.
    wire cclk = scl, clatch = addr[0], cdata = addr[1];
    reg spi = 0, cout = 0, cout_on = 0;
    reg [7:0] spi_shift = 0;
    integer pulses = 0, spi_bits = 0, spi_bytes = 0, spi_transfers = 0;
    reg spi_read = 0;
    real cclk_rose = -1e9, cclk_fell = -1e9, clatch_fell = -1e9;
    always @(negedge clatch) if ($realtime > 0) begin
        spi_bits = 0; spi_bytes = 0; spi_read = 0; clatch_fell = $realtime;
        if (spi) spi_transfers = spi_transfers + 1;
    end
    always @(posedge clatch) if ($realtime > 0) begin
        if (spi && spi_bits != 0) begin timing_errors = timing_errors + 1; $display("codec_model: select ended inside a byte"); end
        if (spi) limit($realtime - cclk_rose, 10, "CLATCH hold");
        cout_on = 0;
        pulses = pulses + 1;
        if (pulses == 3) spi = 1;
    end
    always @(posedge cclk) if (spi && clatch === 1'b0) begin
        limit($realtime - clatch_fell, 5, "CLATCH setup");
        limit($realtime - cclk_fell, 10, "CCLK low");
        cclk_rose = $realtime;
        spi_shift = {spi_shift[6:0], cdata};
        spi_bits = spi_bits + 1;
        if (spi_bits == 8) begin
            spi_bits = 0;
            if (spi_bytes == 0) begin spi_read = spi_shift[0]; if (spi_shift[7:1] !== 0) spi_bytes = 100; end
            else if (spi_bytes == 1) pointer[15:8] = spi_shift;
            else if (spi_bytes == 2) pointer[7:0] = spi_shift;
            else if (!spi_read && spi_bytes < 100) begin
                if (pointer[15:8] == 8'h40 && (pointer[7:0] <= 7 || core)) r[pointer[7:0]] = spi_shift;
                pointer = pointer + 1;
            end
            spi_bytes = spi_bytes + 1;
        end
    end
    always @(negedge cclk) if (spi && clatch === 1'b0) begin
        limit($realtime - cclk_rose, 10, "CCLK high");
        cclk_fell = $realtime;
        if (spi_read && spi_bytes >= 3 && spi_bytes < 100) begin
            if (spi_bits == 0) begin
                if (spi_bytes > 3) pointer = pointer + 1;
                out = value(pointer);
                if (core && pointer[7:0] > 7) left = out;
            end
            #50 cout_on = 1; cout = out[7 - spi_bits];
        end
    end
    wire scl_in = scl !== 1'b0, sda_in = sda !== 1'b0;

    reg [7:0] r [0:255];                    // 0x4000 to 0x40FF
    integer i, bits = 0, bytes = 0, starts = 0, timing_errors = 0, clocks = 0;
    reg [7:0] shift = 0, out = 0;
    reg [15:0] pointer = 0;
    reg active = 0, reading = 0, nacked = 0, locked = 0;
    reg fault_sticky_bit = 0, fault_no_ack = 0, fault_never_locks = 0, fault_locks_without_clock = 0;
    reg fault_stuck_locked = 0, fault_master = 0;
    reg [7:0] left = 8'hA6;                 // the last byte read with the core clock on, here from an earlier test
    reg [1:0] status = 0;
    initial begin
        for (i = 0; i < 256; i = i + 1) r[i] = 0;
        r[8'h2D] = 8'hAA; r[8'h2F] = 8'hAA; r[8'h36] = 8'h03; r[8'hEB] = 8'h01;
    end

    // PLL: locks some time after it is switched on, only while the clock runs at 8 to 27 MHz with a valid ratio.
    // Measured on the board: 1 to 2 ms. The status byte freezes while the PLL is off or has no clock.
    real last_mclk = -1e9, on_since = -1, period = 0;
    always @(posedge mclk) begin period = $realtime - last_mclk; last_mclk = $realtime; end
    wire [15:0] m = {r[2], r[3]}, n = {r[4], r[5]};
    real vco;
    always #1000 begin
        vco = (r[6][0] && m == 0) || period <= 0 ? 0 : 1000.0 / period * (r[6][6:3] + (r[6][0] ? (n * 1.0) / m : 0));
        if (r[7][0] && (fault_locks_without_clock || ($realtime - last_mclk < 200 && period >= 37 && period <= 125
                        && vco > 41 && vco < 54)) && !fault_never_locks) begin
            if (on_since < 0) on_since = $realtime;
            locked = $realtime - on_since > LOCK_NS;
            status = {locked, 1'b1};
        end else begin
            on_since = -1; locked = 0;
            if (r[7][0] && fault_never_locks) status = 2'b01;
        end
    end
    // Measured on the board: with the core clock off, `left` is ORed into the end of R0 and R1. The others read as it.
    wire core = r[0][0] && locked;
    function [7:0] value(input [15:0] a);
        if (a[15:8] != 8'h40) value = 0;
        else if (a[7:0] == 0) value = r[0] | (core ? 8'h00 : left);
        else if (a[7:0] == 7) value = {r[7][7:2], fault_stuck_locked ? 2'b11 : status} | (core ? 8'h00 : left);
        else if (a[7:0] > 7 && !core) value = left;
        else if (a[7:0] == 8'h15) value = r[8'h15] | fault_master;
        else value = r[a[7:0]];
    endfunction

    // Bit 1 of a headphone volume unmutes it. As clock source it counts samples also with an ear muted.
    wire ears = r[8'h15][0] || (r[8'h23][1] && r[8'h24][1]);
    // The sound port: I2S with 16-bit samples. It only hears something with the settings that sound needs.
    wire master = r[8'h15][0] || fault_master;
    wire set_up = core && r[8'h15][7:1] == 0 && r[8'h16] == 8'h20 && r[8'h17][2:0] == 3 && r[8'hF8][2:0] == 3
                  && r[8'hF2][3:0] == 1 && r[8'h2A][1:0] == 3 && r[8'h29][1:0] == 3 && r[8'h1C] == 8'h21
                  && r[8'h1E] == 8'h41 && r[8'h23][0] && r[8'h24][0] && ears && r[8'hF9] == 8'h7F
                  && r[8'hFA] == 3;
    reg [16:0] heard [0:511];                                   // {right, sample}, as clock source from the first sound on
    reg [15:0] sound = 0, sent = 0;
    reg channel = 0, last_side = 0;
    integer count = 0, sound_bits = -1, samples = 0, conflicts = 0, rate_errors = 0, ticks = 0;
    always @(posedge mclk) ticks = ticks + 1;
    always #100 if (fault_master ? dac[0] !== 1'bz || dac[2] !== 1'bz : master && (dac[0] === 1'bx || dac[2] === 1'bx))
        conflicts = conflicts + 1;
    // As the clock source: 1024 * 3 core clocks per sample, and 32 bit clocks, which are 24 of the 12.5 MHz clock each.
    reg [9:0] divider = 0;
    always @(posedge mclk) divider <= !(core && r[8'h15][0]) || divider == 767 ? 0 : divider + 1;
    wire bck = divider % 24 >= 12, lrck = divider >= 384;
    assign dac[0] = r[8'h15][0] ? bck : 1'bz;
    assign dac[2] = r[8'h15][0] ? lrck : 1'bz;
    always @(posedge dac[0]) if (set_up && dac[0] === 1'b1) begin
        // The first bit of a word comes one clock after the left/right clock has changed.
        if (sound_bits >= 0 && sound_bits < 16) begin
            sound = {sound[14:0], dac[1]};
            sound_bits = sound_bits + 1;
            if (sound_bits == 16 && count < 512 && (count > 0 || sound != 0 || !r[8'h15][0])) begin heard[count] = {channel, sound}; count = count + 1; end
        end
        if (dac[2] !== last_side) begin
            channel = dac[2]; sound_bits = 0;
            if (!dac[2]) begin                                  // 1024 * 3 core clocks are 768 of the 12.5 MHz clock
                if (samples > 0 && (ticks < 767 || ticks > 769)) rate_errors = rate_errors + 1;
                samples = samples + 1; ticks = 0;
            end
        end
        last_side = dac[2];
    end
    // What it sends back: 0xC000 and up, one more for each word.
    reg [15:0] adc_shift = 16'hC000;
    integer adc_bits = 0;
    reg was_high = 0;                                           // from undriven to 0 is not a clock edge
    always @(posedge dac[0]) if (dac[0] === 1'b1) was_high = 1;
    initial adc = 1'b1;
    always @(negedge dac[0]) if (set_up && was_high && dac[0] === 1'b0) begin
        was_high = 0;
        adc_bits = adc_bits + 1;
        if (adc_bits == 16) begin adc_bits = 0; sent = sent + 1; adc_shift = 16'hC000 + sent; end
        else adc_shift = {adc_shift[14:0], 1'b0};
        #20 adc = adc_shift[15];
    end

    // Table 7: SCL high 0.6 us, low 1.3 us, start setup and hold 0.6 us, data setup 100 ns, bus free 0.6 us.
    real scl_rose = 0, scl_fell = 0, sda_moved = 0, started = 0, stopped = -1e9;
    task limit(input real got, input real least, input [8*12-1:0] what);
        if (got < least) begin
            timing_errors = timing_errors + 1;
            $display("codec_model: %0s %0.0f ns, needs %0.0f ns", what, got, least);
        end
    endtask
    always @(sda_in) begin
        if (scl_in && !spi && $realtime > 0) begin
            if (!sda_in) begin                                  // START
                limit($realtime - scl_rose, active ? 600 : 0, "start setup");
                limit($realtime - stopped, 600, "bus free");
                active = 1; bits = 0; bytes = 0; nacked = 0; low = 0; started = $realtime; starts = starts + 1;
            end else begin                                      // STOP
                active = 0; low = 0; stopped = $realtime;
            end
        end
        sda_moved = $realtime;
    end
    always @(posedge scl_in) if (!spi && $realtime > 0) begin
        if (active) limit($realtime - scl_fell, 1300, "SCL low");
        if (active) limit($realtime - sda_moved, 100, "data setup");
        scl_rose = $realtime;
        if (active && bits < 8) shift = {shift[6:0], sda_in};
        if (active && bits == 8 && reading && bytes > 0) nacked = sda_in;
        bits = bits + 1;
    end
    always @(negedge scl_in) if (active) begin
        if (bits == 0) limit($realtime - started, 600, "start hold");
        else limit($realtime - scl_rose, 600, "SCL high");
        scl_fell = $realtime;
        #100;                                                   // the chip changes SDA a little after the clock
        if (bits == 8) begin                                    // the acknowledge bit
            low = 0;
            if (bytes == 0) begin
                reading = shift[0];
                active = shift[7:1] == {5'b01110, addr} && !fault_no_ack;
                low = active;
            end else if (!reading) begin
                low = 1;
                if (bytes == 1) pointer[15:8] = shift;
                else if (bytes == 2) pointer[7:0] = shift;
                else begin
                    if (pointer[15:8] == 8'h40 && (pointer[7:0] <= 7 || core))
                        r[pointer[7:0]] = fault_sticky_bit ? shift | 8'h04 : shift;
                    pointer = pointer + 1;
                end
            end
        end else if (bits == 9) begin
            low = 0; bits = 0; bytes = bytes + 1;
            if (reading && !nacked) begin
                out = value(pointer); low = !out[7];
                if (core && pointer[7:0] > 7) left = out;
                pointer = pointer + 1;
            end
        end else if (reading && bytes > 0 && !nacked) low = !out[7 - bits];
    end
endmodule
`default_nettype wire
