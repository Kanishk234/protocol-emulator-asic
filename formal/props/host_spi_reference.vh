
    // ======== the SPI transaction of ARCHITECTURE.md section 9, with one counter instead of phases ========
    // Bits are counted from the falling edge of CS_n: 8 command, 16 address, then words of 16. A read has 8 bits more
    // before its first word. The count goes 0..39 and then 24..39 or 32..47 again for each further word.
    reg [5:0]  z_bits;
    reg [15:0] z_in, z_out, z_address, z_next;
    reg        z_write, z_sck, z_miso;
    reg        z_wr, z_req, z_ack, z_done;
    reg [15:0] z_wr_addr, z_wr_data;
    wire [15:0] z_new = {z_in[14:0], mosi};
    wire z_up = !csn && sck && !z_sck, z_down = !csn && !sck && z_sck;
    wire z_word = z_up && (z_write ? z_bits == 39 : z_bits == 31 || z_bits == 47);  // the last bit of a word, or of the dummy
    always @(posedge clk) begin
        z_sck <= rst_n && sck;
        z_wr <= rst_n && z_word && z_write;
        z_ack <= rst_n && z_word && !z_write;
        z_done <= rst_n && z_word && !z_write && z_bits == 47;
        z_req <= rst_n && ((z_up && z_bits == 23 && !z_write) || z_ack);
        if (!rst_n || csn) begin
            z_bits <= 0;
            z_out <= 0;
            z_miso <= 0;
        end else if (z_up) begin
            z_in <= z_new;
            z_bits <= z_word ? (z_write ? 6'd24 : 6'd32) : z_bits + 6'd1;
            if (z_bits == 7) z_write <= z_in[6];                    // bit 7 of the command, seven bits ago
            if (z_word && !z_write) z_out <= rd_data;
        end else if (z_down) begin
            z_miso <= z_out[15];
            z_out <= {z_out[14:0], 1'b0};
        end
        if (z_up && z_bits == 23) z_address <= z_new;
        if (z_word && z_write) begin
            z_wr_addr <= z_address;
            z_wr_data <= z_new;
            z_address <= z_address + 1;
        end
        if (z_up && z_bits == 23 && !z_write) z_next <= z_new;
        if (z_ack) z_next <= z_next + 1;
        if (!rst_n) begin z_write <= 0; z_next <= 0; z_in <= 0; z_wr_addr <= 0; z_wr_data <= 0; end
    end

    reg z_started = 0;
    always @(posedge clk) z_started <= 1;
    always @* if (!z_started) assume(!rst_n);
    always @* if (z_started) begin
        assert(wr == z_wr && rd_req == z_req && rd_ack == z_ack && rd_done == z_done);
        assert(wr_addr == z_wr_addr && wr_data == z_wr_data);       // they stay until the next write, the settings need it
        if (z_wr) assert(z_bits == 24 || csn_q);                    // so two writes never come in two clocks in a row
        if (rd_req) assert(rd_addr == z_next);
        assert(!(wr && rd_req));
        assert(miso == z_miso && sck_q == z_sck);
        // how the two count the same bits
        assert(z_bits < 48 && sout == z_out && sin[14:0] == z_in[14:0]);
        if (z_bits < 8) assert(ph == P_CMD && cnt == z_bits);
        else if (z_bits < 16) assert(ph == P_AH && cnt == z_bits - 8);
        else if (z_bits < 24) assert(ph == P_AL && cnt == z_bits - 16);
        else if (z_write) assert(ph == P_DATA && cnt == z_bits - 24 && z_bits < 40);
        else if (z_bits < 32) assert(ph == P_DUMMY && cnt == z_bits - 24);
        else assert(ph == P_DATA && cnt == z_bits - 32);
        if (z_bits >= 8) assert(is_wr == z_write);
        if (z_bits >= 24 && z_write) assert(addr == z_address);
        assert(rd_addr == z_next);
        if (z_ack) assert(!csn_q ? (!z_write && z_bits == 32) : z_bits == 0);
    end

    reg       csn_q;
    always @(posedge clk) begin
        csn_q <= csn;
    end
