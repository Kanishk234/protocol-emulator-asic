#!/usr/bin/env python3
"""The sender of a pin unit in linked mode (SPI and I2C targets) does what ARCHITECTURE.md says.

formal/props/pin_linked_tx_reference.vh, a second sender written from the document, runs next to the real one inside
trw_pin_unit, for the basic and for the full unit. The settings of this mode, pads and tokens are free in every clock.
The proof is an induction from any state in which the two agree, so it holds for any length of time after a reset.
The one condition is that the settings change only with a restart.

Then one mistake at a time is planted in the real sender, and the solver must find each one starting from a reset. One of
them is BUGS #165, a fault of v1.1.0.
"""
from reference_proof import run

FILES = ['trw_pin_unit.v', 'trw_pin_rx.v', 'trw_pin_tx.v', 'trw_pin_io.v', 'trw_pin_bs.v', 'trw_defs.vh', 'trw_assert.vh']
T, U = 'trw_pin_tx.v', 'trw_pin_unit.v'
MISTAKES = {
    'wrong edge': (T, "(tx_edge == `TRW_PCE_TX_EDGE_RISE) ? b_rise : b_fall", "(tx_edge == `TRW_PCE_TX_EDGE_RISE) ? b_fall : b_rise"),
    'moves while not selected': (T, 'wire lk_edge  = linked && sel &&', 'wire lk_edge  = linked &&'),
    'no abort': (T, "wire lk_abort = linked && sel_fall &&", "wire lk_abort = 1'b0 &&"),
    'abort keeps the bits': (T, "else if (lk_abort)\n                rem <= 5'd0;", "else if (1'b0)\n                rem <= 5'd0;"),
    'preload forgotten': (T, 'lk_pre <= tk && h_lk && tx_preload &&', "lk_pre <= 1'b0 &&"),
    'preload although a bit is still out': (T, "(rem == 5'd0) && (!lk_ret || lk_abort);", "(rem == 5'd0);"),
    'BUGS #165 again: first bit lost after a deselection': (T, "(rem == 5'd0) && (!lk_ret || lk_abort);", "(rem == 5'd0) && !lk_ret;"),
    'no joined words': (T, 'wire lk_join = !lk_abort && lk_edge && lk_ret && tk && h_lk;', "wire lk_join = 1'b0;"),
    'joined word sends bit 0 twice': (T, "lk_join ? {1'b0, lenm1} : ({1'b0, lenm1} + 5'd1)", "{1'b0, lenm1} + 5'd1"),
    'joined word of one bit': (T, "lk_ret <= (lenm1 == 4'd0);", "lk_ret <= 1'b0;"),
    'no return to idle': (T, "else if (lk_bit && (rem == 5'd1))\n                    lk_ret <= 1'b1;", "else if (1'b0)\n                    lk_ret <= 1'b1;"),
    'taken too early': (T, "((rem == 5'd0) && !lk_pre)", "(rem <= 5'd1)"),
    'bit order': (T, "order ? bi - 4'd1 : bi + 4'd1", "order ? bi + 4'd1 : bi - 4'd1"),
    'first bit of MSB first': (T, '(order ? lenm1 : 4\'d0);', "(order ? 4'd15 : 4'd0);"),
    'length in the token ignored': (T, 'tx_lentok ? tx_data[15:12] : (ntx_v ? ntx : nbits)', '(ntx_v ? ntx : nbits)'),
    'SETN ignored': (T, '(ntx_v ? ntx : nbits)', 'nbits'),
    'SETN 0': (T, "((arg[4:0] == 5'd0) || (arg[4:0] > 5'd16)) ? 4'd15", "(arg[4:0] > 5'd16) ? 4'd14"),
    'LEVEL beats a bit': (T, "d_hi ? (d_hi_v ^ idle) : due_lvl_v ? (due_lvl ^ idle)", "due_lvl_v ? (due_lvl ^ idle) : d_hi ? (d_hi_v ^ idle)"),
    'idle beats LEVEL': (T, "due_lvl_v ? (due_lvl ^ idle) : d_lo ? 1'b0 : lvx", "d_lo ? 1'b0 : due_lvl_v ? (due_lvl ^ idle) : lvx"),
    'own bits not marked': (T, '(lk_join || s_bit || lk_bit || pb1 || pb2) :', '(lk_join || s_bit || pb1 || pb2) :'),
    'mark stays after the word': (T, "(due_lvl_v || d_lo) ? 1'b0 : echo", "due_lvl_v ? 1'b0 : echo"),
    'open drain drives high': (U, 'od ? (en && !lvl) : en', 'en'),
    'C_OE ignored': (U, '(!c_oe || sel_q)', "1'b1"),
    'pin N not the complement': (U, 'assign n_out = n_level_q;', 'assign n_out = !n_level_q;'),
}
# the state of the block, for the induction
PORTS = [
    ('trw_pin_tx.v', '    output wire        late_set\n);', """    output wire        late_set,
output wire r_lvl_now, output wire r_lvl, output wire r_oe_now, output wire r_oe_v, output wire r_busy,
output wire [29:0] r_shift, output wire [4:0] r_rem, output wire [1:0] r_other,
output wire [25:0] r_carrier
);
assign {r_lvl_now, r_lvl, r_oe_now, r_oe_v} = {due_lvl_v, due_lvl, due_oe_v, due_oe};
assign r_busy = pend_v || w_v;
assign r_shift = {3'd0, lk_ret, lk_pre, ntx_v, ntx, bi, sreg};
assign r_rem = rem;
assign r_other = {p_act, pend_v && pend_k == K_START};
assign r_carrier = {cph, ct};"""),
    ('trw_pin_unit.v', '.late_set (late_t), .smp_two (smp_two)\n', '.late_set (late_t), .smp_two (smp_two), .r_lvl_now(r_lvl_now), .r_lvl(r_lvl), '
     '.r_oe_now(r_oe_now), .r_oe_v(r_oe_v), .r_busy(r_busy), .r_shift(r_shift), .r_rem(r_rem), .r_other(r_other), .r_carrier(r_carrier)\n'),
]
UNIT = '-set FULL {} -set USE_MERGED_LEVEL 1 -set USE_LEVEL_CACHE 1 -set USE_SAMPLE_DELTA 1 -set USE_BITSYNC_ACTIVE 1'

if __name__ == '__main__':
    run('The linked sender', 'formal_pin_linked_tx_reference', 'pin_linked_tx_reference.vh', FILES, 'trw_pin_unit',
        proofs={'basic unit': UNIT.format(0), 'full unit': UNIT.format(1)}, known={}, mistakes=MISTAKES, ports=PORTS)
