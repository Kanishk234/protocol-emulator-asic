#!/usr/bin/env python3
"""The frame receiver of the bit-sync engine (CAN, USB and HDLC) does what ARCHITECTURE.md says.

formal/props/bitsync_rx_reference.vh, a second receiver written from the document, runs next to the real one inside
trw_pin_bs. It covers bus idle, frame start and end, stuff bits, any CRC up to 16 bits, words, frame lengths, flags, aborts
and SE0. Settings, line levels and tokens are free in every clock. Conditions: the settings change only with a restart, a
sample point lies at least one clock after the start of its bit.
The clock of each sample point and what our own sender does are taken from the real engine.

The chip differs from the document in three cases that need two things in the same clock, or the smallest IDLE_BITS. The
same comparison without these exceptions must fail. Then the solver must find each planted mistake, starting from a reset.
"""
from reference_proof import run

B = 'trw_pin_bs.v'
MISTAKES = {
    'runs of 15 instead of 16 bits of CRC': (B, "(crc_width > 5'd16) ? 5'd16 : crc_width", "(crc_width > 5'd15) ? 5'd15 : crc_width"),
    'CRC starts one bit late': (B, "(dcnt >= {6'd0, crc_skip})", "(dcnt > {6'd0, crc_skip})"),
    'CRC of the bit before': (B, 'wire [15:0] crc1     = cbit ? cr1 : cr0;', 'wire [15:0] crc1     = cbit ? cr0 : cr1;'),
    'verdict without the last bit': (B, "c_in ? (cbit ? (cr1 == cres) : (cr0 == cres)) : (crc == cres)", '(crc == cres)'),
    'verdict always good': (B, "v_tok ? (crc_ok ? `TRW_TAG_EVENT : `TRW_TAG_ERR)", 'v_tok ? `TRW_TAG_EVENT'),
    'CRC not started again': (B, "lcnt <= 11'd0;  dcnt <= 11'd0;  crc <= crc_init & cmask;\n                fr_v", "lcnt <= 11'd0;  dcnt <= 11'd0;\n                fr_v"),
    'stuff bit kept': (B, "wire        commit_ready = !s_due && !f6 && open_fr", "wire        commit_ready = !f6 && open_fr"),
    'stuff bit does not start a run': (B, "rc <= s_bit ? 4'd1 : rc1;", "rc <= s_bit ? 4'd0 : rc1;"),
    'wrong level of runs': (B, '(rl == stuff_lvl[0]);', '(rl != stuff_lvl[0]);'),
    'stuff error not reported after bit n': (B, 'wire        err_tok  = s_err && (words_on || post);', 'wire        err_tok  = s_err && words_on;'),
    'no stuff bit after bit n': (B, "lvl_ok && (stuff_on || post)", 'lvl_ok && stuff_on'),
    'words go on after a stuff error': (B, "if (s_err) begin                               // P23: framing stops for the frame\n                    words_on <= 1'b0;", "if (s_err) begin\n                    words_on <= 1'b1;"),
    'line bit in ERR': (B, "fr_data  = err_tok ? {4'h1, 1'b0, lcnt1}", "fr_data  = err_tok ? {4'h1, 1'b0, dcnt1[10:0]}"),
    'BUGS #161 again: line bits count from 0': (B, "fr_data  = err_tok ? {4'h1, 1'b0, lcnt1}", "fr_data  = err_tok ? {4'h1, 1'b0, lcnt}"),
    'BUGS #162 again: words before the first flag': (B, "words_on <= !dlf;", "words_on <= 1'b1;", 'ONLY_FLAGS'),
    'word length': (B, "(dcnt1 == {1'b0, fr_n})) || (wn1 == wlen);", "(dcnt1 == {1'b0, fr_n})) || (wn == wlen);"),
    'bit order': (B, "w1       = order ?", "w1       = !order ?"),
    'NBITS for RX_NBITS 0': (B, "(rx_nbits == 5'd0) ? {1'b0, nbits} + 5'd1", "(rx_nbits == 5'd0) ? {1'b0, nbits}"),
    'SETN 0': (B, "wlen_o <= ((arg[4:0] == 5'd0) || (arg[4:0] > 5'd16)) ? 5'd16 : arg[4:0];", "wlen_o <= (arg[4:0] > 5'd16) ? 5'd16 : arg[4:0];"),
    'SETN keeps the partial word': (B, "// SETN rx restarts the framing (applies at once)\n                w <= 16'd0;\n                wn <= 5'd0;", "\n"),
    'last word sent twice': (B, 'wire        n_tok    = at_n && words_on;', "wire        n_tok    = at_n && words_on && (wn1 != wlen);"),
    'length one bit off': (B, "(dcnt1 == {1'b0, fr_n});      // this", "(dcnt == fr_n);      // this"),
    'length for the next frame used twice': (B, "fnx_v <= fnx_v && dlf;", "fnx_v <= fnx_v;"),
    'length for the next frame forgotten': (B, "fr_v <= fnx_v && !dlf;", "fr_v <= 1'b0;"),
    'length for the next frame used before the first flag': (B, "fnx_v <= fnx_v && dlf;", "fnx_v <= 1'b0;", 'ONLY_FLAGS'),
    'LATE not reported': (B, 'assign late_set = f_now && (!in_frame || !words_on ||', 'assign late_set = f_now && (!in_frame ||'),
    'BUGS #185 again: FRAME in the clock of its bit': (B, " || (cm && (dcnt1 == {1'b0, arg[10:0]})));", ");"),
    'BUGS #186 again: FRAME in the clock of a frame start': (B, "if (tx_take && c_frame && arg[11]) begin", "if (tx_take && c_frame && arg[11] && !f_start_ungated && !o_start) begin"),
    'BUGS #187 again: abort lost when the bus becomes idle': (B, '(!goes_idle || f6)', '!goes_idle', 'ONLY_FLAGS'),
    'BUGS #210 again: no flag before the bus was idle': (B, 'in_frame <= dlf && active;', "in_frame <= 1'b0;"),
    'BUGS #211 again: no flag after FRAME n': (B, "stuff_on <= dlf;               // P27", "stuff_on <= 1'b0;               // P27", 'ONLY_FLAGS'),
    'idle wins against a flag': (B, " && !(f6 && (rec_bit != rl));", ";", 'ONLY_FLAGS'),
    'LATE one bit off': (B, '(dcnt >= arg[10:0])', '(dcnt > arg[10:0])'),
    'idle one sample early': (B, '(icnt_r >= idle_bits)', '(icnt >= idle_bits)'),
    'idle while we drive': (B, "(idle_bits != 5'd0) && !drv &&", "(idle_bits != 5'd0) &&"),
    'idle ends a USB frame': (B, '!(dls && in_frame) &&', "1'b1 &&"),
    'idle bit is a frame bit': (B, '(!goes_idle || f6) && !se0_s;', '!se0_s;'),
    'frame starts before the bus is idle': (B, 'wire f_start_ungated = bus_idle && dom_edge;', 'wire f_start_ungated = !in_frame && dom_edge;'),
    'NRZI upside down': (B, 'nrzi ? (a_in == rxl) : a_in;', 'nrzi ? (a_in != rxl) : a_in;'),
    'SE0 on one line': (B, 'dls && !a_in && !b_in;', 'dls && !a_in;'),
    'SE0 without a verdict': (B, 'wire        se_tok   = se0_s && words_on;', "wire        se_tok   = se0_s && words_on && (wn != 5'd0);"),
    'flag counted as data': (B, "(hbn == ({1'b0, stuff_n} + 5'd1));", "(hbn == {1'b0, stuff_n});", 'ONLY_FLAGS'),
    'held bits kept after a flag': (B, "fr_v <= fnx_v;  fr_n <= fnx_n;  fnx_v <= 1'b0;  hbn <= 5'd0;", "fr_v <= fnx_v;  fr_n <= fnx_n;  fnx_v <= 1'b0;", 'ONLY_FLAGS'),
    'verdict for an empty frame': (B, "(f6 && words_on && (dcnt != 11'd0))", '(f6 && words_on)', 'ONLY_FLAGS'),
    'abort not reported': (B, 'wire        ab_tok   = ab_s && words_on &&', "wire        ab_tok   = ab_s && !words_on &&", 'ONLY_FLAGS'),
    'words go on after an abort': (B, "words_on <= 1'b0;  fr_v <= 1'b0;  hbn <= 5'd0;", "fr_v <= 1'b0;  hbn <= 5'd0;", 'ONLY_FLAGS'),
    'own mark': (B, "{1'b0, own, 2'b00, vw}", "{1'b0, 1'b0, 2'b00, vw}"),
    'own frames reported': (B, 'wire        rep_ok   = !(oe_auto && own);', "wire        rep_ok   = 1'b1;"),
    # The line-bit number stays after the frame, for a readback status there (P26)
    'line bits forgotten at SE0': (B,"            end else if (se0_s) begin                          // P29: SE0 ends the frame (verdict above)\n                in_frame <= 1'b0;","            end else if (se0_s) begin                          // P29: SE0 ends the frame (verdict above)\n                in_frame <= 1'b0; lcnt <= 11'd0;"),
    'line bits forgotten when the bus becomes idle': (B,"                bus_idle <= 1'b1;\n                in_frame <= 1'b0;","                bus_idle <= 1'b1;\n                in_frame <= 1'b0; lcnt <= 11'd0;"),
    # What the sender takes from the receiver. The first one was found by planting faults (scripts/planted_faults.py).
    'stuff bits not told to the sender': (B, 'wire        s_bit    = fbit && s_due && !run_eq;', "wire        s_bit    = 1'b0 && s_due && !run_eq;"),
    'stuff errors not told to the sender': (B, 'wire        s_err    = fbit && s_due && run_eq && !dlf;',
                                            "wire        s_err    = fbit && s_due && run_eq && !dlf && words_on;"),
}

if __name__ == '__main__':
    run('The bit-sync receiver', 'formal_bitsync_rx_reference', 'bitsync_rx_reference.vh', [B, 'trw_defs.vh', 'trw_assert.vh'],
        'trw_pin_bs', proofs={'bit-sync receiver': '-set USE_SAMPLE_DELTA 1 -set USE_LEVEL_CACHE 1'}, mistakes=MISTAKES,
        known={}, depth=40, jobs=6)
