#!/usr/bin/env python3
"""The bit clock of the bit-sync engine (CAN, USB and HDLC) does what ARCHITECTURE.md says.

formal/props/bitsync_clock_reference.vh, a second bit clock written from rules P20 to P22, runs next to the real one inside
trw_pin_bs. Each bit must start and be sampled in the clock that the document asks for: hard sync, resync by at most SJW and
once per bit, and none on our own edges. Settings, line levels and tokens are free in every clock. Conditions: PERIOD is at
least one clock, SAMPLEOFS is less than one bit, the settings change only with a restart, and PERIOD is not the last word that
the host writes to the unit (our loader writes the words in order, and the CRC settings come last).

The chip differs from the document in two small known cases. The same comparison without these exceptions must fail. Then
the solver must find each planted mistake, starting from a reset.
"""
from reference_proof import run

B = 'trw_pin_bs.v'
MISTAKES = {
    'period one clock too long': (B, "tb       <= (bnd ? (o_open ? per : tb1_ungated + per) : tb1_ungated) - 25'd256;", "tb       <= bnd ? (o_open ? per : tb1_ungated + per) : tb1_ungated - 25'd256;"),
    'BUGS #182 again: our own frame starts inside a clock': (B, "(o_open ? per : tb1_ungated + per)", "(tb1_ungated + per)"),
    'fraction lost at each bit': (B, "(o_open ? per : tb1_ungated + per) : tb1_ungated) - 25'd256;", "per : tb1_ungated) - 25'd256;"),
    'no hard sync': (B, 'wire hsync_ungated   = f_start_ungated;', "wire hsync_ungated   = 1'b0;"),
    'hard sync inside a frame': (B, 'wire hsync_ungated   = f_start_ungated;', 'wire hsync_ungated   = dom_edge;'),
    'resync on every edge': (B, '(resync_both ? any_edge : dom_edge);', 'any_edge;'),
    'resync on our own edge': (B, '!rs_done && !own_lvl &&', '!rs_done &&'),
    'resync twice in a bit': (B, "else if (rs_do_ungated)\n                rs_done <= 1'b1;", "else if (rs_do_ungated)\n                rs_done <= 1'b0;"),
    'resync blocked in the next bit': (B, "if (bnd || hsync_ungated) ", "if (hsync_ungated) "),
    'BUGS #163 again: no resync in the first bit': (B, "if (bnd || hsync_ungated) ", "if (bnd) "),
    'resync in the wrong direction': (B, "((tb < sj) ? 25'd0 : tb - sj);", '((tb < sj) ? per : tb + sj);'),
    'late edge moves too far': (B, '!smp_done ? ((e < sj) ? per : tb + sj)', '!smp_done ? per'),
    'early edge moves too far': (B, "((tb < sj) ? 25'd0 : tb - sj);", "25'd0;"),
    'bit end after a late edge': (B, '(e < sj) ? (per < 25\'d256) : ((tb + sj) < 25\'d256);', "(tb < 25'd256);"),
    'bit end after an early edge': (B, "bnd_r_after = (tb < sj) || ((tb - sj) < 25'd256);", "bnd_r_after = ((tb - sj) < 25'd256);"),
    'sample before a late edge counts': (B, '!smp_done ? ((e < sj) ? sof : x_n + sj)', '!smp_done ? ((e < sj) ? sof : x_n)'),
    'sample one clock late': (B, "x_n[24] || (x_n < 25'd256);", 'x_n[24];'),
    'sampled twice': (B, "smp_done <= bnd ? 1'b0 : (done_ungated || smp);", "smp_done <= bnd ? 1'b0 : smp;"),
    'hard sync keeps "sampled"': (B, 'done_ungated = !hsync_ungated && smp_done;', 'done_ungated = smp_done;'),
}

if __name__ == '__main__':
    run('The bit clock', 'formal_bitsync_clock_reference', 'bitsync_clock_reference.vh', [B, 'trw_defs.vh', 'trw_assert.vh'],
        'trw_pin_bs', proofs={'bit clock': '-set USE_SAMPLE_DELTA 1 -set USE_LEVEL_CACHE 1'}, mistakes=MISTAKES,
        known={}, depth=40, jobs=8)
