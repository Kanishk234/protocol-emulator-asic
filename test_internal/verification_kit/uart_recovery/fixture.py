"""Derive a private simulation harness from the pinned upstream testbench."""
NATIVE = """
    wire free, native_load, port_en, port_tap, port_blocking, port_last, port_avail;
    wire [3:0] port_sel, port_accept;
    wire [7:0] port_dropped;
    wire [17:0] port_head;
    wire sub_take = port_avail && sub_ready;
    wire all_taken = !port_blocking || (port_last == p_seq);
    wire [1:0] rtag;
    wire [15:0] rdata;
    wire rload;
    assign rx_ld = rload;
    assign rx_tok = {rtag,rdata};
    trw_chan_prod native_producer(
      .clk(clk),.rst_n(rst_n),.load_req(rload),.tok_in(rx_tok),.all_taken(all_taken),
      .free(free),.load(native_load),.valid(p_valid),.seq(p_seq),.tok(p_tok));
    trw_chan_port #(.N(1)) native_consumer(
      .clk(clk),.rst_n(rst_n),.cfg_we(we),.cfg_en(sub_en),.cfg_tap(1'b0),
      .cfg_sel(4'd0),.cfg_accept(4'b0001),.clr_dropped(1'b0),.src_valid(p_valid),
      .src_seq(p_seq),.src_load(native_load),.src_tok(p_tok),.take(sub_take),
      .avail(port_avail),.head(port_head),.en(port_en),.tap(port_tap),
      .sel(port_sel),.accept(port_accept),.blocking(port_blocking),
      .last_seq(port_last),.dropped(port_dropped));
    // Passive observation, including the completed word on a rejection.
    wire rx_offer = u_unit.u_rx.emit;
    wire rx_reject = u_unit.ovr_h;
    wire [17:0] offer_word = {u_unit.tag_h,u_unit.data_h};
"""


def derive(path):
    s = path.read_text()
    s = s.replace("output reg         p_", "output wire        p_")
    s = s.replace("output reg  [17:0] p_tok", "output wire [17:0] p_tok")
    start = s.index("    reg  last_seq;")
    end = s.index(chr(96) + "ifdef TRIPWIRE_MERGED_LEVEL", start)
    return (s[:start] + NATIVE + s[end:]).encode("utf-8")
