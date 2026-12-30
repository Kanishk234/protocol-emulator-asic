// Opt-in one-session compact endpoint. Legacy is the only parser at reset.
// The owner must be an exclusive trusted host whose exact ACK attests durable
// acceptance. A matching CRC is NOT session authentication. No auto-reset/rearm:
// retention loss, source quiescence, fresh epoch, and destructive reset require
// external reconciliation; no port here pretends to prove that contract.
module trw_autonomous_session (
 input wire clk,rst_n,csn,sck,mosi,legacy_csn,legacy_sck,legacy_idle,
 input wire legacy_activity,cfg_write,input wire [15:0] cfg_addr,cfg_data,
 output wire [15:0] status,
 input wire write_valid,write_lane0,input wire [8:0] write_addr,input wire [15:0] write_data,
 input wire overrun,
 output reg active,output wire miso,irq,
 input wire hin_ready,output wire hin_req,output wire [15:0] hin_target,
 output wire rd_req,output wire [8:0] rd_addr,input wire rd_grant,input wire [15:0] rd_data
);
 localparam [15:0] ARM=16'h4c53;
 reg [2:0] cfg_seen,cert_seen;
 reg [15:0] cfg_epoch,cfg_c,cfg_r,cert_epoch,cert_c,cert_r,cfg_read,cfg_ack;
 reg legacy_sck_q;reg [5:0] legacy_bits;
 reg arm_pending,admission_fault,arm_cold;
 wire metadata=write_valid&&(write_addr==160||write_addr==161||write_addr==162);
 wire matching=(&cfg_seen)&&(&cert_seen)&&cfg_epoch!=0&&cert_epoch==cfg_epoch&&cert_c==cfg_c&&cert_r==cfg_r&&cfg_c>=cfg_r&&cfg_c-cfg_r<=128&&cfg_read!=0&&cfg_ack!=0&&cfg_read!=16'hffff&&cfg_ack!=16'hffff;
 wire bind_pulse=arm_pending&&legacy_csn&&legacy_idle&&legacy_bits==40&&matching&&!admission_fault&&!overrun&&!metadata&&!legacy_activity;
 wire bind_bad=arm_pending&&legacy_csn&&(!legacy_idle||legacy_bits!=40||!matching||overrun||admission_fault||metadata||legacy_activity);
 wire session_enable=active||bind_pulse;
 wire stage_valid,pref_ready,pref_fault,observer_ready,observer_confirm,observer_fault,spi_ready,spi_fault,wire_ack,claim,abort_pull,abandon,footer_sent,query_done,unused1,unused2;
 wire [15:0] epoch,committed,released,stage_epoch,stage_start,stage_end,stage_read_ticket,stage_ack_ticket;
 wire [5:0] capacity,response_bytes;
 wire [263:0] response;
 wire [47:0] ack;
 wire [39:0] footer;
 reg [1:0] cs_sync;reg cs_prev,done_seen,pull_closed,receipt_valid;
 reg [39:0] receipt;
 reg [4:0] query_gap;
 wire confirm_taken=active&&pull_closed&&observer_confirm&&cs_sync[1]&&receipt_valid&&receipt==footer;
 wire bad=admission_fault||pref_fault||observer_fault||spi_fault;
 // IRQ is deliberately low on fault. It is never a false success receipt.
 assign irq=active&&!bad&&(cs_sync[1]?(pref_ready&&observer_ready&&spi_ready&&query_gap==0):observer_confirm);
 assign status={12'd0,bad,arm_pending,active,1'b1};
 always @(posedge clk) begin
   if(!rst_n)begin
     active<=0;cfg_seen<=0;cert_seen<=0;cfg_epoch<=0;cfg_c<=0;cfg_r<=0;cert_epoch<=0;cert_c<=0;cert_r<=0;
     arm_pending<=0;admission_fault<=0;arm_cold<=1;cfg_read<=1;cfg_ack<=1;legacy_sck_q<=0;legacy_bits<=0;
     cs_sync<=2'b11;cs_prev<=1;done_seen<=0;pull_closed<=0;receipt_valid<=0;receipt<=0;query_gap<=0;
   end else begin
     legacy_sck_q<=legacy_sck;
     if(legacy_csn)legacy_bits<=0;
     else if(legacy_sck&&!legacy_sck_q&&legacy_bits!=63)legacy_bits<=legacy_bits+1'b1;
     if(metadata)case(write_addr)
       160:begin cert_seen[0]<=1;cert_c<=write_data;end
       161:begin cert_seen[1]<=1;cert_r<=write_data;end
       162:begin cert_seen[2]<=1;cert_epoch<=write_data;end
     endcase
     if(cfg_write)begin
       if(active||arm_pending)begin admission_fault<=1;arm_pending<=0;end
       else case(cfg_addr)
         16'h00f0:begin cfg_seen[0]<=1;cfg_epoch<=cfg_data;end
         16'h00f1:begin cfg_seen[1]<=1;cfg_c<=cfg_data;end
         16'h00f2:begin cfg_seen[2]<=1;cfg_r<=cfg_data;end
         16'h00f4:cfg_read<=cfg_data;
         16'h00f5:cfg_ack<=cfg_data;
         16'h00f3:if((cfg_data==ARM||cfg_data==ARM+16'd1)&&!admission_fault)begin arm_pending<=1;arm_cold<=cfg_data==ARM;end else admission_fault<=1;
         default: admission_fault<=1;
       endcase
     end
     if(arm_pending&&legacy_activity)begin arm_pending<=0;admission_fault<=1;end
     else if(bind_bad)begin arm_pending<=0;admission_fault<=1;end
     else if(bind_pulse)begin active<=1;arm_pending<=0;end
     cs_sync<={cs_sync[0],(!active||csn)};cs_prev<=cs_sync[1];
     if(bind_pulse)receipt_valid<=0;
     if(claim)begin done_seen<=0;pull_closed<=0;end
     if(footer_sent)done_seen<=1;
     if(!cs_prev&&cs_sync[1]&&(done_seen||footer_sent))begin pull_closed<=1;done_seen<=0;end
     if(abandon)pull_closed<=1;
     if(observer_confirm)begin receipt_valid<=1;receipt<=footer;end
     if(confirm_taken)pull_closed<=0;
     if(query_done)query_gap<=16;else if(query_gap!=0)query_gap<=query_gap-1'b1;
   end
 end
 autonomous_prefetch prefetch(
 .clk(clk),.rst_n(rst_n),.enable(session_enable),.bind_valid(bind_pulse),
 .bind_epoch(cfg_epoch),.bind_committed(cfg_c),.bind_released(cfg_r),
 .bind_read_ticket(cfg_read),.bind_ack_ticket(cfg_ack),.bind_cold(arm_cold),
 .epoch(epoch),.committed(committed),.released(released),.overrun(overrun||admission_fault||spi_fault||observer_fault),
 .lease_claim(claim),.lease_abort(abort_pull),.confirm_taken(confirm_taken),
 .rd_req(rd_req),.rd_addr(rd_addr),.rd_grant(rd_grant),.rd_data(rd_data),
 .stage_valid(stage_valid),.ready(pref_ready),.fault(pref_fault),
 .stage_epoch(stage_epoch),.stage_start(stage_start),.stage_end(stage_end),
 .stage_read_ticket(stage_read_ticket),.stage_ack_ticket(stage_ack_ticket),.capacity(capacity),.response_bytes(response_bytes),
 .staged_response(response),.expected_ack(ack),.staged_footer(footer));
 lease_release_observer observer(
 .clk(clk),.rst_n(rst_n),.enable(session_enable),.bind_valid(bind_pulse),
 .bind_epoch(cfg_epoch),.bind_committed(cfg_c),.bind_released(cfg_r),
 .write_valid(write_valid),.write_lane0(write_lane0),.write_addr(write_addr),.write_data(write_data),
 .overrun(overrun||admission_fault||spi_fault||pref_fault),.stage_valid(stage_valid),.stage_epoch(stage_epoch),.stage_start(stage_start),.stage_end(stage_end),
 .lease_claim(claim),.lease_abort(abort_pull),.checked_ack(wire_ack),.host_in_ready(hin_ready),.confirm_taken(confirm_taken),
 .ready(observer_ready),.request_valid(hin_req),.request_data(hin_target),.confirmation(observer_confirm),.fault(observer_fault),
 .epoch(epoch),.committed(committed),.released(released));
 // The only custody attestation crossing the interface is the exact validated
 // six-byte ACK. Host software must only issue it after atomic durable publish.
 leased_spi_query parser(
 .clk(clk),.rst_n(rst_n),.csn(!active||csn),.sck(sck),.mosi(mosi),
 .lease_valid(stage_valid&&!bad),.reclaim_committed(observer_confirm),
 .capacity(capacity),.response_bytes(response_bytes),.staged_response(response),.expected_ack(ack),.staged_footer(footer),
 .receipt_valid(receipt_valid&&!bad),.receipt_frame(receipt),
 .miso(miso),.ack_pulse(wire_ack),.fault(spi_fault),.footer_sent(footer_sent),.ready(spi_ready),
 .pull_claim(claim),.pull_ack(unused1),.pull_footer_sent(unused2),.pull_abort_before_ack(abort_pull),
 .pull_abandoned_after_ack(abandon),.query_done(query_done));
 wire _unused_tickets=&{1'b0,stage_read_ticket,stage_ack_ticket};
endmodule
