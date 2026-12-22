`include "trw_defs.vh"
// D-199: arbitrary identical own programs and explicit shared boundary inputs.
// Peer behavior is abstracted at those boundaries; this is not SRAM protection.
module lane_isolation_boundary(input wire clk);
    reg initialized=0;
    always @(posedge clk) initialized<=1;
    wire rst_n=initialized;
    (* anyconst *) reg [12*`TRW_SLOT_BITS-1:0] program_words;
    (* anyconst *) reg [63:0] constants;
    (* anyseq *) reg run,step,host_we;
    (* anyseq *) reg [2:0] host_sel;
    (* anyseq *) reg [15:0] host_data,mem_data,peer_mem;
    (* anyseq *) reg [1:0] available,release_mask,peer_available,peer_release;
    (* anyseq *) reg [35:0] heads,peer_heads;
    reg [15:0] time_now=0;
    always @(posedge clk) time_now<=time_now+1'b1;
`ifdef ISO_DIFFERENT_MEMORY
    `include "memory_fixture.vh"
    // A concrete CALL program makes the shared-entry-table counterexample
    // fast to find; the positive arbitrary-program proof is not restricted.
    always @(posedge clk) begin
        assume(program_words==`ISO_MEMORY_PROGRAM);
        assume(run && !step && !host_we);
        assume(mem_data==16'd32);
        assume(peer_mem==16'd33);
    end
`endif
    wire [1:0] second_available;
    wire [35:0] second_heads;
    wire [1:0] second_release;
    wire [15:0] second_memory;
`ifdef ISO_DIFFERENT_INPUT
    assign second_available=peer_available;
    assign second_heads=peer_heads;
`else
    assign second_available=available;
    assign second_heads=heads;
`endif
`ifdef ISO_DIFFERENT_RELEASE
    assign second_release=peer_release;
`else
    assign second_release=release_mask;
`endif
`ifdef ISO_DIFFERENT_MEMORY
    assign second_memory=peer_mem;
`else
    assign second_memory=mem_data;
`endif
    localparam OBS_BITS=64+4+4+3+2+2+36+2+2+1+1+9+16;
    wire [OBS_BITS-1:0] observation[0:1];
    wire [1:0] sequences[0:1];
    wire [1:0] output_valid[0:1];
    wire [511:0] internal_state[0:1];
    genvar i;
    generate for(i=0;i<2;i=i+1) begin
        wire [63:0] regs;
        wire [3:0] state,flags;
        wire [2:0] pending;
        wire [1:0] valid,seq,load,take;
        wire [35:0] tokens;
        wire mem_en,mem_we;
        wire [8:0] address;
        wire [15:0] wdata;
        trw_lane lane(.clk(clk),.rst_n(rst_n),.run(run),.step(step),
            .slots(program_words),.k(constants),.time_now(time_now),
            .in_avail(i==0?available:second_available),.in_head(i==0?heads:second_heads),
            .in_take(take),.out_all_taken(i==0?release_mask:second_release),
            .out_valid(valid),.out_seq(seq),.out_tok(tokens),.out_load(load),
            .my_slot(time_now[1:0]==0),.mem_rdata(i==0?mem_data:second_memory),
            .mem_en(mem_en),.mem_we(mem_we),.mem_addr(address),.mem_wdata(wdata),
            .host_we(host_we),.host_sel(host_sel),.host_wdata(host_data),
            .dbg_regs(regs),.dbg_state(state),.dbg_flags(flags),.dbg_pend(pending),
            .dbg_rpc(),.dbg_rir_valid(),.dbg_rir(),.dbg_rz(),
            .verification_state(internal_state[i]));
        assign observation[i]={regs,state,flags,pending,valid,seq,tokens,load,take,
            mem_en,mem_en&&mem_we,mem_en?address:9'd0,mem_en&&mem_we?wdata:16'd0};
        assign sequences[i]=seq;
        assign output_valid[i]=valid;
    end endgenerate
    reg past_valid=0;
    always @(posedge clk) begin
        past_valid<=1;
        if(past_valid && $past(rst_n)) begin
            assume((($past(release_mask)&~(sequences[0]^$past(sequences[0])))&~release_mask)==0);
            assume((($past(second_release)&~(sequences[1]^$past(sequences[1])))&~second_release)==0);
        end
        if(rst_n) begin
`ifdef ISO_USE_PROVED_INVARIANT
            assume(internal_state[0]==internal_state[1]);
`endif
            assert(observation[0]==observation[1]);
`ifndef ISO_DIFFERENT_INPUT
`ifndef ISO_DIFFERENT_RELEASE
`ifndef ISO_DIFFERENT_MEMORY
            assert(internal_state[0]==internal_state[1]);
`endif
`endif
`endif
            cover(output_valid[0][0] && peer_mem!=mem_data);
        end
    end
endmodule
