`default_nettype none
// General native-flow/checkpoint fixture, separate from production TRIPWIRE.
module trw_pdforge_checkpoint_counter (
    input wire clk,
    input wire rst_n,
    output reg [7:0] count
);
    always @(posedge clk) begin
        if (!rst_n) count <= 8'd0;
        else count <= count + 8'd1;
    end
endmodule
