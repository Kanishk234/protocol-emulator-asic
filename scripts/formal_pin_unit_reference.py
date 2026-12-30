#!/usr/bin/env python3
"""Everything in a pin unit around its engines does what ARCHITECTURE.md says.

The engines are the timed and linked sender, the receiver and the bit-sync engine. Each has its own proofs. This one is about
the rest of trw_pin_unit.v and trw_pin_io.v: which pad each engine reads and what "selected" means, that each engine gets the
right settings (by word and bit of the table in section 7.2), which engine takes a token or loads one, how pins A and N are
driven (open drain, chip select, SE0), the flags LATE and OVERRUN, and the answer fence of U1 (P46). formal/props/pin_unit_reference.vh, written from the
document, is compared with the unit in every clock, for the basic unit, the basic unit with the fence and the full unit. Settings, pins and tokens are free. The
proof is an induction, so it holds for any length of time after a reset. formal_proof_conditions.py proves its conditions.
Then one mistake at a time is planted in the real sources, and the solver must find each one, starting from a reset.
"""
from reference_proof import run

FILES = ['trw_pin_unit.v', 'trw_pin_rx.v', 'trw_pin_tx.v', 'trw_pin_io.v', 'trw_pin_bs.v', 'trw_defs.vh', 'trw_assert.vh']
U, IO = 'trw_pin_unit.v', 'trw_pin_io.v'
MISTAKES = {
    'pin A read although there is a pin S': (IO, 'wire [4:0] a_idx = s_on ? pin_s : pin_a;', 'wire [4:0] a_idx = pin_a;'),
    'no pin A: reads 0 instead of IDLE': (IO, 'a_on ? a_banked : idle;', "a_on ? a_banked : 1'b0;"),
    'pads 16 to 23 cannot be pin C': (IO, "(values[23:16] & {8{index[4:3] == 2'd2}});", "8'd0;"),
    'pad 24 counts as a pin B': (IO, "wire       b_on  = (pin_b < 5'd24);", "wire       b_on  = (pin_b < 5'd25);"),
    'selected without a pin C: never': (IO, 'assign sel = !c_on || (c_banked == c_active);', 'assign sel = (c_banked == c_active);'),
    'deselection seen in every unselected clock': (IO, 'assign sel_fall = sel_q && !sel;', 'assign sel_fall = !sel;'),
    'the pin of the clock before is two clocks old': (IO, 'a_prev <= a_in;', 'a_prev <= b_prev;'),
    'rising and falling edge swapped': (U, 'wire b_rise = b_in && !b_prev;', 'wire b_rise = !b_in && b_prev;'),
    'SYM0_T1 and SYM1_T1 swapped': (U, '.sym0_t1 (sym0_t1)', '.sym0_t1 (sym1_t1)'),
    'word length of the receiver from NBITS': (U, '.rx_nbits (rx_nbits), .rx_nbits2 (rx_nbits2)', '.rx_nbits ({1\'b0, nbits}), .rx_nbits2 (rx_nbits2)'),
    'CRC start value and result swapped': (U, '.crc_init (crc_init), .crc_res (crc_res)', '.crc_init (crc_res), .crc_res (crc_init)'),
    'the timed sender takes bit-sync tokens too': (U, '.tx_avail (tx_avail && !bs_on && !tx_fence)', '.tx_avail (tx_avail && !tx_fence)'),
    'the receiver never hears of a new word length': (U, '.rxset (rxset), .rxset_n (rxset_n), .smp (smp), .late_set', ".rxset (), .rxset_n (rxset_n), .smp (smp), .late_set"),
    'own bits marked in bit-sync mode': (U, "wire echo = bs_on ? 1'b0 : echo_t;", 'wire echo = echo_t;'),
    'bit-sync engine loads together with an EVENT': (U, '.rx_free (rx_free && !load_h)', '.rx_free (rx_free)'),
    'tag of the receiver on a bit-sync word': (U, 'assign rx_tag  = load_h ? tag_h : tag_b;', 'assign rx_tag  = tag_h;'),
    'pin level from the wrong engine for one clock': (U, 'level_q <= bitsync_next ? lvl_b_next : lvl_t_next;', 'level_q <= bs_on ? lvl_b_next : lvl_t_next;'),
    'pin N low for a clock after a settings write, bit-sync mode': (U, "!(bitsync_next && se0_b_next);", "!(bitsync_next && se0_b_next) && !((restart || !rst_n) && bitsync_next);"),
    'pin A not at IDLE for a clock after a settings write, bit-sync mode': (U, 'level_q <= bitsync_next ? lvl_b_next : lvl_t_next;', 'level_q <= bitsync_next ? (lvl_b_next ^ (restart || !rst_n)) : lvl_t_next;'),
    'pin N high during SE0': (U, "!(bitsync_next && se0_b_next);", "1'b1;"),
    'OE_AUTO ignored': (U, '((bs_on && oe_auto) ? drv_b : oe)', '(oe)'),
    'open drain drives high': (U, 'od ? (en && !lvl) : en', 'en'),
    'C_OE without the clock of delay': (U, '(!c_oe || sel_q)', '(!c_oe || sel)'),
    'clearing wins over a new LATE': (U, 'late_set || (late && !clr_late)', '(late_set || late) && !clr_late'),
    'OVERRUN of the bit-sync engine lost': (U, 'assign ovr_set = ovr_h || ovr_b;', 'assign ovr_set = ovr_h;'),
    'the bit-sync engine hands out a word in other modes': ('trw_pin_bs.v', '(st_v || n_one);', '(st_v || n_one || !active);'),
    'LATE of the bit-sync engine in other modes': ('trw_pin_bs.v', 'assign late_set = f_now && (', 'assign late_set = !active || f_now && ('),
}
FENCE = {
    'fence: closes one clock after the event': (U, '(boundary || fenced);', 'fenced;'),
    'fence: any word opens it': (U, 'fenced && delivered && load_h', 'fenced && load_h'),
    'fence: a second event does not count': (U, 'end else if (boundary) begin', 'end else if (boundary && !fenced) begin'),
    'fence: an event that was lost counts as delivered': (U, 'delivered <= load_h;', "delivered <= 1'b1;"),
    'fence: waiting answers stay in the port': (U, '(take_t || (tx_fence && tx_avail))', 'take_t'),
    'fence: an answer on its way out goes on': (U, '.sel_fall (sel_fall || tx_fence)', '.sel_fall (sel_fall)'),
    'fence: also without EV_RESET': (U, 'wire enabled = ev_reset && (rxmode', 'wire enabled = (rxmode'),
    'fence: also in a timed sender': (U, "((tx_edge == `TRW_PCE_TX_EDGE_RISE) || (tx_edge == `TRW_PCE_TX_EDGE_FALL)) &&", "1'b1 &&"),
}


