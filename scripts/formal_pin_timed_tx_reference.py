#!/usr/bin/env python3
"""The sender of a pin unit with timed commands does what ARCHITECTURE.md says.

formal/props/pin_timed_tx_reference.vh, a second sender written from the document, runs next to the real one, for the basic
and for the full unit. It covers levels, output enable, GAP, SYNC and WAIT, timed shifts (UART), clock bursts with and without
STRETCH (SPI and I2C controllers), pulses, the carrier, the timed commands for the receiver, and LATE. Settings, pins and
tokens are free in every clock. The proof is an induction from any state in which the two agree, so it holds for any length
of time after a reset. Conditions: the settings change only with a restart, and PERIOD is at least one clock (two for clock
bursts). Tokens may come in every clock. In linked mode this proof is about the commands, LATE and the takes. The bits on the
pin have their own proof there (formal_pin_linked_tx_reference.py).

Then the solver must find each planted mistake, starting from a reset. Among them are BUGS #159 and #190, faults of v1.1.0. The
third one, #189, needs 32 768 clocks, too long for this search: with it the induction fails, and a test shows it
(test_p32_a_very_old_cursor_moves_up_to_a_whole_tick with scripts/programs_on_rtl.sh).
"""
from reference_proof import run

T = 'trw_pin_tx.v'
MISTAKES = {
    'level one clock late': (T, "(q_sub[15:0] == 16'hffff) && (r_b == presc);", "1'b0;"),
    'ticks one clock too long': (T, "wire base_wrap = (r_b == presc);", "wire base_wrap = (r_b == presc + 8'd1);"),
    'late command keeps the old cursor': (T, "wire q_reset = tk && !h_ext && (c_sync || tk_late);", "wire q_reset = tk && !h_ext && c_sync;"),
    'SYNC ignored': (T, "wire q_reset = tk && !h_ext && (c_sync || tk_late);", "wire q_reset = tk && !h_ext && tk_late;"),
    'GAP ignored': (T, "(c_gap || tk_timed);\n    wire base_wrap", "tk_timed;\n    wire base_wrap"),
    'LATE without a delay': (T, "(c_lvl || c_oe) && (arg[10:0] != 11'd0);", "(c_lvl || c_oe);"),
    'LATE not set for OE': (T, "tk_late && (c_lvl || c_oe) &&", "tk_late && c_lvl &&"),
    'next word taken too early': (T, "(pend_go && (pend_k != K_START));", "pend_go;"),
    'WAIT ignored': (T, "wire w_ok    = !w_v || w_fire;", "wire w_ok    = 1'b1;"),
    'WAIT for the wrong edge': (T, "w_v && (w_rise ? b_rise : b_fall);", "w_v && (w_rise ? b_fall : b_rise);"),
    'WAIT keeps the cursor': (T, "wire [15:0] q_b  = w_fire ? 16'hffff : q_eff;", "wire [15:0] q_b  = q_eff;"),
    'LEVEL wins against a bit': (T, "d_hi ? (d_hi_v ^ idle) : due_lvl_v ? (due_lvl ^ idle)", "due_lvl_v ? (due_lvl ^ idle) : d_hi ? (d_hi_v ^ idle)"),
    'return to idle wins against LEVEL': (T, "due_lvl_v ? (due_lvl ^ idle) : d_lo ? 1'b0 : lvx", "d_lo ? 1'b0 : due_lvl_v ? (due_lvl ^ idle) : lvx"),
    'fraction of PERIOD lost': (T, "wire [BW:0] bt_add  = {1'b0, bt} + {1'b0, step};", "wire [BW:0] bt_add  = {1'b0, bt[BW-1:9], 9'd0} + {1'b0, step};"),
    'cursor without the fraction': (T, "pe_f = (c_swend || m_pulse) ? {FRAC{1'b0}} : bt_add[FRAC:1];", "pe_f = {FRAC{1'b0}};"),
    'late word keeps the fraction': (T, "wire [FRAC-1:0] p_frac = tk_late ? {FRAC{1'b0}} : cf_b;", "wire [FRAC-1:0] p_frac = cf_b;"),
    'gap between two words': (T, "wire tail_ok = (!m_pulse && tail && (bt_i <= 16'd1))", "wire tail_ok = (!m_pulse && tail && (bt_i == 16'd0))"),
    'one bit too few': (T, "({1'b0, lenm1} + 5'd1);\n            else if (lk_abort)", "{1'b0, lenm1};\n            else if (lk_abort)"),
    'bit order': (T, "order ? bi - 4'd1 : bi + 4'd1", "order ? bi + 4'd1 : bi - 4'd1"),
    'length in the token ignored': (T, 'tx_lentok ? tx_data[15:12] : (ntx_v ? ntx : nbits)', '(ntx_v ? ntx : nbits)'),
    'SETN ignored': (T, '(ntx_v ? ntx : nbits)', 'nbits'),
    'clock bits marked as own data': (T, "necho = d_hi ? (lk_join", "necho = d_hi ? (k_hi || lk_join"),
    'mark stays after the word': (T, "(due_lvl_v || d_lo) ? 1'b0 : echo", "due_lvl_v ? 1'b0 : echo"),
    'one clock too few': (T, "cn <= {1'b0, arg[7:0]};", "cn <= {1'b0, arg[7:0]} - 9'd1;"),
    'CLK 0 taken as a burst': (T, "c_clk && m_clk && (arg[7:0] != 8'd0);", "c_clk && m_clk;"),
    'longer burst loses a clock': (T, "cn <= cn_sum[8:0] - {8'd0, k_hi && ph};", "cn <= cn_sum[8:0] - 9'd1;"),
    'burst ends although it was made longer': (T, "if (p_end && !(tx_take && h_ext)) begin", "if (p_end) begin"),
    'STRETCH ignored': (T, "end else if (!p_first && stretch) begin", "end else if (1'b0) begin"),
    'STRETCH counts from the release': (T, "sw_go ? step : fire", "sw_go ? bt : fire"),
    'clock starts with the active half': (T, "wire k_hi   = m_clk && fire && (ph || p_first);", "wire k_hi   = m_clk && fire && ph;"),
    'OE at the wrong time': (T, "due_oe_v  <= (pend_go && pend_k == K_OE) || (tk_now && c_oe);", "due_oe_v  <= (pend_v && pend_k == K_OE) || (tk_now && c_oe);"),
    'second SAMPLE for a clock not told': (T, "smp_two   <= (pend_go && pend_k == K_SMP) && (tk_now && c_smp);", "smp_two   <= 1'b0;"),
    'SAMPLE lost if it is late': (T, "smp       <= (pend_go && pend_k == K_SMP) || (tk_now && c_smp);", "smp       <= (pend_go && pend_k == K_SMP) || (tk_now && !tk_late && c_smp);"),
    'word length for the receiver': (T, "rxset_n   <= (tk_now && h_rxs) ? arg[4:0] : pend_a;", "rxset_n   <= (tk_now && h_rxs) ? {1'b0, arg[3:0]} : pend_a;"),
    'linked: a command in the middle of a word': (T, "wire lk_ok   = !linked || (", "wire lk_ok   = !linked || !t_data || ("),
    'linked: a word moves the cursor': (T, "wire h_shift = t_data && (tshift || m_pulse);", "wire h_shift = t_data && (m_shift || m_pulse);"),
    'linked: LATE is not told': (T, "assign late_set = tk_late &&", "assign late_set = tk_late && !linked &&"),
    'linked: OE one clock late': (T, "(tk_now && c_oe);", "(tk_now && c_oe && !linked);"),
    'DATA in level mode ignored': (T, "c_lvl || (m_level && (t_data || t_ev));", "c_lvl || (m_level && t_ev);"),
}
FULL_ONLY = {
    'BUGS #190 again: CLK skips the GAP before it': (T, 'h_clk && clk_run && !e_own;', 'h_clk && clk_run;'),
    'BUGS #159 again: one clock between two words of pulses': (T, "|| ((pt == 12'd1) && (ps == 8'd0) && (presc == 8'd0));", ';'),
    'pulse of the other bit': (T, "p_bit ? sym1_first : sym0_first;", "p_bit ? sym0_first : sym1_first;"),
    'second half as long as the first': (T, "wire [11:0] p_tn    = pl_ph ? p_t2 : p_t1;", "wire [11:0] p_tn    = p_t1;"),
    'pulse one tick too long': (T, "(p_tn == 12'd0) ? 12'd0 : p_tn - 12'd1;", "p_tn;"),
    'pulse of no ticks': (T, "ps    <= (p_tn == 12'd0) ? 8'd0 : presc;", "ps    <= presc;"),
    'carrier starts with the off half': (T, "end else if (!lvx) begin\n                cph <= 1'b0;", "end else if (!lvx) begin\n                cph <= 1'b1;"),
    'carrier without its fraction': (T, "ct  <= ct + {1'b0, carrier} - 25'd512;", "ct  <= {1'b0, carrier} - 25'd512;"),
    'first half of the carrier too short': (T, "ct  <= {1'b0, carrier} - 25'd512;", "ct  <= {1'b0, carrier} - 25'd1024;"),
}

if __name__ == '__main__':
    unit = '-set FULL {} -set USE_LEVEL_CACHE 1'
    run('The timed sender', 'formal_pin_timed_tx_reference', 'pin_timed_tx_reference.vh', [T, 'trw_defs.vh'], 'trw_pin_tx',
        proofs={'full unit': unit.format(1), 'basic unit': unit.format(0)}, known={},
        mistakes={**MISTAKES, **FULL_ONLY}, depth=24, jobs=8)
