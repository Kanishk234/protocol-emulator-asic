#!/usr/bin/env python3
"""The receiver of a pin unit does what ARCHITECTURE.md says: against a second receiver written from the document.

formal/props/pin_rx_reference.vh runs next to the real one inside trw_pin_unit, for the basic and for the full unit. The
settings, pads, tokens and the channel are free in every clock. The proof is an induction from any state in which the two
agree, so it holds for any length of time after a reset. Conditions: PERIOD is at least one clock, the settings change
only with a restart, and U0 is not in bit-sync mode.

The chip differs from the document in one known case, BUGS #160 (rule P37). The proof has this exception in it, so there is
no second one. The same comparison without the exception must fail. Then one mistake at a time is planted in the real
receiver, and the solver must find each one starting from a reset.
"""
from reference_proof import run

FILES = ['trw_pin_unit.v', 'trw_pin_rx.v', 'trw_pin_tx.v', 'trw_pin_io.v', 'trw_pin_bs.v', 'trw_defs.vh', 'trw_assert.vh']
R, IO = 'trw_pin_rx.v', 'trw_pin_io.v'
MISTAKES = {
    'event on the wrong edge': (R, 'wire rise = es && !ep;', 'wire rise = es;'),
    'event with the wrong level': (R, '{es, tick}', '{ep, tick}'),
    'event without its condition': (R, 'wire ev = edge_ok && qual_ok;', 'wire ev = edge_ok;'),
    'event condition for one clock only': (R, '&& !(b_rise || b_fall));', ');'),
    'time counts one clock too many per tick': (R, 'pr == presc', "pr == presc + 8'd1"),
    'event does not restart the word': (R, 'wire        evr      = ev && ev_reset;', "wire        evr      = 1'b0;"),
    'event loses the priority': (R, 'assign rx_tag  = ev ?', 'assign rx_tag  = (ev && !emit) ?'),
    'start on any level': (R, '(sst == S_START) && (a_in != idle)', '(sst == S_START)'),
    'no wait for idle': (R, 'S_IDLE:  if (a_in == idle) sst <= S_START;', 'S_IDLE:  sst <= S_START;'),
    'sample point one clock late': (R, 'wire start_due = sofs[RW-1:FRAC] == 16\'d0;', "wire start_due = 1'b0;"),
    'period without its carry': (R, 'track_frac[FRAC] ? per_hi : per_minus_one', 'per_minus_one'),
    'never rearms': (R, 'S_SAMP:  if (srx_smp && done) sst <= autorearm ? S_IDLE : S_STOP;', 'S_SAMP:  if (srx_smp && done) sst <= S_STOP;'),
    'SETN does not rearm': (R, 'else if (rxset && ((sst == S_SAMP) || (sst == S_STOP) || start))', "else if (1'b0)"),
    'BUGS #160 again: SETN ignored inside a word': (R, 'else if (rxset && ((sst == S_SAMP) || (sst == S_STOP) || start))', 'else if (rxset && (sst == S_STOP))'),
    'SETN makes a waiting receiver miss the next start edge': (R, 'else if (rxset && ((sst == S_SAMP) || (sst == S_STOP) || start))', 'else if (rxset)'),
    'BUGS #172 again: second SAMPLE in a clock not reported': (R, 'smp_ok && (ms || smp_two);', 'smp_ok && ms;'),
    'linked mode on the wrong edge': (R, 'rx_edge ? b_fall : b_rise', 'rx_edge ? b_rise : b_fall'),
    'linked mode without selection': (R, 'm_lrx && sel &&', 'm_lrx &&'),
    'two bits in a clock not reported': (R, '|| smp_lost)', ')'),
    'SAMPLE while not selected': (R, 'wire smp_ok  = smp && sel;', 'wire smp_ok  = smp;'),
    'bit order': (R, 'if (order)\n', 'if (!order)\n'),
    'second length forgotten': (R, '(two && fph_b) ? n2 : n1', 'n1'),
    'length 0': (R, "{1'b0, nbits} + 5'd1 :", "{1'b0, nbits} :"),
    'length above 16': (R, "(rx_nbits > 5'd16) ? 5'd16 : rx_nbits", "(rx_nbits > 5'd16) ? 5'd2 : rx_nbits"),
    'own bits not marked': (R, 'wire taint = ftaint_b || echo;', 'wire taint = echo;'),
    'own words not dropped': (R, '(!taint || rx_echo)', "1'b1"),
    'SETN keeps the partial word': (R, 'wire rst_fr = !sel || rxset;', 'wire rst_fr = !sel;'),
    'deselection keeps the partial word': (R, 'wire rst_fr = !sel || rxset;', 'wire rst_fr = rxset;'),
    'SETN length not kept': (R, "fo_v <= 1'b1;", "fo_v <= 1'b0;"),
    'lost word not reported': (R, '(want && !rx_free) ||', ''),
    'pin S ignored': (IO, 'wire [4:0] a_idx = s_on ? pin_s : pin_a;', 'wire [4:0] a_idx = pin_a;'),
    'open pin A reads 0': (IO, 'a_on ? a_banked : idle', "a_on && a_banked"),
    'open pin C deselects': (IO, 'assign sel = !c_on || (c_banked == c_active);', 'assign sel = c_banked == c_active;'),
    'overrun flag not sticky': ('trw_pin_unit.v', 'ovr_set || (overrun && !clr_overrun)', 'ovr_set'),
}
# the state of the block, for the induction
PORTS = [
    ('trw_pin_rx.v', '    output wire        ovr_set\n);', """    output wire        ovr_set,
    output wire [22:0] r_time, output wire [28:0] r_frame, output wire [23:0] r_rt, output wire [1:0] r_sst
);
    assign r_time = {pr, tick};
    assign r_frame = {fo_v, ftaint, fph, fo_n, fc, fw};
    assign r_rt = rt;
    assign r_sst = sst;"""),
    ('trw_pin_unit.v', '.ovr_set (ovr_h)\n', '.ovr_set (ovr_h), '
     '.r_time(r_time), .r_frame(r_frame), .r_rt(r_rt), .r_sst(r_sst)\n'),
]
UNIT = '-set FULL {} -set USE_MERGED_LEVEL 1 -set USE_LEVEL_CACHE 1 -set USE_SAMPLE_DELTA 1 -set USE_BITSYNC_ACTIVE 1'

if __name__ == '__main__':
    run('The receiver', 'formal_pin_rx_reference', 'pin_rx_reference.vh', FILES, 'trw_pin_unit',
        proofs={'basic unit': UNIT.format(0), 'full unit': UNIT.format(1)}, known={}, mistakes=MISTAKES, ports=PORTS)
