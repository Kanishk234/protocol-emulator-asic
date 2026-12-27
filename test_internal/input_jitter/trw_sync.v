// Takes the place of src/trw_sync.v in scripts/input_jitter.sh. A real input changes at any moment. If it does so just when the
// chip looks, the first flip-flop may take the old or the new value. So here each change, on each input for itself, arrives after
// 2 clocks or after 3, at random. +verilator+seed+N gives other random numbers.
`default_nettype none

module trw_sync #(
    parameter W = 16
) (
    input  wire         clk,
    input  wire [W-1:0] d,
    output reg  [W-1:0] q
);
    reg [W-1:0] s1, waited;                                 // waited: this change was already missed once
    integer i;
    initial waited = 0;
    always @(posedge clk) begin
        for (i = 0; i < W; i = i + 1)
            if (d[i] !== s1[i] && !waited[i] && $urandom_range(1) == 1) waited[i] <= 1'b1;
            else begin s1[i] <= d[i]; waited[i] <= 1'b0; end
        q <= s1;
    end
endmodule
