#!/usr/bin/env python3
"""The sender of the bit-sync engine (CAN, USB and HDLC) does what ARCHITECTURE.md says.

formal/props/bitsync_tx_reference.vh, a second sender written from the document, runs next to the real one inside trw_pin_bs.
It covers the queue, the start of our frame, joining another node's frame, stuff bits, any CRC up to 16 bits, NRZI, readback,
JAM, listen-only, SE0 and the status tokens. Settings, line levels and tokens are free in every clock. Condition: the settings
change only with a restart. The clocks in which a bit starts and is sampled, and what the receiver sees, are taken from the
real engine. The receiver has its own proof (formal_bitsync_rx_reference.py).

The chip differs from the document in three small cases. The same comparison without these exceptions must fail. Then the
solver must find each planted mistake, starting from a reset.
"""
from reference_proof import run

B = 'trw_pin_bs.v'
MISTAKES = {
    'takes a word too early': (B, "tx_ok   = (qn == 5'd0) && (sq", "tx_ok   = (qn <= 5'd1) && (sq"),
    'takes a word before J is out': (B, "(sq == 5'd0) && !jq && (!wt_p || smp)", "(sq == 5'd0) && (!wt_p || smp)"),
    'WAIT forgotten': (B, '!jq && (!wt_p || smp)', '!jq'),
    'WAIT one clock too long': (B, '!jq && (!wt_p || smp)', '!jq && !wt_p'),
    'JAM waits for the queue': (B, 'rx_cmd  = c_frame || c_rxs || c_jam;', 'rx_cmd  = c_frame || c_rxs;'),
    'word length': (B, "{1'b0, tx_data[15:12]} : {1'b0, nbits}) + 5'd1;", "{1'b0, tx_data[15:12]} : {1'b0, nbits});"),
    'bit order': (B, "q <= ld_q;  q_hi <= order;", "q <= ld_q;  q_hi <= !order;"),
    'CRC sent from the wrong end': (B, "q <= ld_q;  q_hi <= 1'b1;", "q <= ld_q;  q_hi <= 1'b0;"),
    'CRC of the CRC bits': (B, "if (!q_crc)\n                    tcrc", "if (1'b1)\n                    tcrc"),
    'CRC without its XOR': (B, '((crc_src ^ crc_xor) & cmask)', '(crc_src & cmask)'),
    'CRC reset after sending it': (B, 'crc_src  = arg[6] ? (crc_init & cmask) : tcrc;', 'crc_src  = tcrc;'),
    'SYNC keeps the CRC': (B, "// a stuff bit due after the last frame has no follower\n                tcrc   <= crc_init & cmask;", "\n"),
    'stuff bit of the last frame in the next one': (B, "ts_p   <= 1'b0;                                // a stuff", "// a stuff"),
    'frame does not wait for the idle bus': (B, '(!sync_p || bus_idle)', "1'b1"),
    'never joins': (B, 'jn_ungated       = active && f_start_ungated && sync_p', "jn_ungated       = 1'b0 && f_start_ungated && sync_p"),
    'joins with a recessive bit': (B, '&& (nl != idle) && !j_bit;', '&& !j_bit;'),
    'run goes on from the last frame': (B, "(new_run || (nd != trl)) ? 4'd1", "(nd != trl) ? 4'd1"),
    'stuff bit too early': (B, "(trc1 == stuff_n) && tlvl_ok;", "(trc == stuff_n) && tlvl_ok;"),
    'stuff bit after runs of the wrong level': (B, '(nd == stuff_lvl[0]);', '(nd != stuff_lvl[0]);'),
    'stuff bit with the same level': (B, 'ts_p ? !trl : q_out;', 'ts_p ? trl : q_out;'),
    'NRZI upside down': (B, 'nrzi ? (nd ? cur : !cur) : nd;', 'nrzi ? (nd ? !cur : cur) : nd;'),
    'NRZI from the last bit': (B, 'cur      = drv ? tlv : idle;', 'cur      = tlv;'),
    'readback of a stuff bit': (B, 'tm_now   = ts_p ? rbm_s : rbm;', 'tm_now   = rbm;'),
    'arbitration lost, but goes on': (B, 'stop     = rb_lose || rb_err ||', 'stop     = rb_err ||'),
    'stops for any stuff error': (B, '(s_err && own);', 's_err;'),
    'missing override not seen': (B, 'rb_err   = (rb_rep && !mism) || rb_bit;', 'rb_err   = rb_bit;'),
    'readback of a JAM bit': (B, 'smp && drv && !jbit && (tmode', 'smp && drv && (tmode'),
    'line bit in a status token': (B, "tmode == 2'd3, lcnt, 1'b0}", "tmode == 2'd3, dcnt, 1'b0}"),
    'response starts one bit late': (B, "jc <= {1'b0, arg[7:6]} + 3'd1;", "jc <= {1'b0, arg[7:6]} + 3'd2;"),
    'response counts stuff bits': (B, "if (smp && !s_bit && jp", "if (smp && jp"),
    'response in our own frame': (B, '!arg[0] && !own && !txoff;', '!arg[0] && !txoff;'),
    'response one bit too long': (B, "jb <= arg[11:8];", "jb <= arg[11:8] + 4'd1;"),
    'armed JAM forgotten': (B, "if (err_any && av &&", "if (rb_err && av &&"),
    'BUGS #188 again: the armed JAM fires twice': (B, "av && !txoff && !j_start_a)", "av && !txoff)"),
    'disarm ignored': (B, 'jm_dis  = k_jam && jm_ctl && arg[4] && arg[0];', "jm_dis  = 1'b0;"),
    'listen-only keeps the line': (B, "drv <= 1'b0;  tlv <= idle;  se0_r <= 1'b0;  jbit <= 1'b0;\n                jp <= 1'b0;", "jp <= 1'b0;"),
    'WAIT ends listen-only': (B, "if (!txoff)\n                    dsc <= 1'b0;", "dsc <= 1'b0;"),
    'SE0 one bit short': (B, "sq <= {1'b0, arg[11:8]} + 5'd1;", "sq <= {1'b0, arg[11:8]};"),
    'no J after SE0': (B, "jj_go    = bnd && !j_bit && !ts_p && !q_any && (sq == 5'd0) && jq;", "jj_go    = 1'b0;"),
    'refused frame not reported': (B, 'ref_ev   = k_sync && txoff;', "ref_ev   = 1'b0;"),
    'second status token lost': (B, "(ld_new ? n_two : n_one)", "(ld_new ? 1'b0 : n_one)"),
    'lost word not reported': (B, 'assign ovr_set = !st_open ? n_one :', 'assign ovr_set = !st_open ? st_new :'),
    'BUGS #200 again: an inactive unit loads the token that waits':
        (B, 'assign rx_load = live && rx_free &&', 'assign rx_load = rx_free &&'),
    'new token before the one that waits': (B, 'assign rx_data = st_v ? st_d : fr_want ? fr_data : st_nd;', 'assign rx_data = (st_v && !fr_want) ? st_d : fr_want ? fr_data : st_nd;'),
    'BUGS #164 again: a word does not wait': (B, 'wire        wt_fr    = fr_want && !st_new; ', "wire        wt_fr    = 1'b0; "),
    'BUGS #166 again: stuff bit with nothing after it': (B, "ts_go    = ts_p && (q_any || (sq != 5'd0));", 'ts_go    = ts_p;'),
    'BUGS #173 again: JAM [0] without [4]': (B, '!arg[4] && !arg[0] && !own', '!arg[4] && !own'),
    'no stuff bit before SE0': (B, "ts_go    = ts_p && (q_any || (sq != 5'd0));", 'ts_go    = ts_p && q_any;'),
    'lost status token not reported': (B, 'assign ovr_set = !st_open ? n_one :', 'assign ovr_set = !st_open ? fr_want :'),
}

if __name__ == '__main__':
    run('The bit-sync sender', 'formal_bitsync_tx_reference', 'bitsync_tx_reference.vh', [B, 'trw_defs.vh', 'trw_assert.vh'],
        'trw_pin_bs', proofs={'bit-sync sender': '-set USE_SAMPLE_DELTA 1 -set USE_LEVEL_CACHE 1'}, mistakes=MISTAKES,
        known={}, depth=40, jobs=8)