def told(module, last, inputs):
    """An extra output of an engine with everything that it is told and answers."""
    return (f'{module}.v', f'{last}\n);', f'{last},\n    output wire [399:0] z_told\n);\nassign z_told = {{{inputs}}};')


COMMON = 'rst_n, restart, live, '
PORTS = [
    told('trw_pin_tx', '    output wire        late_set', COMMON + 'txmode, order, idle, idle_next, tx_lentok, tx_preload, stretch, tx_edge, '
         'period, presc, nbits, sym0_t1, sym0_first, sym0_t2, sym1_t1, sym1_first, sym1_t2, carrier, carrier_active, a_in, b_rise, '
         'b_fall, sel, sel_fall, tx_avail, tx_tag, tx_data, tx_take, lvl, lvl_next, oe, echo, rxset, rxset_n, smp, smp_two, late_set'),
    told('trw_pin_rx', '    output wire        ovr_set', COMMON + 'rxmode, order, idle, autorearm, rx_echo, rx_edge, ev_pin, ev_edge, '
         'ev_qual, ev_reset, period, sampleofs, presc, nbits, rx_nbits, rx_nbits2, a_in, a_prev, b_in, b_rise, b_fall, c_in, c_prev, '
         'sel, echo, rxset, rxset_n, smp, smp_two, rx_free, rx_load, rx_tag, rx_data, ovr_set'),
    told('trw_pin_bs', '    output wire        smp           // a sample in this clock'.split('  //')[0].rstrip(), COMMON +
         'active, idle_next, idle, order, tx_lentok, nrzi, oe_auto, delim, period, sample_delta, sampleofs, sjw, idle_bits, resync_both, '
         'nbits, rx_nbits, stuff_n, stuff_lvl, crc_width, crc_skip, crc_poly, crc_init, crc_res, crc_xor, a_in, a_prev, b_in, tx_avail, '
         'tx_tag, tx_data, rx_free, tx_take, late_set, rx_load, rx_tag, rx_data, ovr_set, tx_lvl, tx_lvl_next, tx_se0, tx_se0_next, tx_drv'),
    (U, '.late_set (late_t), .smp_two (smp_two)\n', '.late_set (late_t), .smp_two (smp_two), .z_told (z_tx)\n'),
    (U, '.rx_data (data_h), .ovr_set (ovr_h)\n', '.rx_data (data_h), .ovr_set (ovr_h), .z_told (z_rx)\n'),
    (U, '.bnd (bs_bnd), .smp (bs_smp)\n', '.bnd (bs_bnd), .smp (bs_smp), .z_told (z_bsi)\n'),
]
PORTS[2] = ('trw_pin_bs.v', '    output wire        smp           // a sample in this clock\n);', PORTS[2][2])
UNIT = '-set FULL {} -set USE_MERGED_LEVEL 1 -set USE_LEVEL_CACHE 1 -set USE_SAMPLE_DELTA 1 -set USE_BITSYNC_ACTIVE 1'
U1 = UNIT.format(0) + ' -set RX_EVENT_TX_FENCE 1'

if __name__ == '__main__':
    run('The pin unit around its engines', 'formal_pin_unit_reference', 'pin_unit_reference.vh', FILES, 'trw_pin_unit',
        proofs={'full unit': UNIT.format(1), 'basic unit': UNIT.format(0), 'basic unit with the answer fence (U1)': U1},
        known={}, mistakes=MISTAKES | FENCE, ports=PORTS, depth=16, variants=dict.fromkeys(FENCE, U1))
