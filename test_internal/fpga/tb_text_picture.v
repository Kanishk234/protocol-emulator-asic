// text_picture alone: sends TEXT over the UART, checks the bytes that come back, and writes one frame of TMDS symbols.
`timescale 1ns/1ps
module tb_text_picture;
    reg clk50 = 0, clk_pixel = 0, on = 0, rx = 1, reset = 1;
    wire tx;
    wire [29:0] symbols;
    always #10 clk50 = !clk50;
    always #6.722 clk_pixel = !clk_pixel;
    text_picture dut (.clk50(clk50), .on(on), .rx(rx), .tx(tx), .clk_pixel(clk_pixel), .reset(reset), .symbols(symbols));

    reg [7:0] text [0:255], back;
    integer count, k, b, n, file, got = 0, wrong = 0;
    always begin                                                // the sender listens to the bytes that come back
        @(negedge tx);
        #13020;
        for (b = 0; b < 8; b = b + 1) begin back[b] = tx; #8680.6; end
        if (!tx || back !== text[got]) wrong = wrong + 1;
        got = got + 1;
    end
    initial begin
        $readmemh("text.hex", text);
        for (count = 0; text[count] !== 8'hxx; count = count + 1) ;
        rx = 0; #200000 on = 1; #20000 rx = 1; #20000;          // as when the chip starts: the wire was low
        for (k = 0; k < count; k = k + 1) begin
            rx = 0; #8680.6;
            for (n = 0; n < 8; n = n + 1) begin rx = text[k][n]; #8680.6; end
            rx = 1; #8680.6;
        end
        #100000;
        if (got != count || wrong != 0) $display("text_picture: FAIL, %0d of %0d bytes came back, %0d wrong", got, count, wrong);
        else $display("text_picture: %0d bytes came back right", got);
        file = $fopen("frame.hex", "w");
        repeat (8) @(posedge clk_pixel);
        reset = 0;
        repeat (1650 * 751) begin @(negedge clk_pixel); $fdisplay(file, "%h", symbols); end
        $fclose(file);
        $finish;
    end
endmodule
