`include "trw_defs.vh"
// Relational proof: EVENT timestamp bits are irrelevant to the exact compiled
// L0 program. All other input bits and service/control inputs are shared.
module i2c_event_projection(input wire clk);
    reg [2:0] boot=0;
    always @(posedge clk) if(boot!=7) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    wire active=boot>=6;
    (* anyseq *) reg enable;
    (* anyseq *) reg [1:0] available,released;
    (* anyseq *) reg [35:0] original_heads;
    (* anyseq *) reg [15:0] time_now,mem_rdata;
    wire event0=original_heads[17:16]==`TRW_TAG_EVENT;
    wire [35:0] projected_heads={original_heads[35:18],event0 ?
        {`TRW_TAG_EVENT,original_heads[15],15'd0} : original_heads[17:0]};
    reg [`TRW_SLOT_BITS-1:0] image[0:11];
    reg [15:0] initregs[0:3],constants[0:3];
    initial begin
        $readmemh("slots.hex",image);
        $readmemh("regs.hex",initregs);
        $readmemh("k.hex",constants);
    end
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar i;
    generate for(i=0;i<12;i=i+1) begin
        assign slots[i*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image[i];
    end endgenerate
    wire [1:0] takes[0:1],valid[0:1],seq[0:1],loads[0:1];
    wire [35:0] tokens[0:1];
    wire [63:0] regs[0:1];
    wire [3:0] state[0:1],flags[0:1];
    wire [2:0] pending[0:1];
    wire [1:0] memory,we;
    wire [8:0] addr[0:1];
    wire [15:0] wdata[0:1];
    reg prior_active=0;
    reg [1:0] prior_release=0,prior_seq=0;
    always @(posedge clk) begin
        prior_active<=active;
        prior_release<=released;
        prior_seq<=seq[0];
        // Native blocking-consumer release cannot be revoked without a new
        // producer sequence (static configuration, no reset during service).
        // An unconstrained revocation can invalidate an already reserved EXEC.
        if(active && prior_active) begin
            if(seq[0][0]==prior_seq[0]) assume(!prior_release[0] || released[0]);
            if(seq[0][1]==prior_seq[1]) assume(!prior_release[1] || released[1]);
        end
    end
    generate for(i=0;i<2;i=i+1) begin
        trw_lane lane(.clk(clk),.rst_n(rst_n),.run(active && enable),.step(1'b0),
            .slots(slots),.k({constants[3],constants[2],constants[1],constants[0]}),
            .time_now(time_now),.in_avail(available),
            .in_head(i==0 ? original_heads : projected_heads),.in_take(takes[i]),
            .out_all_taken(released),.out_valid(valid[i]),.out_seq(seq[i]),
            .out_load(loads[i]),.out_tok(tokens[i]),.my_slot(time_now[1:0]==0),
            .mem_rdata(mem_rdata),.mem_en(memory[i]),.mem_we(we[i]),
            .mem_addr(addr[i]),.mem_wdata(wdata[i]),
            .host_we(boot>=1 && boot<=4),.host_sel(boot-1'b1),
            .host_wdata(initregs[(boot-1'b1)&3]),.dbg_regs(regs[i]),
            .dbg_state(state[i]),.dbg_flags(flags[i]),.dbg_pend(pending[i]),
            .dbg_rpc(),.dbg_rir_valid(),.dbg_rir(),.dbg_rz());
    end endgenerate
    always @(posedge clk) if(active) begin
        assert(takes[0]==takes[1]);
        assert(valid[0]==valid[1] && seq[0]==seq[1] && loads[0]==loads[1]);
        assert(tokens[0]==tokens[1]);
        assert(regs[0]==regs[1] && state[0]==state[1]);
        assert(flags[0]==flags[1] && pending[0]==pending[1]);
        assert(memory[0]==memory[1] && we[0]==we[1]);
        if(memory[0]) assert(addr[0]==addr[1] && wdata[0]==wdata[1]);
        cover(event0 && takes[0][0] && original_heads[14:0]!=0 && !original_heads[15]);
        cover(event0 && takes[0][0] && original_heads[14:0]!=0 && original_heads[15]);
    end
endmodule
