`include "trw_defs.vh"
// Digital environment: mode 0, whole bytes, HOST_OUT always drained. Each
// HOST_IN byte precedes its first external sample by at least eight clocks.
// High/low phases are >=2 clocks. Boundaries have >=5 tail + >=5 gap clocks;
// CS may stay active or be released between complete bytes.
// All waits may be unbounded. Partial-byte abort/recovery is not proved.
module spi_transactions(input wire clk);
    reg [2:0] boot=0;
    always @(posedge clk) if (boot!=7) boot<=boot+1'b1;
    wire rst_n=boot!=0;
    wire running=boot>=6;
    localparam [`TRW_PC_BITS-1:0] RX_CFG=@RX_CFG@;
    localparam [`TRW_PC_BITS-1:0] TX_CFG=@TX_CFG@;
    reg [`TRW_SLOT_BITS-1:0] image[0:11];
    reg [15:0] initregs[0:3], constants[0:3];
    initial begin
        $readmemh("slots.hex",image);
        $readmemh("regs.hex",initregs);
        $readmemh("k.hex",constants);
    end
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar i;
    generate for (i=0;i<12;i=i+1) begin
        assign slots[i*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image[i];
    end endgenerate
    (* anyseq *) reg advance, close_cs, mosi;
    (* anyseq *) reg [7:0] next_byte;
    reg [2:0] phase=0;
    reg [3:0] age=0;
    reg [2:0] bit_index=0;
    reg cs=1;
    reg [7:0] value=0;
    wire publish=running && (phase==0 || phase==5) && age>=4 && advance;
    wire raw_sck=phase==2;
    wire [23:0] raw_pads={21'd0,cs,raw_sck,mosi};
    wire [23:0] pads;
    trw_sync #(.W(24)) sync_pads(.clk(clk),.d(raw_pads),.q(pads));
    wire rx_load,rx_free;
    wire [1:0] rx_tag;
    wire [15:0] rx_data;
    wire rx_late,rx_overrun,tx_late,tx_overrun;
    wire [1:0] available,take,loads,valid,seq,producer_free;
    wire [35:0] heads,tokens;
    wire tx_available,tx_take,tx_last;
    wire [17:0] tx_word;
    generate for (i=0;i<2;i=i+1) begin
        wire v,s,l,last;
        wire [17:0] token;
        trw_chan_prod prod(.clk(clk),.rst_n(rst_n),
            .load_req(i==0 ? rx_load : publish),
            .tok_in(i==0 ? {rx_tag,rx_data} : {`TRW_TAG_DATA,8'd0,next_byte}),
            .all_taken(last==s),.free(producer_free[i]),
            .load(l),.valid(v),.seq(s),.tok(token));
        trw_chan_port #(.N(1)) port(.clk(clk),.rst_n(rst_n),.cfg_we(boot==1),
            .cfg_en(1'b1),.cfg_tap(1'b0),.cfg_sel(4'd0),.cfg_accept(4'b1111),
            .clr_dropped(1'b0),.src_valid(v),.src_seq(s),.src_load(l),.src_tok(token),
            .take(take[i]),.avail(available[i]),.head(heads[18*i +: 18]),
            .en(),.tap(),.sel(),.accept(),.blocking(),.last_seq(last),.dropped());
    end endgenerate
    assign rx_free=producer_free[0];
    wire mem_en;
    trw_lane lane(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(slots),.k({constants[3],constants[2],constants[1],constants[0]}),
        .time_now(16'd0),.in_avail(available),.in_head(heads),.in_take(take),
        .out_all_taken({1'b1,tx_last==seq[0]}),.out_valid(valid),.out_seq(seq),
        .out_tok(tokens),.out_load(loads),.my_slot(1'b0),.mem_rdata(16'd0),
        .mem_en(mem_en),.mem_we(),.mem_addr(),.mem_wdata(),
        .host_we(boot>=1 && boot<=5),.host_sel(boot==5 ? 3'd4 : boot-1'b1),
        .host_wdata(boot==5 ? 16'd0 : initregs[(boot-1'b1)&3]),
        .dbg_regs(),.dbg_state(),.dbg_flags(),.dbg_pend(),.dbg_rpc(),
        .dbg_rir_valid(),.dbg_rir(),.dbg_rz());
    trw_chan_port #(.N(1)) tx_port(.clk(clk),.rst_n(rst_n),.cfg_we(boot==1),
        .cfg_en(1'b1),.cfg_tap(1'b0),.cfg_sel(4'd0),.cfg_accept(4'b1111),
        .clr_dropped(1'b0),.src_valid(valid[0]),.src_seq(seq[0]),.src_load(loads[0]),
        .src_tok(tokens[17:0]),.take(tx_take),.avail(tx_available),.head(tx_word),
        .en(),.tap(),.sel(),.accept(),.blocking(),.last_seq(tx_last),.dropped());
    wire tx_out,tx_oe,tx_n,tx_n_oe;
    trw_pin_unit #(.FULL(1),.USE_MERGED_LEVEL(1),.USE_LEVEL_CACHE(1),
        .USE_SAMPLE_DELTA(1),.USE_BITSYNC_ACTIVE(1)) rx_unit(
        .clk(clk),.rst_n(rst_n),.restart(1'b0),.live(running),.idle_next(1'b0),
        .cfg(RX_CFG),.sample_delta(25'd0),.carrier_active(1'b0),
        .bitsync_active(1'b0),.bitsync_next(1'b0),.pads(pads),
        .tx_avail(1'b0),.tx_tag(2'd0),.tx_data(16'd0),.tx_take(),
        .rx_free(rx_free),.rx_load(rx_load),.rx_tag(rx_tag),.rx_data(rx_data),
        .a_out(),.a_oe(),.n_out(),.n_oe(),.late(rx_late),.overrun(rx_overrun),
        .clr_late(1'b0),.clr_overrun(1'b0));
    trw_pin_unit #(.FULL(0),.USE_MERGED_LEVEL(1),.USE_LEVEL_CACHE(1),
        .USE_SAMPLE_DELTA(1),.USE_BITSYNC_ACTIVE(1)) tx_unit(
        .clk(clk),.rst_n(rst_n),.restart(1'b0),.live(running),.idle_next(1'b1),
        .cfg(TX_CFG),.sample_delta(25'd0),.carrier_active(1'b0),
        .bitsync_active(1'b0),.bitsync_next(1'b0),.pads(pads),
        .tx_avail(tx_available),.tx_tag(tx_word[17:16]),.tx_data(tx_word[15:0]),
        .tx_take(tx_take),.rx_free(1'b1),.rx_load(),.rx_tag(),.rx_data(),
        .a_out(tx_out),.a_oe(tx_oe),.n_out(tx_n),.n_oe(tx_n_oe),
        .late(tx_late),.overrun(tx_overrun),.clr_late(1'b0),.clr_overrun(1'b0));
    wire [15:0] pad_out,pad_oe;
    trw_pins #(.NU(4)) owners(.clk(clk),.rst_n(rst_n),.own_we(boot==2),
        .own_waddr(4'd8),.own_wdata(3'd1),.own_raddr(4'd8),.own_q(),
        .a_out({2'd0,tx_out,1'b0}),.a_oe({2'd0,tx_oe,1'b0}),
        .n_out({2'd0,tx_n,1'b0}),.n_oe({2'd0,tx_n_oe,1'b0}),
        .pin_a({5'd31,5'd31,TX_CFG[`TRW_PC_PIN_A_MSB:`TRW_PC_PIN_A_LSB],5'd0}),
        .pin_n({5'd31,5'd31,TX_CFG[`TRW_PC_PIN_N_MSB:`TRW_PC_PIN_N_LSB],5'd31}),
        .pad_out(pad_out),.pad_oe(pad_oe));
    reg saw_continuous=0,saw_deselected=0;
    reg [1:0] completed=0;
    always @(posedge clk) begin
        if (!running) begin phase<=0;age<=0;bit_index<=0;cs<=1;end
        else begin
            assert(!mem_en && !tx_late && !rx_late && !rx_overrun);
            if (age!=15) age<=age+1'b1;
            if (cs && age>=4) assert(!pad_oe[8]);
            if (publish) begin
                assert(producer_free[1]);
                value<=next_byte;cs<=0;phase<=1;age<=0;bit_index<=0;
            end
            if ((phase==1 && age>=7 || phase==3 && age>=1) && advance) begin
                assert(pad_oe[8]);
                assert(pad_out[8]==value[7-bit_index]);
                phase<=2;age<=0;
            end
            if (phase==2 && age>=1 && advance) begin
                phase<=bit_index==7 ? 4 : 3;age<=0;
                if (bit_index!=7) bit_index<=bit_index+1'b1;
            end
            if (phase==4 && age>=4 && advance) begin
                cs<=close_cs;phase<=5;age<=0;
                if (close_cs) saw_deselected<=1;else saw_continuous<=1;
                if (completed!=3) completed<=completed+1'b1;
            end
            cover(completed==3 && saw_continuous && saw_deselected);
            cover(completed==2 && value==8'hA5 && !cs);
        end
    end
endmodule
