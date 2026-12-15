module bench #(parameter F=0);
   reg clk=0;
   integer f;
   i2c_first_ack #(.FAULT(F)) dut(clk);
   initial begin
     if (!$value$plusargs("case=%d",f)) $fatal(1);
     dut.advance=1;
     dut.nack=f[0];
     dut.extra_high=f[1];
     dut.other_a_oe=2'b11; dut.other_a_out=2'b01;
     dut.other_n_oe=4'b1111; dut.other_n_out=4'b1100;
     dut.other_pin_a={5'd16,5'd15}; dut.other_pin_n={5'd15,5'd16,5'd15,5'd16};
     repeat (216) begin #5; clk=1; #5; clk=0; end
     $finish;
   end
   always @(posedge clk) $display("ROW %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h",dut.active,dut.tnow,dut.rst_n,dut.done,dut.terminal,dut.post_head,dut.raw_sda,dut.raw_scl,dut.target_oe,dut.pad_enabled,dut.guard_take,dut.command_take,dut.rx_request,dut.rx_load,dut.rx_data,dut.rx_overrun,dut.rx_late,dut.guard_late,dut.lane_take,dut.lane_load,dut.lane_state,dut.lane_valid,dut.lane_seq,dut.forwarded,dut.available,dut.released,dut.port_last,dut.l1_head,dut.memory_take,dut.fabric_take,dut.memory_load,dut.memory_seq,dut.memory_valid,dut.memory_token[17:0],dut.memory_en,dut.memory_we,dut.memory_addr,dut.memory_data,dut.memory_lane.state,dut.memory_lane.rb,dut.memory_lane.regs[31:0],dut.lane_token[17:0],dut.heads[35:18],dut.memory_lane.in_head[35:18],dut.memory_lane.in_avail,dut.memory_lane.in_take,dut.memory_lane.out_load,dut.fabric.take[3:2],dut.mux_out[8]);
endmodule
