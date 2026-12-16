// Fabric producer register (ARCHITECTURE.md §4.2, §14 F3, F4, F6): {valid, seq, tag, data}.
// Used for the pin units' RX halves and HOST_IN; each lane keeps its O0/O1 producer registers inside
// trw_lane (same rules).
//
// Timing contract:
// Default depth 1:
//   - `free` (F3) is combinational from registered state only: `!valid`, or `all_taken`, which the
//     fabric computes from its ports' registers. Takes made in the same clock do not count.
//   - `load` = `load_req && free`: the token `tok_in` is loaded at the edge (seq toggles, valid := 1).
//     A request while not free is ignored here; the owner decides what that means (a pin RX half
//     discards the token and sets OVERRUN, §4.5; HOST_IN reports busy to the host).
//   - `valid` stays set until the next load (F6).
// Opt-in extra registered slot: `free` means ingress capacity; `load` is only head publication.
`default_nettype none
`include "trw_assert.vh"

module trw_chan_prod #(
    parameter EXTRA_SLOT = 0
) (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        load_req,
    input  wire [17:0] tok_in,      // {tag, data}
    input  wire        all_taken,   // §4.4 release term, from the fabric
    output wire        free,
    output wire        load,        // to the fabric: a load at this edge (tap drop counting, F4)
    output reg         valid,
    output reg         seq,
    output reg  [17:0] tok
);
    generate
        if (EXTRA_SLOT == 0) begin : g_depth1
            assign free = !valid || all_taken;
            assign load = load_req && free;

            always @(posedge clk) begin
                if (!rst_n) begin
                    valid <= 1'b0;
                    seq   <= 1'b0;
                    tok   <= 18'd0;
                end else if (load) begin
                    valid <= 1'b1;
                    seq   <= !seq;
                    tok   <= tok_in;
                end
            end
            `TRW_ASSERT(!(load && !free), "a producer loads while full (F3)")
        end else begin : g_depth2
            // Tail is invisible to the fabric until head publication. All
            // admissions use pre-edge occupancy, even when promoting a tail.
            reg        tail_valid;
            reg [17:0] tail_tok;
            wire head_release = !valid || all_taken;
            wire accept_in = load_req && free;
            wire promote = tail_valid && head_release;
            wire publish_direct = accept_in && head_release;
            wire enqueue = accept_in && !head_release;

            assign free = !tail_valid;
            // F4 sees ONLY head changes; queueing must not count a tap miss.
            assign load = promote || publish_direct;

            always @(posedge clk) begin
                if (!rst_n) begin
                    valid      <= 1'b0;
                    seq        <= 1'b0;
                    tok        <= 18'd0;
                    tail_valid <= 1'b0;
                    tail_tok   <= 18'd0;
                end else begin
                    if (load) begin
                        valid <= 1'b1;
                        seq   <= !seq;
                        tok   <= promote ? tail_tok : tok_in;
                    end
                    if (promote)
                        tail_valid <= 1'b0;
                    else if (enqueue) begin
                        tail_valid <= 1'b1;
                        tail_tok   <= tok_in;
                    end
                end
            end
            `TRW_ASSERT(!tail_valid || valid, "staged producer has tail without head")
            `TRW_ASSERT(!(promote && accept_in), "staged producer accepts while full")
        end
    endgenerate
endmodule
