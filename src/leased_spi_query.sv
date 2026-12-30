// Isolated Mode-0 SPI pull and exact receipt query. External trusted binding
// owns epoch/session fencing. Receipt must have come from actual release,
// not from a predicted footer. RESET is the only sticky parser-fault clear.
module leased_spi_query (
 input wire clk,rst_n,csn,sck,mosi,
 input wire lease_valid,reclaim_committed,
 input wire [5:0] capacity,response_bytes,
 input wire [263:0] staged_response,
 input wire [47:0] expected_ack,
 input wire [39:0] staged_footer,
 input wire receipt_valid,
 input wire [39:0] receipt_frame,
 output reg miso,ack_pulse,fault,footer_sent,
 output wire ready,
 output reg pull_claim,
 output wire pull_ack,pull_footer_sent,
 output reg pull_abort_before_ack,pull_abandoned_after_ack,query_done
);
 localparam [3:0] CMD=0,RESPONSE=1,ACK=2,WAIT_RELEASE=3,FOOTER=4,DONE=5,BAD=6,QUERY=7;
 reg [1:0] cs_sync,sck_sync,mosi_sync;
 reg sck_q,wait_high,active,consumed;
 reg [2:0] sync_age;
 reg [3:0] state;
 reg [8:0] rx_count,tx_index,total_bits;
 reg [47:0] shift_ack;
 reg [7:0] shift_cmd;
 reg frozen,frozen_lease,frozen_receipt_valid;
 reg claimed,acked,footer_complete,query_complete;
 reg [5:0] frozen_capacity,frozen_bytes;
 wire [8:0] required_bytes=((10*frozen_capacity+7)>>3)+3;
 reg [263:0] frozen_response;
 reg [47:0] frozen_ack;
 reg [39:0] frozen_footer,frozen_receipt;
 wire rise=sck_sync[1]&&!sck_q;
 wire fall=!sck_sync[1]&&sck_q;
 wire [7:0] command_byte={shift_cmd[6:0],mosi_sync[1]};
 assign ready=lease_valid&&!consumed&&!wait_high&&!fault&&cs_sync[1]&&(sync_age==7);
 assign pull_ack=ack_pulse;
 assign pull_footer_sent=footer_sent;
 always @(posedge clk) begin
   if(!rst_n) begin
     cs_sync<=0;sck_sync<=0;mosi_sync<=0;sck_q<=0;sync_age<=0;
     wait_high<=1;active<=0;consumed<=0;state<=CMD;
     rx_count<=0;tx_index<=0;total_bits<=0;shift_ack<=0;shift_cmd<=0;
     miso<=0;ack_pulse<=0;fault<=0;footer_sent<=0;pull_claim<=0;
     pull_abort_before_ack<=0;pull_abandoned_after_ack<=0;query_done<=0;
     frozen<=0;frozen_lease<=0;frozen_receipt_valid<=0;claimed<=0;acked<=0;footer_complete<=0;query_complete<=0;
     frozen_capacity<=0;frozen_bytes<=0;frozen_response<=0;frozen_ack<=0;frozen_footer<=0;frozen_receipt<=0;
   end else begin
     cs_sync<={cs_sync[0],csn};sck_sync<={sck_sync[0],sck};mosi_sync<={mosi_sync[0],mosi};
     sck_q<=sck_sync[1];
     ack_pulse<=0;footer_sent<=0;pull_claim<=0;pull_abort_before_ack<=0;pull_abandoned_after_ack<=0;query_done<=0;
     if(sync_age!=7) sync_age<=sync_age+1'b1;
     else if(cs_sync[1]) begin
       if(active) begin
         if(claimed && !acked) begin pull_abort_before_ack<=1;fault<=1;consumed<=1;end
         else if(claimed && acked && !footer_complete) begin pull_abandoned_after_ack<=1;end
         else if(query_complete && state==DONE) begin query_done<=1;end
         else if(state!=DONE) begin fault<=1;end
       end
       if(!lease_valid && !active) consumed<=0;
       wait_high<=0;active<=0;frozen<=0;state<=CMD;rx_count<=0;tx_index<=0;
       claimed<=0;acked<=0;footer_complete<=0;query_complete<=0;
       shift_cmd<=0;shift_ack<=0;miso<=0;
     end else if(!wait_high) begin
       if(!frozen) begin
         frozen<=1;active<=1;
         frozen_lease<=lease_valid&&!consumed;
         frozen_capacity<=capacity;frozen_bytes<=response_bytes;
         frozen_response<=staged_response;frozen_ack<=expected_ack;
         frozen_receipt<=receipt_frame;frozen_receipt_valid<=receipt_valid;
         if(fault) state<=BAD;
       end else if(claimed&&!lease_valid) begin state<=BAD;fault<=1;consumed<=1;end
       else if(rise) begin
         case(state)
           CMD: begin
             shift_cmd<={shift_cmd[6:0],mosi_sync[1]};
             if(rx_count==7) begin
               rx_count<=0;tx_index<=0;
               if(command_byte==8'hC1) begin
                 if(frozen_receipt_valid) state<=QUERY;
                 else begin state<=BAD;fault<=1;end
               end else if(!frozen_lease||!lease_valid||consumed||command_byte!={2'b01,frozen_capacity}||
                  frozen_capacity==0||frozen_capacity>24||frozen_bytes<4||frozen_bytes>33||{3'd0,frozen_bytes}!=required_bytes) begin
                 state<=BAD;fault<=1;
               end else begin
                 state<=RESPONSE;total_bits<={frozen_bytes,3'b000};claimed<=1;pull_claim<=1;
               end
             end else rx_count<=rx_count+1'b1;
           end
           RESPONSE: begin
             if(mosi_sync[1]) begin state<=BAD;fault<=1;consumed<=1;end
             else if(rx_count+9'd1==total_bits) begin state<=ACK;rx_count<=0;shift_ack<=0;end
             else rx_count<=rx_count+1'b1;
           end
           ACK: begin
             shift_ack<={shift_ack[46:0],mosi_sync[1]};
             if(rx_count==47) begin
               consumed<=1;rx_count<=0;
               if(lease_valid&&{shift_ack[46:0],mosi_sync[1]}==frozen_ack) begin
                 ack_pulse<=1;acked<=1;state<=WAIT_RELEASE;
               end else begin state<=BAD;fault<=1;end
             end else rx_count<=rx_count+1'b1;
           end
           WAIT_RELEASE: begin state<=BAD;fault<=1;end
           FOOTER: begin
             if(mosi_sync[1]) begin state<=BAD;fault<=1;end
             else if(rx_count==39) begin state<=DONE;rx_count<=0;footer_sent<=1;footer_complete<=1;end
             else rx_count<=rx_count+1'b1;
           end
           QUERY: begin
             if(mosi_sync[1]) begin state<=BAD;fault<=1;end
             else if(rx_count==39) begin state<=DONE;rx_count<=0;query_complete<=1;end
             else rx_count<=rx_count+1'b1;
           end
           DONE: begin state<=BAD;fault<=1;end
           default: begin state<=BAD;fault<=1;end
         endcase
       end else if(state==WAIT_RELEASE && reclaim_committed && !sck_sync[1]) begin
         frozen_footer<=staged_footer;miso<=staged_footer[39];tx_index<=1;state<=FOOTER;rx_count<=0;
       end else if(fall) begin
         if(state==RESPONSE&&tx_index<total_bits) begin
           miso<=frozen_response[263-tx_index];tx_index<=tx_index+1'b1;
         end else if(state==FOOTER&&tx_index<40) begin
           miso<=frozen_footer[39-tx_index];tx_index<=tx_index+1'b1;
         end else if(state==QUERY&&tx_index<40) begin
           miso<=frozen_receipt[39-tx_index];tx_index<=tx_index+1'b1;
         end else miso<=0;
       end
     end
   end
 end
 wire _unused_shift=&{1'b0,shift_ack[47],shift_cmd[7]};
endmodule
