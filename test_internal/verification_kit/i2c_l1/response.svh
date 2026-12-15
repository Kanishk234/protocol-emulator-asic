    // One controller bit after FF. Do not presume the observed RX response
    // or a native memory consumption. Stop at the actual fabric head.
    (* keep *) reg got_rx=0, got_take=0, next_selected=0;
    (* keep *) wire [17:0] expected_response={2'b00,15'b0,nack};
    (* keep *) wire [3:0] expected_state=nack ? 4'd0 : 4'd4;
    (* keep *) wire [17:0] l1_head=heads[71:54];
    (* keep *) wire l1_available=available[3];
    (* keep *) wire pad_enabled=mux_oe[8];
    (* keep *) wire [17:0] l0_head=heads[17:0];
    (* keep *) wire [17:0] forwarded=lane_token[35:18];
    always @(posedge clk) begin
        if (active && tnow==216) assert(terminal);
        if (done && !terminal) begin
            reply_age<=reply_age+1;
            assert(reply_age<=8);
            assert(rx_load==(reply_age==6));
            assert(lane_take[0]==(reply_age==7));
            assert(lane_load[1]==(reply_age==8));
            assert(!lane_take[1] || (!nack && reply_age==8));
            assert(got_rx==(reply_age>6) && got_take==(reply_age>7));
            assert(ack_finished && is_read && read_samples==8 && read_value==8'hff);
            assert(wire_ok && commands_ok && read_ok && command_seen && second_command_seen);
            assert(!target_oe && !pad_enabled && !target_low && raw_sda==(reply_age==0 ? 1'b1 : nack));
            assert(!rx_late && !rx_overrun && !guard_late && !guard_take);
            assert(!command_take && !lane_load[0] && !l1_available && !memory_take[1]);
            assert(rx_request==rx_load);
            if (!got_take) begin assert(lane_state==6); end
            else assert(lane_state==expected_state);
            if (rx_load) begin
                assert(reply_age>=6 && !got_rx && !got_take);
                assert({rx_tag,rx_data}==expected_response);
                got_rx<=1;
            end
            if (lane_take[0]) begin
                assert(got_rx && !got_take && available[0]);
                assert(l0_head==expected_response);
                got_take<=1;
            end
            if (lane_load[1]) begin
                assert(got_rx && got_take && reply_age==8 && lane_state==expected_state);
                assert(response_high==extra_high);
                next_selected<=lane_take[1];
                terminal<=1;
            end
        end
        if (terminal && !post_head) begin
            assert(done && got_rx && got_take && lane_valid[1]);
            assert(reply_age==9 && !response_high && !target_oe && !pad_enabled && !target_low);
            assert(!rx_load && !rx_request && !lane_take[0] && !lane_load[1]);
            assert(!nack || !next_selected);
            assert(lane_state==(next_selected ? 4'd6 : expected_state));
            assert(forwarded==expected_response);
            assert(l1_available && l1_head==expected_response);
        end
        cover(terminal && !nack && extra_high && got_rx && got_take && next_selected && lane_state==6 && l1_available && l1_head==0 && wire_ok && read_ok && commands_ok);
        cover(terminal && !nack && !extra_high && got_rx && got_take && lane_state==4 && l1_available && l1_head==0 && wire_ok && read_ok && commands_ok);
        cover(terminal && nack && extra_high && got_rx && got_take && lane_state==0 && l1_available && l1_head==1 && wire_ok && read_ok && commands_ok);
    end

endmodule
