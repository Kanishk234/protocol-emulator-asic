`include "trw_defs.vh"
// Verification only. Native synchronization, pin selection, unit and producer;
// an independent monitor frames raw sampled pads before the synchronizer.
module i2c_wire_rx(input wire clk);
    localparam [`TRW_PC_BITS-1:0] CFG = @CFG@;
    reg [2:0] boot = 0;
    always @(posedge clk) if (boot != 5) boot <= boot + 1'b1;
    wire rst_n = boot >= 4;
    wire running = boot == 5;
    (* anyconst *) reg [7:0] first_byte, second_byte;
    (* anyconst *) reg ack_bit;
    (* anyseq *) reg advance;
`ifdef TRW_RX_FIXED_WITNESS
    // Covers and fault traces use one allowed fastest schedule. Safety leaves
    // advance unconstrained, including pauses of arbitrary duration.
    always @(posedge clk) assume(advance);
`endif
    reg [2:0] phase = 0;
    reg [1:0] age = 0;
    reg [4:0] bit_index = 0;
    wire data_bit = bit_index < 8 ? first_byte[7-bit_index[2:0]] :
                    bit_index == 8 ? ack_bit : bit_index < 17 ?
                    second_byte[7-(bit_index-9)] : ack_bit;
    wire raw_scl = phase != 2 && phase != 4;
    wire raw_sda = phase == 0 || phase == 6 ? 1'b1 :
                   phase == 2 || phase == 3 ? data_bit : 1'b0;
    always @(posedge clk) begin
        if (!running) begin phase <= 0; age <= 0; bit_index <= 0; end
        else begin
            if (age != 3) age <= age + 1'b1;
            if (advance && age == 3 && phase != 6) begin
                age <= 0;
                case (phase)
                    0: phase <= 1; // START
                    1: phase <= 2;
                    2: phase <= 3; // sample edge
                    3: if (bit_index == 17) phase <= 4;
                       else begin bit_index <= bit_index + 1'b1; phase <= 2; end
                    4: phase <= 5; // STOP setup
                    5: phase <= 6; // STOP
                    default: phase <= 6;
                endcase
            end
        end
    end
    wire [1:0] synced;
    trw_sync #(.W(2)) synchronize(.clk(clk), .d({raw_scl,raw_sda}), .q(synced));
    // uio0/uio1 are synchronized; uo7 is direct output feedback, held selected.
    wire [23:0] pads = {6'd0,synced,8'h80,8'd0};
    wire free, load, request, valid, seq, overrun, late;
    wire [1:0] tag;
    wire [15:0] data;
    wire [17:0] token;
    trw_pin_unit #(.FULL(1), .USE_MERGED_LEVEL(1), .USE_LEVEL_CACHE(1),
                  .USE_SAMPLE_DELTA(1), .USE_BITSYNC_ACTIVE(1)) unit_rx (
        .clk(clk), .rst_n(rst_n), .restart(1'b0), .live(running),
        .idle_next(1'b1), .cfg(CFG), .sample_delta(25'd0),
        .carrier_active(1'b0), .bitsync_active(1'b0), .bitsync_next(1'b0),
        .pads(pads), .tx_avail(1'b0), .tx_tag(2'd0), .tx_data(16'd0), .tx_take(),
        .rx_free(free), .rx_load(request), .rx_tag(tag), .rx_data(data),
        .a_out(), .a_oe(), .n_out(), .n_oe(), .late(late), .overrun(overrun),
        .clr_late(1'b0), .clr_overrun(1'b0)
    );
    trw_chan_prod producer(.clk(clk), .rst_n(rst_n), .load_req(request),
        .tok_in({tag,data}), .all_taken(1'b1), .free(free), .load(load),
        .valid(valid), .seq(seq), .tok(token));

    reg previous_scl = 1, previous_sda = 1;
    wire sample = raw_scl && !previous_scl;
    wire delimiter = raw_scl && previous_scl && raw_sda != previous_sda;
    reg [3:0] count = 0;
    reg ack_phase = 0;
    reg [7:0] assembled = 0;
    wire [7:0] next_byte = {assembled[6:0],raw_sda};
    wire complete_word = sample && count == (ack_phase ? 0 : 7);
    wire publish = running && (delimiter || complete_word);
    wire [1:0] expected_tag = delimiter ? `TRW_TAG_EVENT : `TRW_TAG_DATA;
    wire [15:0] expected_data = delimiter ? {raw_sda,15'd0} :
                                      ack_phase ? {15'd0,raw_sda} : {8'd0,next_byte};
    reg [2:0] due = 0;
    reg [17:0] expected0 = 0, expected1 = 0, expected2 = 0;
    reg previous_seq = 0;
    reg [2:0] accepted = 0;
    always @(posedge clk) begin
        previous_scl <= raw_scl;
        previous_sda <= raw_sda;
        if (!running) begin
            count <= 0; ack_phase <= 0; assembled <= 0;
            due <= 0; previous_seq <= seq; accepted <= 0;
        end else begin
            if (delimiter) begin count <= 0; ack_phase <= 0; assembled <= 0; end
            else if (sample) begin
                if (complete_word) begin count <= 0; assembled <= 0; ack_phase <= !ack_phase; end
                else begin count <= count + 1'b1; assembled <= next_byte; end
            end
            due <= {due[1:0],publish};
            expected0 <= {expected_tag,expected_data};
            expected1 <= expected0; expected2 <= expected1;
            previous_seq <= seq;
            // At observer edge n+3 the producer exposes the raw-pad event at n.
            assert((seq != previous_seq) == due[2]);
            assert(!overrun && !late);
            if (due[2]) begin
                assert(valid && token[17:16] == expected2[17:16]);
                if (token[17:16] == `TRW_TAG_EVENT) assert(token[15] == expected2[15]);
                else assert(token[15:0] == expected2[15:0]);
                accepted <= accepted + 1'b1;
            end
            cover(accepted == 6 && first_byte == 8'hA0 && second_byte == 8'h5A);
            cover(accepted == 6 && first_byte == 8'hA1 && second_byte == 8'hA5);
        end
    end
endmodule
