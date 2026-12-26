// A host with a clock of its own. Its lines change at any moment, also just when the chip looks, and then the chip may see the
// change one clock later, on each line for itself. Does the chip still see every bit? The real trw_sync.v is in between.
// formal_host_link.py proves what trw_spi.v does with the lines after it.
//
// Time counts in chip clocks, from the first clock edge that can see a change. What the host must keep (ARCHITECTURE.md section 9):
// SCK is high and low for at least HALF clocks (SCK <= clk/8 is 4), CS_n is high for 2 clocks or more, and MOSI and CS_n do not
// change from 1 clock before a rise of SCK to 1 clock after it. A usual host changes MOSI when SCK falls, 4 clocks away.
`default_nettype none
module host_own_clock #(parameter HALF = 4, BEFORE = 1, AFTER = 2, MISO_IN = 4) (input wire clk);
    (* anyseq *) reg z_csn_next, z_sck_next, z_mosi_next;
    (* anyseq *) reg [2:0] z_late;
    reg        z_csn = 1'b1, z_sck = 1'b0, z_mosi = 1'b0;   // what the host puts on the lines
    reg  [2:0] z_csn_for = 3'd7, z_sck_for = 3'd7, z_mosi_for = 3'd7;           // clocks since the last change
    wire       z_rises = z_sck_next && !z_sck;
    always @* begin
        if (z_sck_next != z_sck) assume (z_sck_for + 1 >= HALF);
        if (z_rises) assume (!z_csn && !z_csn_next);
        if (z_rises && BEFORE == 1) assume (z_mosi_next == z_mosi);
        if (z_sck && z_sck_for + 1 < AFTER) assume (z_mosi_next == z_mosi && z_csn_next == z_csn);
        if (z_csn_next != z_csn) assume (z_csn_for + 1 >= 2);
        if (!z_csn_next && z_csn) assume (!z_sck && z_sck_for + 1 >= 2);         // mode 0: SCK is low when a transfer starts
        if (z_csn) assume (!z_rises);
    end
    always @(posedge clk) begin
        {z_csn, z_sck, z_mosi} <= {z_csn_next, z_sck_next, z_mosi_next};
        z_csn_for  <= z_csn_next != z_csn ? 3'd0 : z_csn_for + (z_csn_for != 7);
        z_sck_for  <= z_sck_next != z_sck ? 3'd0 : z_sck_for + (z_sck_for != 7);
        z_mosi_for <= z_mosi_next != z_mosi ? 3'd0 : z_mosi_for + (z_mosi_for != 7);
    end

    // In the first clock of a change, the chip sees the old or the new value.
    wire [2:0] z_line = {z_csn, z_sck, z_mosi};
    wire [2:0] z_first = {z_csn_for == 0, z_sck_for == 0, z_mosi_for == 0};
    wire       csn, sck, mosi;
    trw_sync #(.W(3)) u_sync (.clk(clk), .d(z_line ^ (z_first & z_late)), .q({csn, sck, mosi}));

    // trw_spi.v looks for the edges of SCK like this.
    reg  sck_q = 1'b0;
    always @(posedge clk) sck_q <= sck;
    wire z_seen = !csn && sck && !sck_q;

    // Every rise of the host is seen once, in the same transfer, in order and with its own bit.
    reg  [5:0] z_sent = 6'd0, z_got = 6'd0;                 // rises in this transfer: made by the host, seen by the chip
    reg        z_bit = 1'b0;
    reg  [2:0] z_on = 3'd0;
    always @(posedge clk) begin
        if (z_on != 7) z_on <= z_on + 1;                    // until the synchronizer has real values
        if (z_csn && !z_csn_next) z_sent <= 0; else if (z_rises) begin z_sent <= z_sent + 1; z_bit <= z_mosi_next; end
        if (csn) z_got <= 0; else if (z_seen) z_got <= z_got + 1;
    end
    always @* begin
        if (z_on < 4) assume (z_line == 3'b100 && !z_first && z_csn_next);
        else begin
            if (z_seen) assert (z_got + 6'd1 == z_sent && mosi == z_bit);
            // no bit is forgotten: four clocks after the rise at the latest it is in
            if (z_sck_for >= 4 && !z_csn && z_csn_for >= 4) assert (z_got == z_sent);
            if (z_sck_for >= 4) assert (sck == z_sck && sck_q == z_sck);
            if (z_csn_for >= 3) assert (csn == z_csn);
            // MISO: the chip has seen a fall of SCK, and changed MISO, before the host can raise SCK again. In real time this is at
            // most 3 clocks (60 ns) after the fall: only a change right at a clock edge is seen late, and then it is a full clock to
            // the next one. At clk/8 this leaves 20 ns for the delays of the pads and of the host.
            if (!z_sck && z_sck_for >= MISO_IN) assert (!sck_q);
        end
    end
endmodule
