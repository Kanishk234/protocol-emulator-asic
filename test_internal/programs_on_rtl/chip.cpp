// The Verilog chip (test_internal/l2/tb_l2.v on top) as a library for Python: one call is one clock.
#include <cstdint>
#include <cstring>
#include "Vtb_l2.h"
#include "Vtb_l2___024root.h"
#include "verilated.h"
#define CHIP(name) top.rootp->tb_l2__DOT__dut__DOT__u_chip__DOT__##name

static VerilatedContext *const context = new VerilatedContext;      // for all chips; Verilator keeps a pointer to it

struct Chip {
    Vtb_l2 top;
    Chip() : top(context) {}
};

extern "C" {
Chip *chip_new() {
    Chip *c = new Chip;
    c->top.clk = 0; c->top.rst_n = 0;
    return c;
}
void chip_free(Chip *c) { delete c; }

// address < 0: no host word in this clock. take: the host takes the word in HOST_OUT.
void chip_clock(Chip *c, int rst_n, int ui, int uio, int address, int value, int take) {
    Vtb_l2 &top = c->top;
    top.rst_n = rst_n; top.ui_in = ui | 0x10; top.uio_in = uio;
    CHIP(u_host__DOT__u_spi__DOT__wr) = address >= 0;
    CHIP(u_host__DOT__u_spi__DOT__wr_addr) = address;
    CHIP(u_host__DOT__u_spi__DOT__wr_data) = value;
    CHIP(u_host__DOT__u_spi__DOT__rd_done) = take;
    CHIP(u_host__DOT__out_pend) = take;
    top.eval();
    top.clk = 1; top.eval();
    top.clk = 0;
    CHIP(u_host__DOT__u_spi__DOT__wr) = 0;
    CHIP(u_host__DOT__u_spi__DOT__rd_done) = 0;
    top.eval();
}
void chip_time(Chip *c, int time) { c->CHIP(tnow) = time; c->top.eval(); }
void chip_inputs(Chip *c, int last, int before) {           // both stages of the input synchronizers
    c->CHIP(u_sync__DOT__s1) = last;
    c->CHIP(u_sync__DOT__q) = before;
    c->top.eval();
}
// U0's free-running bit clock and its view of the bus
void chip_bit_clock(Chip *c, uint32_t *out) {
    #define BS(name) c->CHIP(g_unit__BRA__0__KET____DOT__u_unit__DOT__g_bs__DOT__u_bs__DOT__##name)
    out[0] = BS(tb); out[1] = BS(smp_done); out[2] = BS(rs_done); out[3] = BS(icnt); out[4] = BS(bus_idle);
}
int chip_pads(Chip *c) { return c->top.uo_out | c->top.uio_out << 8 | c->top.uio_oe << 16; }
// the debug outputs of tb_l2.v, each from a new 32-bit word
int chip_state(Chip *c, uint32_t *out) {
    Vtb_l2 &t = c->top;
    uint32_t *start = out;
    auto wide = [&](const void *p, size_t bytes) { memcpy(out, p, bytes); out += bytes / 4; };
    *out++ = t.dbg_cycle; *out++ = t.dbg_run | t.dbg_live << 2;
    wide(&t.dbg_lane, sizeof t.dbg_lane);
    *out++ = t.dbg_p_valid; *out++ = t.dbg_p_seq;
    wide(&t.dbg_p_tok, sizeof t.dbg_p_tok);
    wide(&t.dbg_port_state, sizeof t.dbg_port_state);
    wide(&t.dbg_dropped, sizeof t.dbg_dropped);
    *out++ = t.dbg_overrun; *out++ = t.dbg_late;
    return out - start;
}
}
