// Isolated boardless SRAM prefetch/codec. No production integration or reset-
// durable custody claim. Observed counters must come from a validated exclusive
// release observer; bind and session ticket fencing are external obligations.
// One accepted read grant at an edge; returned word sampled at next posedge.
module autonomous_prefetch #(
    parameter integer IDLE_LIMIT=960,
    parameter integer AGE_LIMIT=12000
)(
    input wire clk,rst_n,enable,bind_valid,
    input wire [15:0] bind_epoch,bind_committed,bind_released,
    input wire [15:0] bind_read_ticket,bind_ack_ticket,
    input wire bind_cold,
    input wire [15:0] epoch,committed,released,
    input wire overrun,lease_claim,lease_abort,confirm_taken,
    output wire rd_req, output wire [8:0] rd_addr,
    input wire rd_grant,input wire [15:0] rd_data,
    output wire stage_valid,ready, output reg fault,
    output reg [15:0] stage_epoch,stage_start,stage_end,
    output reg [15:0] stage_read_ticket,stage_ack_ticket,
    output reg [5:0] capacity,response_bytes,
    output reg [263:0] staged_response,
    output reg [47:0] expected_ack,
    output reg [39:0] staged_footer
);
    localparam [2:0] EMPTY=0,GATHER=1,CODEC=2,READY=3,HELD=4;
    reg active;
    reg [2:0] state;
    reg cold;
    reg [15:0] bound_epoch,seen_committed,seen_released;
    reg [15:0] next_read_ticket,next_ack_ticket;
    // Per-position publication clocks avoid resetting oldest age on arrival
    // or partial release. The explicit half-range watchdog prevents modulo
    // age ambiguity. Pre-bind history is unknown, so starts at bind tick 0.
    reg [15:0] tick,last_commit;
    reg [15:0] publication_tick[0:127];
    reg [5:0] count,word_idx,payload_bytes;
    reg outstanding;
    reg [239:0] payload;
    reg [5:0] codec_idx;
    reg [15:0] crc,ack_crc,footer_crc;
    integer i;

    function automatic [15:0] crc_byte(input [15:0] prior,input [7:0] value);
        reg [15:0] x;
        integer bit_idx;
        begin
            x=prior^{value,8'h00};
            for(bit_idx=0;bit_idx<8;bit_idx=bit_idx+1)
                x=x[15] ? (x<<1)^16'h1021 : x<<1;
            crc_byte=x;
        end
    endfunction
    function automatic [7:0] context_byte(input [5:0] k,input [15:0] ep,st,ticket,input [5:0] cap);
        begin
            case(k)
                0:context_byte=ep[15:8]; 1:context_byte=ep[7:0];
                2:context_byte=st[15:8];3:context_byte=st[7:0];
                4:context_byte=ticket[15:8];5:context_byte=ticket[7:0];
                6:context_byte={2'b00,cap};
                default:context_byte=0;
            endcase
        end
    endfunction

    wire [15:0] backlog=committed-released;
    wire [5:0] desired_capacity=cold?6'd15:6'd24;
    wire [5:0] chosen_count=backlog>={10'b0,desired_capacity}?desired_capacity:backlog[5:0];
    wire [5:0] chosen_payload_bytes=cold?6'd19:6'd30;
    wire new_oldest=(committed!=seen_committed&&released==seen_committed);
    wire [15:0] oldest_age=new_oldest?16'd0:tick-publication_tick[released[6:0]];
    wire [15:0] idle_age=tick-last_commit;
    wire metadata_bad=epoch!=bound_epoch||committed<released||backlog>16'd128||
        committed<seen_committed||(committed!=seen_committed&&committed!=seen_committed+16'd1)||
        released<seen_released||(released!=seen_released&&(state!=HELD||released!=stage_end));
    wire age_bad=(committed!=released)&&(oldest_age>=16'h7fff);
    wire protocol_bad=lease_abort||(lease_claim&&state!=READY)||
        (confirm_taken&&(state!=HELD||released!=stage_end))||
        (rd_grant&&!rd_req);
    wire valid_base=enable&&active&&!fault&&!overrun&&!metadata_bad&&!age_bad&&!bind_valid;
    assign stage_valid=valid_base&&(state==READY||state==HELD);
    assign ready=stage_valid&&state==READY;
    assign rd_req=valid_base&&state==GATHER&&!outstanding&&word_idx<count;
    wire [6:0] ring_pos=stage_start[6:0]+word_idx;
    assign rd_addr=9'd32+{2'b00,ring_pos};

    reg [7:0] response_crc_byte,ack_crc_byte,footer_crc_byte;
    always @* begin
        response_crc_byte=0;ack_crc_byte=0;footer_crc_byte=0;
        if(codec_idx<7) begin
            response_crc_byte=context_byte(codec_idx,stage_epoch,stage_start,stage_read_ticket,capacity);ack_crc_byte=context_byte(codec_idx,stage_epoch,stage_start,stage_read_ticket,capacity);
        end else begin
            if(codec_idx-6'd7<payload_bytes)
                response_crc_byte=payload[239-({26'd0,codec_idx}-32'd7)*8 -:8];
            else response_crc_byte={2'b10,count};
            case(codec_idx)
                7:ack_crc_byte=stage_end[15:8];8:ack_crc_byte=stage_end[7:0];
                9:ack_crc_byte=stage_ack_ticket[15:8];10:ack_crc_byte=stage_ack_ticket[7:0];
                default:ack_crc_byte=0;
            endcase
        end
        case(codec_idx)
            0:footer_crc_byte=stage_epoch[15:8];1:footer_crc_byte=stage_epoch[7:0];
            2:footer_crc_byte=8'ha2;3:footer_crc_byte=stage_end[15:8];4:footer_crc_byte=stage_end[7:0];
            default:footer_crc_byte=0;
        endcase
    end
    wire [15:0] response_crc_next=crc_byte(crc,response_crc_byte);
    wire [15:0] ack_crc_next=crc_byte(ack_crc,ack_crc_byte);
    wire [15:0] footer_crc_next=crc_byte(footer_crc,footer_crc_byte);

    always @(posedge clk) begin
        if(!rst_n) begin
            active<=0;state<=EMPTY;cold<=1;fault<=0;
            bound_epoch<=0;seen_committed<=0;seen_released<=0;
            next_read_ticket<=0;next_ack_ticket<=0;
            tick<=0;last_commit<=0;
            for(i=0;i<128;i=i+1)publication_tick[i]<=0;
            count<=0;word_idx<=0;payload_bytes<=0;outstanding<=0;payload<=0;codec_idx<=0;
            crc<=16'hffff;ack_crc<=16'hffff;footer_crc<=16'hffff;
            stage_epoch<=0;stage_start<=0;stage_end<=0;stage_read_ticket<=0;stage_ack_ticket<=0;
            capacity<=0;response_bytes<=0;staged_response<=0;expected_ack<=0;staged_footer<=0;
        end else if(fault) begin
            active<=0;outstanding<=0;
        end else if(bind_valid) begin
            if(!enable||active||overrun||lease_claim||lease_abort||confirm_taken||rd_grant||
               bind_epoch==0||bind_read_ticket==0||bind_ack_ticket==0||
               bind_committed<bind_released||bind_committed-bind_released>16'd128)
                fault<=1;
            else begin
                active<=1;state<=EMPTY;cold<=bind_cold;
                bound_epoch<=bind_epoch;seen_committed<=bind_committed;seen_released<=bind_released;
                next_read_ticket<=bind_read_ticket;next_ack_ticket<=bind_ack_ticket;
                tick<=0;last_commit<=0;outstanding<=0;
                for(i=0;i<128;i=i+1)publication_tick[i]<=0;
            end
        end else if(active) begin
            if(!enable||overrun||metadata_bad||age_bad||protocol_bad)
                fault<=1;
            else begin
                tick<=tick+16'd1;
                if(committed!=seen_committed) begin
                    publication_tick[seen_committed[6:0]]<=tick;
                    seen_committed<=committed;
                    last_commit<=tick;
                end
                if(released!=seen_released)seen_released<=released;
                case(state)
                    EMPTY: if(backlog!=0&&
                        (backlog>={10'b0,desired_capacity}||{16'd0,oldest_age}>=AGE_LIMIT||
                            (committed==seen_committed&&{16'd0,idle_age}>=IDLE_LIMIT))) begin
                        stage_epoch<=epoch;stage_start<=released;stage_end<=released+{10'b0,chosen_count};
                        stage_read_ticket<=next_read_ticket;stage_ack_ticket<=next_ack_ticket;
                        capacity<=desired_capacity;payload_bytes<=chosen_payload_bytes;
                        response_bytes<=chosen_payload_bytes+6'd3;
                        count<=chosen_count;word_idx<=0;payload<=0;outstanding<=0;
                        staged_response<=0;expected_ack<=0;staged_footer<=0;
                        state<=GATHER;
                    end
                    GATHER: begin
                        if(outstanding) begin
                            outstanding<=0;
                            if(rd_data[15:10]!=0)fault<=1;
                            else begin
                                payload[239-word_idx*10 -:10]<=rd_data[9:0];
                                if(word_idx+6'd1==count)begin
                                    state<=CODEC;codec_idx<=0;
                                    crc<=16'hffff;ack_crc<=16'hffff;footer_crc<=16'hffff;
                                end
                                word_idx<=word_idx+6'd1;
                            end
                        end else if(rd_grant)outstanding<=1;
                    end
                    CODEC: begin
                        crc<=response_crc_next;
                        if(codec_idx>=7)staged_response[263-({26'd0,codec_idx}-32'd7)*8 -:8]<=response_crc_byte;
                        if(codec_idx<=10)ack_crc<=ack_crc_next;
                        if(codec_idx==10)expected_ack<={stage_end,stage_ack_ticket,ack_crc_next};
                        if(codec_idx<=4)footer_crc<=footer_crc_next;
                        if(codec_idx==4)staged_footer<={8'ha2,stage_end,footer_crc_next};
                        if(codec_idx==payload_bytes+6'd7)begin
                            staged_response[263-({26'd0,payload_bytes}+32'd1)*8 -:16]<=response_crc_next;
                            state<=READY;
                        end else codec_idx<=codec_idx+6'd1;
                    end
                    READY: if(lease_claim)state<=HELD;
                    HELD: if(confirm_taken)begin
                        if(next_read_ticket==16'hffff||next_ack_ticket==16'hffff)fault<=1;
                        else begin
                            next_read_ticket<=next_read_ticket+16'd1;
                            next_ack_ticket<=next_ack_ticket+16'd1;
                            cold<=0;state<=EMPTY;
                        end
                    end
                    default:fault<=1;
                endcase
            end
        end else if(lease_claim||lease_abort||confirm_taken||rd_grant)fault<=1;
    end
endmodule
