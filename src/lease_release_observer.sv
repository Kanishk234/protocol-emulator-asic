// Source-aligned, standalone monitor for uart_rolling_capture.trw.
// Actual SRAM write inputs would be at the macro port, not software reads.
// Trusted bind, profile exclusivity, retained-owner publication, durable reset
// and live HOST_IN arbitration remain external obligations.
module lease_release_observer(
 input wire clk,rst_n,enable,bind_valid,
 input wire [15:0] bind_epoch,bind_committed,bind_released,
 input wire write_valid,write_lane0,
 input wire [8:0] write_addr,
 input wire [15:0] write_data,
 input wire overrun,
 input wire stage_valid,
 input wire [15:0] stage_epoch,stage_start,stage_end,
 input wire lease_claim,lease_abort,checked_ack,host_in_ready,confirm_taken,
 output wire ready,request_valid,
 output wire [15:0] request_data,
 output wire confirmation, output reg fault,
 output reg [15:0] epoch,committed,released
);
 reg active,pending,sent,confirmation_q,held;
 reg [15:0] held_epoch,held_start,held_end;
 reg [15:0] target;
 wire metadata=write_valid&&(write_addr==160||write_addr==161||write_addr==162);
 wire stage_ok=stage_valid&&stage_epoch==epoch&&stage_start==released&&stage_end>stage_start&&
                  stage_end<=committed&&stage_end-stage_start<=24;
 wire metadata_bad=overrun||(metadata&&!write_lane0)||(metadata&&write_addr==162)||
     (metadata&&write_addr==160&&(committed==16'hffff||write_data!=committed+16'd1||committed-released>=128))||
     (metadata&&write_addr==161&&(!pending||!sent||confirmation_q||write_data!=target||write_data<=released||write_data>committed));
 wire base_ready=enable&&active&&!fault&&!held&&!pending&&!confirmation_q&&stage_ok&&!overrun&&!bind_valid;
 wire held_ok=held&&held_epoch==epoch&&held_start==released&&held_end>released&&held_end<=committed;
 wire bad_event_independent=metadata_bad||(lease_claim&&!base_ready)||(lease_abort&&!pending)||
                (checked_ack&&(!held_ok||pending||lease_abort||lease_claim));
 wire bad_event=bad_event_independent||(confirm_taken&&!confirmation_q);
 assign ready=base_ready&&!metadata_bad;
 assign request_valid=enable&&active&&!fault&&pending&&!sent&&!bind_valid&&!bad_event;
 // confirm_taken without a registered confirmation remains a sticky fault,
 // but cannot suppress advertised confirmation because confirmation_q is already false.
 assign confirmation=confirmation_q&&enable&&active&&!fault&&!bind_valid&&!bad_event_independent;
 assign request_data=target;
 always @(posedge clk) begin
   if(!rst_n) begin
     active<=0;pending<=0;sent<=0;confirmation_q<=0;fault<=0;held<=0;held_epoch<=0;held_start<=0;held_end<=0;
     epoch<=0;committed<=0;released<=0;target<=0;
   end else if(fault) begin
     active<=0; // Explicit local fail-stop. No claim of durable custody after reset.
   end else if(!enable) begin
     if(held||pending||confirmation_q)fault<=1;
     active<=0;
   end else if(bind_valid) begin
     if(active||held||pending||confirmation_q||bind_epoch==0||bind_committed<bind_released||
        bind_committed-bind_released>128||metadata||overrun) fault<=1;
     else begin active<=1;epoch<=bind_epoch;committed<=bind_committed;released<=bind_released;end
   end else if(active) begin
     if(bad_event)fault<=1;
     else begin
       if(metadata&&write_addr==160)committed<=write_data;
       if(metadata&&write_addr==161)begin released<=write_data;confirmation_q<=1;end
       if(lease_claim)begin held<=1;held_epoch<=stage_epoch;held_start<=stage_start;held_end<=stage_end;end
       if(checked_ack)begin target<=held_end;pending<=1;sent<=0;end
       if(request_valid&&host_in_ready)sent<=1;
       if(confirm_taken)begin
         if(!confirmation_q)fault<=1;
         else begin confirmation_q<=0;pending<=0;sent<=0;held<=0;end
       end
     end
   end
 end
endmodule
