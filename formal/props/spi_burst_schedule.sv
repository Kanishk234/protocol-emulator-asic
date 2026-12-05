// Proof-only timer refinement for the two-byte SPI harness.
// Native RTL and allowed input publication clocks remain unchanged.
module spi_burst_schedule(input wire clk);
    (* anyseq *) reg run;
    reg [5:0] reference_clock = 0;
    reg [3:0] reduced_clock = 0;
    always @(posedge clk) if (run) begin
        if (reference_clock != 63) reference_clock <= reference_clock + 1'b1;
        if (reduced_clock != 15) reduced_clock <= reduced_clock + 1'b1;
    end
    wire first_reference = reference_clock == 2;
    wire second_reference = reference_clock == 12;
    wire first_reduced = reduced_clock == 2;
    wire second_reduced = reduced_clock == 12;
    always @(posedge clk) begin
        assert(first_reference == first_reduced);
        assert(second_reference == second_reduced);
        cover(run && first_reference);
        cover(run && second_reference);
    end
endmodule
