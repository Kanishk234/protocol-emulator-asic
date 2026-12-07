`include "trw_defs.vh"
// First-address command-availability boundary only. U0 TX is not fed until
// after this proof ends; ACK waveform, later memory traffic and recovery are
// separate obligations. The L1 CTRL boundary is justified by the native lemma.
module i2c_first_address(input wire clk);
    reg [3:0] boot=0;
    always @(posedge clk) if(boot!=15) boot<=boot+1'b1;
    // Hold reset through synchronizer/edge-history startup, then load the
    // compiled register image while the lane remains halted.
    wire rst_n=boot>=4;
    reg done=0;
    wire active=boot>=10;
    wire running=active && !done;
    reg [15:0] tnow=0;
    always @(posedge clk) if(!rst_n) tnow<=0; else tnow<=tnow+1'b1;
    (* anyconst *) reg [7:0] address;
    (* anyseq *) reg advance;
`ifdef TRW_FIRST_ADDRESS_WITNESS
    always @(posedge clk) assume(advance);
`endif
    reg [1:0] phase=0;
    reg [5:0] age=0;
    reg [2:0] bit_index=0;
    // Let the firmware's internal guard finish before external data clocks.
    // Safety permits arbitrarily longer idle, START-hold and bit phases.
    wire [5:0] limit=phase==1 ? 6'd39 : 6'd3;
    wire raw_scl=phase!=2;
    wire raw_sda=phase==0 ? 1'b1 : phase==1 ? 1'b0 : address[7-bit_index];
    reg byte_finished=0;
    always @(posedge clk) begin
        if(!active) begin phase<=0; age<=0; bit_index<=0; byte_finished<=0; end
        else if(!done) begin
            if(age<limit) age<=age+1'b1;
            if(advance && age>=limit && !byte_finished) begin
                age<=0;
                case(phase)
                    0: phase<=1;
                    1: phase<=2;
                    2: phase<=3;
                    3: if(bit_index==7) byte_finished<=1;
                       else begin bit_index<=bit_index+1'b1; phase<=2; end
                endcase
            end
        end
    end
    wire [1:0] synced;
    trw_sync #(.W(2)) synchronize(.clk(clk),.d({raw_scl,raw_sda}),.q(synced));
    wire guard_level,guard_oe,guard_late;
    wire [39:0] guard_state;
    wire [16:0] guard_cursor;
    reg guard_seen=0;
    reg [4:0] guard_age=0;
    reg [3:0] guard_lows=0;
    always @(posedge clk) if(!active) begin
        guard_seen<=0; guard_age<=0; guard_lows<=0;
    end else if(running) begin
        if(guard_take) guard_age<=1;
        else if(guard_age!=0 && guard_age<20) guard_age<=guard_age+1'b1;
        if(!guard_level && guard_lows!=15) guard_lows<=guard_lows+1'b1;
        if(guard_age==0) assert(!guard_state[5] && guard_state[14:6]==0 && guard_level);
        else if(guard_age<20) begin
            assert(guard_state[5]);
            assert(guard_state[14:6]==((6'd20-guard_age)>>1));
            assert(guard_state[4]==!guard_age[0]);
            assert(guard_state[3]==(guard_age==1));
            assert(guard_level==(guard_age<=2 || !guard_age[0]));
        end else begin
            assert(!guard_state[5] && guard_state[14:6]==0 && guard_level);
            assert(guard_lows==9);
        end
        assert(guard_lows==(guard_age<2 ? 0 : ((guard_age-2)>>1)));
        assert(guard_seen==(guard_age!=0));
        assert(guard_went_low==(guard_age>=4));
        // Zero-delay integer-period traffic cannot accumulate fractional or
        // prescaler debt. Before the first command the cursor is nonnegative.
        assert(guard_cursor[15:0]==0);
        if(!guard_seen) assert(!guard_cursor[16]);
        assert(guard_state[39:15]==0); // fixed period=2 has zero fractional debt
        assert(guard_state[14:6]<=9);
        assert(guard_state[2:0]==0 && guard_oe); // no pending, stretch or WAIT
        if(guard_take) begin
            assert(!guard_seen);
            assert(heads[107:90]=={`TRW_TAG_CTRL,16'h3009});
            guard_seen<=1;
        end
    end
    // uo7 is direct driven feedback. Static ownership is checked by the runner;
    // this harness does not instantiate the pad owner mux.
    wire [23:0] pads={6'd0,synced,guard_level,15'd0};
    wire rx_request,rx_free,rx_load,rx_valid,rx_seq,rx_late,rx_overrun;
    wire [1:0] rx_tag;
    wire [15:0] rx_data;
    wire [17:0] rx_token;
    wire [22:0] observed_frame;
    wire [29:0] observed_tx;
    trw_pin_unit #(.FULL(1),.USE_MERGED_LEVEL(1),.USE_LEVEL_CACHE(1),
                  .USE_SAMPLE_DELTA(1),.USE_BITSYNC_ACTIVE(1)) receiver(
        .clk(clk),.rst_n(rst_n),.restart(1'b0),.live(running),
        .idle_next(1'b1),.cfg(@RX_CFG@),.sample_delta(25'd0),
        .carrier_active(1'b0),.bitsync_active(1'b0),.bitsync_next(1'b0),
        .pads(pads),.tx_avail(1'b0),.tx_tag(2'd0),.tx_data(16'd0),.tx_take(),
        .rx_free(rx_free),.rx_load(rx_request),.rx_tag(rx_tag),.rx_data(rx_data),
        .a_out(),.a_oe(),.n_out(),.n_oe(),.late(rx_late),.overrun(rx_overrun),
        .clr_late(1'b0),.clr_overrun(1'b0),.formal_frame(observed_frame),.formal_tx(observed_tx));
    wire [8:0] available,released;
    wire [161:0] heads;
    wire [89:0] port_states;
    wire [8:0] port_last;
    wire [8:0] port_decode;
    // Proved payload abstraction: producer control is payload-independent,
    // ports inspect only tags, and L0 ignores these EVENT timestamp bits.
    // Raw receiver DATA/polarity are checked before this projection below.
    wire [15:0] projected_rx_data=rx_tag==`TRW_TAG_EVENT ? {rx_data[15],15'd0} : rx_data;
    wire [1:0] lane_valid,lane_seq,lane_load,lane_take;
    wire [35:0] lane_token;
    wire memory;
    wire [3:0] lane_state,lane_flags;
    wire [2:0] lane_pending;
    wire [25:0] lane_action;
    wire [7:0] lane_pipeline;
    wire [15:0] lane_operand;
    wire [1:0] lane_operand_tag;
    wire lane_rir;
    wire guard_take;
    wire memory_take=running && available[3] && heads[71:70]==`TRW_TAG_CTRL;
    trw_fabric fabric(.clk(clk),.rst_n(rst_n),
        .p_valid({3'd0,lane_valid,3'd0,rx_valid}),
        .p_seq({3'd0,lane_seq,3'd0,rx_seq}),
        .p_load({3'd0,lane_load,3'd0,rx_load}),
        .p_tok({54'd0,lane_token,54'd0,rx_token}),
        .take({3'd0,guard_take,1'b0,memory_take,1'b0,lane_take}),
        .avail(available),.head(heads),.all_taken(released),
        .cfg_we(@CFG_WE@),.cfg_en(1'b1),.cfg_tap(1'b0),
        .cfg_sel(@CFG_SEL@),.cfg_accept(@CFG_ACCEPT@),
        .clr_dropped(9'd0),.port_state(port_states),.dropped(),.formal_last(port_last),.formal_decode(port_decode));
    trw_chan_prod source(.clk(clk),.rst_n(rst_n),.load_req(rx_request),
        .tok_in({rx_tag,projected_rx_data}),.all_taken(released[0]),.free(rx_free),
        .load(rx_load),.valid(rx_valid),.seq(rx_seq),.tok(rx_token));
    reg [`TRW_SLOT_BITS-1:0] image[0:11];
    reg [15:0] regs[0:3],constants[0:3];
    initial begin
        $readmemh("slots.hex",image);
        $readmemh("regs.hex",regs);
        $readmemh("k.hex",constants);
    end
    // Initialized ROMs are stable native state. Induction must prove their
    // compiled values too; initialization alone constrains only the base case.
    always @(posedge clk) begin
@IMAGE_INVARIANTS@
    end
    wire [12*`TRW_SLOT_BITS-1:0] slots;
    genvar i;
    generate for(i=0;i<12;i=i+1) begin
        assign slots[i*`TRW_SLOT_BITS +: `TRW_SLOT_BITS]=image[i];
    end endgenerate
    trw_lane lane(.clk(clk),.rst_n(rst_n),.run(running),.step(1'b0),
        .slots(slots),.k({constants[3],constants[2],constants[1],constants[0]}),
        .time_now(tnow),.in_avail(available[1:0]),.in_head(heads[35:0]),
        .in_take(lane_take),.out_all_taken(released[5:4]),
        .out_valid(lane_valid),.out_seq(lane_seq),.out_load(lane_load),.out_tok(lane_token),
        .my_slot(tnow[1:0]==0),.mem_rdata(16'd0),.mem_en(memory),.mem_we(),
        .mem_addr(),.mem_wdata(),.host_we(boot>=4 && boot<=7),
        .host_sel(boot-4'd4),.host_wdata(regs[(boot-4'd4)&3]),
        .dbg_regs(),.dbg_state(lane_state),.dbg_flags(lane_flags),.dbg_pend(lane_pending),.dbg_rpc(),
        .dbg_rir_valid(lane_rir),.dbg_rir(),.dbg_rz(),.formal_action(lane_action),
        .formal_pipeline(lane_pipeline),.formal_operand(lane_operand),.formal_tag(lane_operand_tag));
@GUARD@
    reg prior_running=0;
    reg [1:0] prior_released=0,prior_lane_seq=0;
    always @(posedge clk) begin
        prior_running<=running;
        prior_released<=released[5:4];
        prior_lane_seq<=lane_seq;
        if(running && prior_running) begin
            if(lane_seq[0]==prior_lane_seq[0]) assert(!prior_released[0] || released[4]);
            if(lane_seq[1]==prior_lane_seq[1]) assert(!prior_released[1] || released[5]);
        end
    end
    reg previous_scl=1,previous_sda=1;
    wire sample=raw_scl && !previous_scl;
    wire start=raw_scl && previous_scl && previous_sda && !raw_sda;
    wire complete=sample && bit_index==7;
    reg [4:0] start_age=0;
    always @(posedge clk) if(!active) start_age<=0;
    else if(running) begin
        if(start) start_age<=1;
        else if(start_age!=0 && start_age!=31) start_age<=start_age+1'b1;
        if(start_age<=5) assert(guard_age==0);
        else if(start_age<25) assert(guard_age==start_age-5);
        else assert(guard_age==20);
        if(start_age==5) assert(guard_take);
        if(start_age<=3) assert(lane_state==0);
        if(start_age>=4 && response_age<=3) assert(lane_state==1);
        if(response_age==4 || response_age==5) assert(lane_state==2);
        if(response_age==5) assert(lane_flags[0]==want && !lane_pending[0]);
        if(response_age==6) assert(lane_state==(want ? 3 : 0));
        if(response_age>=7 && !want) assert(lane_state==0);
    end
    reg [3:0] count=0;
    reg [7:0] assembled=0;
    reg ack_phase=0;
    reg [21:0] frame1=0,frame2=0;
    always @(posedge clk) begin
        frame1<={ack_phase,1'b0,count,8'd0,assembled};
        frame2<=frame1;
        if(!active) begin count<=0; assembled<=0; ack_phase<=0; end
        else if(!done && sample) begin
            if(count==7) begin count<=0; assembled<=0; ack_phase<=1; end
            else begin count<=count+1'b1; assembled<={assembled[6:0],raw_sda}; end
        end
        if(running) begin
            assert(phase<=3 && age<=limit);
            if(phase<=1) assert(bit_index==0 && count==0 && assembled==0 && !ack_phase);
            if(byte_finished) assert(phase==3 && bit_index==7);
            if(phase==2 || (phase==3 && age==0 && !byte_finished)) begin
                assert(count==bit_index && !ack_phase);
            end
            if(phase==3 && (age!=0 || byte_finished)) begin
                assert(count==(bit_index==7 ? 0 : bit_index+1'b1));
                assert(ack_phase==(bit_index==7));
            end
            assert(count<=7 && (assembled>>count)==0);
            assert(assembled==(count==0 ? 8'd0 : address>>(8-count)));
            assert(observed_tx==0); // no U0 command is supplied in this prefix
            assert(!observed_frame[22]);
            assert(observed_frame[21:0]==frame2);
        end
    end
    // Complete observable prefix refinements. Every relationship is asserted
    // over native state; no favorable pipeline, queue or release is assumed.
    wire ack_stage=want && response_age==6;
    wire drop_stage=!want && response_age==6;
    wire direction_stage=want && response_age==7;
    always @(posedge clk) if(running) begin
        assert(port_states==@PORT_STATES@);
        assert(&port_decode);
        if(phase==0) assert(start_age==0 && response_age==0);
        if(phase==1) assert(start_age==(age<31 ? age : 31) && response_age==0);
        if(phase>=2) assert(start_age==31);
        if(phase!=3 || bit_index!=7) assert(response_age==0);
        if(phase==3 && bit_index==7 && !byte_finished) assert(age==(response_age<3 ? response_age : 3));
        if(byte_finished) assert(response_age>=4);
        assert(!lane_flags[3] && !lane_rir);
        assert(lane_pipeline[6:5]==0 && lane_pipeline[2:0]==0);
        assert(lane_pipeline[4:3]==lane_load);
        assert(lane_pipeline[7]==(start_age==4 || response_age==4 || response_age==6 || direction_stage));
        if(lane_pipeline[7]) begin
            assert(lane_action==(start_age==4 ? @ACTION_START@ : response_age==4 ? @ACTION_COMPARE@ :
                ack_stage ? @ACTION_ACK@ : drop_stage ? @ACTION_DROP@ : @ACTION_DIRECTION@));
            assert(lane_operand==(start_age==4 ? 16'd0 : {8'd0,address}));
            assert(lane_operand_tag==(start_age==4 ? `TRW_TAG_EVENT : `TRW_TAG_DATA));
        end
        assert(lane_pending==(response_age==4 ? 3'd1 : direction_stage ? 3'd2 : 3'd0));
        assert(rx_valid==(start_age>=3));
        assert(rx_seq==(start_age>=3 && response_age<3));
        assert(port_last[0]==(start_age>=4 && (response_age==0 || response_age<(want ? 7 : 6))));
        assert(port_last[3]==(start_age>=6));
        assert(port_last[5]==(start_age>=6));
        assert(port_last[8:6]==0 && port_last[4:1]=={1'b0,(start_age>=6),2'd0});
        assert(lane_valid[0]==(want && response_age>=7));
        assert(lane_seq[0]==(want && response_age>=7));
        assert(lane_valid[1]==(start_age>=5));
        assert(lane_seq[1]==(start_age>=5));
        if(lane_valid[1]) assert(lane_token[35:18]=={`TRW_TAG_CTRL,16'h3009});
        assert(publications==(response_age>=4 ? 2 : start_age>=4 ? 1 : 0));
        assert(seen_byte==(response_age>=4));
    end
    reg [2:0] due=0;
    reg [2:0] start_due=0;
    reg previous_seq=0,guard_went_low=0,seen_byte=0;
    reg [1:0] publications=0;
    reg [3:0] response_age=0;
    wire want=(address & 8'hFE)==@ADDRESS@;
    always @(posedge clk) begin
        previous_scl<=raw_scl; previous_sda<=raw_sda;
        previous_seq<=rx_seq;
        if(!active) begin
            due<=0; start_due<=0; publications<=0; seen_byte<=0;
            guard_went_low<=0; response_age<=0; done<=0;
        end
        else if(!done) begin
            due<={due[1:0],start || complete};
            start_due<={start_due[1:0],start};
            assert((rx_seq!=previous_seq)==due[2]);
            assert(!rx_late && !rx_overrun && !guard_late);
            assert(rx_request==due[1]);
            if(rx_request) begin
                assert(rx_free);
                if(start_due[1]) assert(rx_tag==`TRW_TAG_EVENT && !rx_data[15]);
                else assert(rx_tag==`TRW_TAG_DATA && rx_data=={8'd0,address});
            end
            if(!guard_level) guard_went_low<=1;
            if(phase>=2) assert(guard_level && guard_oe && guard_went_low);
            if(due[2]) begin
                publications<=publications+1'b1;
                assert(rx_valid);
                if(start_due[2]) begin
                    assert(publications==0);
                    assert(rx_token[17:16]==`TRW_TAG_EVENT && !rx_token[15]);
                end else begin
                    assert(publications==1);
                    assert(rx_token=={`TRW_TAG_DATA,8'd0,address});
                    seen_byte<=1;
                end
            end
            // Assert the proved CTRL-only reduction's premise up to this
            // observer edge. No claim is made about an already selected EXEC
            // or direction DATA after done becomes true.
            assert(!available[2] && !memory);
            if(available[3]) assert(heads[71:70]==`TRW_TAG_CTRL);
            if(complete) response_age<=1;
            else if(response_age!=0 && response_age<15) response_age<=response_age+1'b1;
            if(want && response_age==9) assert(available[4]);
            if(available[4]) begin
                assert(want && seen_byte && publications==2);
                assert(heads[89:72]=={`TRW_TAG_DATA,16'd0});
                assert(response_age>0 && response_age<=9);
                assert(guard_level && guard_went_low);
                done<=1;
            end
            if(!want) begin
                assert(!available[4]);
                if(response_age==10) done<=1;
            end
        end
        cover(done && want && address==@ADDRESS@);
        cover(done && want && address==(@ADDRESS@ | 8'd1));
        cover(done && !want && publications==2);
    end
endmodule
